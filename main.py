from fastapi import FastAPI
from database import engine
import models

# This line creates the tables in the database based on models.py
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="FlyRank Billing Engine")

@app.get("/health")
def health_check():
    return {"status": "ok", "message": "Billing Engine is running"}