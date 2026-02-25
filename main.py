from fastapi import FastAPI
from routers.geotechnical_profile import router as geotechnical_profile_router

app = FastAPI(title="Breinbaas API")
app.include_router(geotechnical_profile_router, prefix="/api/geotechnical_profile")


@app.get("/")
def read_root():
    return {"message": "Welcome to Breinbaas API"}
