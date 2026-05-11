# app/main.py
from fastapi import FastAPI
from app.engine import check_compliance

app = FastAPI()

@app.post("/analyze")
async def analyze_session(session: dict):
    result = check_compliance(session)
    return result