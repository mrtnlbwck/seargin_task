# app/ai_helper.py
import os
import json
from google import genai 
from google.genai import types
from dotenv import load_dotenv

# Load configuration from .env
load_dotenv()

# Initializing new official client
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

def analyze_with_ai(reason: str, transactions: list) -> dict:
    """
    Sends a prompt to Gemini to evaluate rule R-002 and generate corrections.
    """
    if not reason or len(reason) < 5:
        return {"r002_violation": False, "suggested_correction": None}

    tcode_list = [t.get("tcode", "") + " (" + t.get("description", "") + ")" for t in transactions]
    
    prompt = f"""
    You are a strict SOX IT Security Auditor reviewing SAP Firefighter logs.
    Your task is to evaluate rule R-002: "Reason code mentions one system/module but transactions touch a different one."
    
    For example: If the reason mentions HR (Human Resources) but the transactions are FI (Finance) or MM (Materials Management), that is a violation.
    
    Reason provided by user: "{reason}"
    Executed Transactions: {tcode_list}
    
    Return the result EXCLUSIVELY as a JSON object with the following structure:
    {{
        "r002_violation": true/false,
        "description": "Brief explanation of why the modules mismatch (leave empty if no violation).",
        "message_to_firefighter": "Polite, professional message asking the user to clarify the module discrepancy (leave empty if no violation).",
        "suggested_reason_rewrite": "A drafted, technical reason code rewrite that reflects the actual transactions performed (leave empty if no violation)."
    }}
    """

    try:
        response = client.models.generate_content(
            model='gemini-2.5-flash',
            contents=prompt,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
            ),
        )
        result_json = json.loads(response.text)
        return result_json
    except Exception as e:
        print(f"Gemini API Error: {e}")
        return {"r002_violation": False, "suggested_correction": None}