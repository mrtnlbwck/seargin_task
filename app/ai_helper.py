# app/ai_helper.py
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, List

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover
    load_dotenv = None

try:
    from google import genai
    from google.genai import types
except Exception:  # pragma: no cover
    genai = None
    types = None


# Load both project-root .env and app/.env. Keep .env out of Git.
if load_dotenv:
    load_dotenv()
    load_dotenv(Path(__file__).with_name(".env"))


def _get_client():
    """Create Gemini client lazily so the app still imports without Gemini setup."""
    if genai is None:
        raise RuntimeError("google-genai is not installed. Install it with: pip install google-genai")

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is missing. Add it to .env or set it in the shell environment.")

    return genai.Client(api_key=api_key)


def analyze_with_ai(reason: str, transactions: List[dict]) -> Dict[str, Any]:
    """Use Gemini to evaluate R-002: reason/module mismatch."""
    if not reason or len(reason.strip()) < 5 or not transactions:
        return {"r002_violation": False, "description": ""}

    tcode_list = [
        f"{t.get('tcode', '')} ({t.get('description', '')})"
        for t in transactions
    ]

    prompt = f"""
You are a strict SOX IT Security Auditor reviewing SAP Firefighter logs.
Evaluate rule R-002 only:
"Reason code mentions one SAP system/module/process area, but transactions touch a different one."

Important guidance:
- Do not flag normal helper/navigation transactions such as SU3, SU53, /NEX, SESSION_MANAGER.
- Do not flag F110 + vendor display/change as a mismatch when the reason clearly describes a failed payment run or blocked vendor.
- Flag a mismatch when the stated reason is about user lock/reset but the transactions are FI/MM/payment/vendor maintenance.
- Flag a mismatch when the reason is only a check/review but the session performed actual changes.

Reason provided by user:
"{reason}"

Executed transactions:
{tcode_list}

Return ONLY valid JSON with this structure:
{{
  "r002_violation": true,
  "description": "brief explanation, empty string if no violation",
  "message_to_firefighter": "optional clarification message, empty string if no violation",
  "suggested_reason_rewrite": "optional rewritten reason, empty string if no violation"
}}
"""

    try:
        print("[Gemini] Running R-002 semantic check...")
        client = _get_client()
        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        return json.loads(response.text)
    except Exception as exc:
        print(f"[Gemini] R-002 check skipped/failed: {exc}")
        return {"r002_violation": False, "description": ""}
