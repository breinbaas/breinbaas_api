import csv
import io
import os
import shutil
import tempfile
from typing import List, Optional

from fastapi import APIRouter, File, Form, UploadFile, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse

from breinbaas.objects.geotechnical_profile import GeotechnicalProfile
from breinbaas.objects.reference_line import ReferenceLine
from breinbaas.objects.soil_collection import SoilCollection
from breinbaas.plotters.geotechnical_profile_plotter import GeotechnicalProfilePlotter
from breinbaas.databases.cpt_database import CptDatabase
from breinbaas.databases.borehole_database import BoreholeDatabase

from settings import MINI_CPT_DATABASE_PATH, MINI_BOREHOLE_DATABASE_PATH

router = APIRouter(tags=["geotechnical_profile"])

cpt_database = CptDatabase(MINI_CPT_DATABASE_PATH)
borehole_database = BoreholeDatabase(MINI_BOREHOLE_DATABASE_PATH)


@router.post("/plot_from_mini_cpt_database")
async def plot_from_mini_cpt_database(
    background_tasks: BackgroundTasks,
    reference_line_csv: UploadFile = File(...),
    peat_friction_ratio: float = Form(6.0),
    minimum_layerheigt: float = Form(0.5),
    max_cpt_distance: float = Form(50.0),
    crest_range_zmin: Optional[float] = Form(None),
    soil_colors_csv: Optional[UploadFile] = File(None),
):
    try:
        temp_dir = tempfile.mkdtemp()

        def cleanup_temp_dir():
            shutil.rmtree(temp_dir, ignore_errors=True)

        background_tasks.add_task(cleanup_temp_dir)

        # --- 1. Parse reference line from CSV ---
        content = await reference_line_csv.read()
        csv_text = content.decode("utf-8")
        reader = csv.reader(io.StringIO(csv_text))
        xy_points = []

        for row in reader:
            if len(row) >= 2:
                try:
                    x = float(row[0].strip())
                    y = float(row[1].strip())
                    xy_points.append((x, y))
                except ValueError:
                    pass

        if len(xy_points) < 2:
            raise ValueError(
                "Reference line CSV must contain at least 2 valid XY points"
            )

        reference_line = ReferenceLine.from_xy_points(
            name="profile_line", xy_points=xy_points
        )

        # --- 2. Get the cpt ids from the mini cpt database ---
        cpt_ids = cpt_database.get_cpts_ids_in_polygon(
            reference_line.buffer(max_cpt_distance)
        )

        # --- 3. Parse Soil Colors CSV if provided ---
        soil_collection = SoilCollection.default()
        if soil_colors_csv is not None and soil_colors_csv.size > 0:
            content = await soil_colors_csv.read()
            csv_text = content.decode("utf-8")
            reader = csv.reader(io.StringIO(csv_text))
            rows = list(reader)

            # Simple header skipping and parsing
            for row in rows:
                if len(row) >= 2:
                    soil_name = row[0].strip()
                    soil_color = row[1].strip()
                    if soil_name.lower() not in ["soil name", "soil_name"]:
                        soil_collection.add_soil(code=soil_name, color=soil_color)

        # --- 4. Generate Geotechnical Profile ---
        profile = GeotechnicalProfile.from_reference_line(
            name="profile",
            reference_line=reference_line,
            cpt_ids=cpt_ids,
            max_cpt_distance=max_cpt_distance,
            crest_range_zmin=crest_range_zmin,
        )

        # --- 5. Plot Profile ---
        plotter = GeotechnicalProfilePlotter(
            geotechnical_profile=profile,
            peat_friction_ratio=peat_friction_ratio,
            minimum_layerheight=minimum_layerheigt,
            soil_collection=soil_collection,
        )

        output_image_path = os.path.join(temp_dir, "profile_plot.png")
        plotter.plot(to_file=output_image_path)

        if not os.path.exists(output_image_path):
            raise Exception("Failed to generate plot image.")

        return FileResponse(
            output_image_path,
            media_type="image/png",
            filename="geotechnical_profile.png",
        )

    except Exception as e:
        # If returning an error, clean up immediately
        if "temp_dir" in locals():
            shutil.rmtree(temp_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/plot_from_cpt_files")
async def plot_from_cpt_files(
    background_tasks: BackgroundTasks,
    reference_line_csv: UploadFile = File(...),
    cpt_xmls: List[UploadFile] = File(
        ..., json_schema_extra={"items": {"type": "string", "format": "binary"}}
    ),
    peat_friction_ratio: float = Form(6.0),
    minimum_layerheigt: float = Form(0.5),
    max_cpt_distance: float = Form(50.0),
    crest_range_zmin: Optional[float] = Form(None),
    soil_colors_csv: Optional[UploadFile] = File(None),
):
    try:
        temp_dir = tempfile.mkdtemp()

        def cleanup_temp_dir():
            shutil.rmtree(temp_dir, ignore_errors=True)

        background_tasks.add_task(cleanup_temp_dir)

        # --- 1. Parse reference line from CSV ---
        content = await reference_line_csv.read()
        csv_text = content.decode("utf-8")
        reader = csv.reader(io.StringIO(csv_text))
        xy_points = []

        for row in reader:
            if len(row) >= 2:
                try:
                    x = float(row[0].strip())
                    y = float(row[1].strip())
                    xy_points.append((x, y))
                except ValueError:
                    pass

        if len(xy_points) < 2:
            raise ValueError(
                "Reference line CSV must contain at least 2 valid XY points"
            )

        reference_line = ReferenceLine.from_xy_points(
            name="profile_line", xy_points=xy_points
        )

        # --- 2. Save CPT XML files to temp dir ---
        cpt_file_paths = []
        for cpt_file in cpt_xmls:
            file_path = os.path.join(temp_dir, cpt_file.filename)
            with open(file_path, "wb") as f:
                content = await cpt_file.read()
                f.write(content)
            cpt_file_paths.append(file_path)

        # --- 3. Parse Soil Colors CSV if provided ---
        soil_collection = SoilCollection.default()
        if soil_colors_csv is not None and soil_colors_csv.size > 0:
            content = await soil_colors_csv.read()
            csv_text = content.decode("utf-8")
            reader = csv.reader(io.StringIO(csv_text))
            rows = list(reader)

            # Simple header skipping and parsing
            for row in rows:
                if len(row) >= 2:
                    soil_name = row[0].strip()
                    soil_color = row[1].strip()
                    if soil_name.lower() not in ["soil name", "soil_name"]:
                        soil_collection.add_soil(code=soil_name, color=soil_color)

        # --- 4. Generate Geotechnical Profile ---
        profile = GeotechnicalProfile.from_reference_line(
            name="profile",
            reference_line=reference_line,
            cpt_files=cpt_file_paths,
            max_cpt_distance=max_cpt_distance,
            crest_range_zmin=crest_range_zmin,
        )

        # --- 5. Plot Profile ---
        plotter = GeotechnicalProfilePlotter(
            geotechnical_profile=profile,
            peat_friction_ratio=peat_friction_ratio,
            minimum_layerheight=minimum_layerheigt,
            soil_collection=soil_collection,
        )

        output_image_path = os.path.join(temp_dir, "profile_plot.png")
        plotter.plot(to_file=output_image_path)

        if not os.path.exists(output_image_path):
            raise Exception("Failed to generate plot image.")

        return FileResponse(
            output_image_path,
            media_type="image/png",
            filename="geotechnical_profile.png",
        )

    except Exception as e:
        # If returning an error, clean up immediately
        if "temp_dir" in locals():
            shutil.rmtree(temp_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=str(e))
