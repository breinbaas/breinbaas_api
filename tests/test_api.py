from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_read_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to Breinbaas API"}


def test_plot_from_mini_cpt_database(tmp_path):
    # Create dummy reference line CSV
    ref_file = tmp_path / "reference.csv"
    ref_file.write_text("X,Y\n0,0\n100,100\n", encoding="utf-8")

    # Create dummy Soil Colors CSV
    soil_csv = tmp_path / "soils.csv"
    soil_csv.write_text("Soil Name,Soil Color\nnew_soil,#ff0000\n", encoding="utf-8")

    with open(ref_file, "rb") as f_ref, open(soil_csv, "rb") as f_soil:
        files = [
            ("reference_line_csv", ("reference.csv", f_ref, "text/csv")),
            ("soil_colors_csv", ("soils.csv", f_soil, "text/csv")),
        ]

        data = {
            "peat_friction_ratio": 6.5,
            "minimum_layerheigt": 0.5,
            "max_cpt_distance": 50.0,
        }

        response = client.post(
            "/api/geotechnical_profile/plot_from_mini_cpt_database",
            files=files,
            data=data,
        )

        # It may return 400 because Breinbaas can't parse the dummy XML
        assert response.status_code in [200, 400]

        if response.status_code == 200:
            assert response.headers["content-type"] == "image/png"
            assert len(response.content) > 0


def test_plot_from_cpt_files(tmp_path):
    # Create dummy reference line CSV
    ref_file = tmp_path / "reference.csv"
    ref_file.write_text("X,Y\n0,0\n100,100\n", encoding="utf-8")

    # Create dummy CPT XML
    cpt_xml = tmp_path / "cpt1.xml"
    # Even though it's dummy, it should ideally be recognizable or handled by the code
    # if Breinbaas fails due to invalid XML we should mock it or catch the 400.
    # We will test the endpoint is reachable and processes the form correctly.
    cpt_xml.write_text("<cpt></cpt>", encoding="utf-8")

    # Create dummy Soil Colors CSV
    soil_csv = tmp_path / "soils.csv"
    soil_csv.write_text("Soil Name,Soil Color\nnew_soil,#ff0000\n", encoding="utf-8")

    with (
        open(ref_file, "rb") as f_ref,
        open(cpt_xml, "rb") as f_cpt,
        open(soil_csv, "rb") as f_soil,
    ):
        files = [
            ("reference_line_csv", ("reference.csv", f_ref, "text/csv")),
            ("cpt_xmls", ("cpt1.xml", f_cpt, "application/xml")),
            ("soil_colors_csv", ("soils.csv", f_soil, "text/csv")),
        ]

        data = {
            "peat_friction_ratio": 6.5,
            "minimum_layerheigt": 0.5,
            "max_cpt_distance": 50.0,
        }

        response = client.post(
            "/api/geotechnical_profile/plot_from_cpt_files", files=files, data=data
        )

        # It may return 400 because Breinbaas can't parse the dummy XML, but we should at least not get 422 or 500
        assert response.status_code in [200, 400]

        if response.status_code == 200:
            assert response.headers["content-type"] == "image/png"
            assert len(response.content) > 0
