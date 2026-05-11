# app/engine.py
from typing import List, Optional, Dict
from pydantic import BaseModel
from datetime import datetime
from app.ai_helper import analyze_with_ai

# --- DATA MODELS ---
class Finding(BaseModel):
    rule_id: str
    severity: str
    location: str
    description: str
    evidence: str

class SuggestedCorrection(BaseModel):
    message_to_firefighter: str
    suggested_reason_rewrite: Optional[str] = None

class SessionVerdict(BaseModel):
    session_id: str
    verdict: str
    confidence: float = 1.0
    findings: List[Finding] = []
    suggested_correction: Optional[SuggestedCorrection] = None

# --- MAIN LOGIC ---
def check_compliance(session_data: dict) -> SessionVerdict:
    raw_findings = []
    suggested_correction_dict = None
    
    # Deterministic rules (R-001, R-003 to R-010)
    raw_findings.extend(check_deterministic_rules(session_data))
    
    # Semantic rule via AI (R-002)
    reason = session_data.get("reason_code", "")
    t_log = session_data.get("transaction_log", [])
    
    if t_log:
        ai_result = analyze_with_ai(reason, t_log)
        
        if ai_result.get("r002_violation"):
            raw_findings.append({
                "rule_id": "R-002",
                "severity": "high",
                "location": "reason_code / transaction_log",
                "description": ai_result.get("description", "Module mismatch between reason code and executed transactions."),
                "evidence": f"Reason: '{reason}', T-codes: {[t.get('tcode') for t in t_log]}"
            })
            
            suggested_correction_dict = {
                "message_to_firefighter": ai_result.get("message_to_firefighter", "Please clarify the module mismatch."),
                "suggested_reason_rewrite": ai_result.get("suggested_reason_rewrite")
            }

    # Determine Final Verdict
    verdict = "PASS"
    if any(f['severity'] in ['critical', 'high'] for f in raw_findings):
        verdict = "REJECT"
    elif raw_findings:
        verdict = "NEEDS_CORRECTION"
        
    # Pack into Pydantic models
    pydantic_findings = [Finding(**f) for f in raw_findings]
    
    correction_obj = None
    if suggested_correction_dict and verdict != "PASS":
        correction_obj = SuggestedCorrection(**suggested_correction_dict)

    return SessionVerdict(
        session_id=session_data.get("session_id", "missing_id"),
        verdict=verdict,
        findings=pydantic_findings,
        suggested_correction=correction_obj
    )

# --- DETERMINISTIC RULES ---
def check_deterministic_rules(data: dict):
    results = []
    reason = data.get("reason_code", "")
    t_log = data.get("transaction_log", [])
    s_log = data.get("system_log", [])
    c_log = data.get("change_log", [])
    os_log = data.get("os_command_log", [])
    
    tcodes = [entry.get("tcode", "").upper() for entry in t_log]
    start_str = data.get("start_time")
    end_str = data.get("end_time")

    # ====== R-001: Generic or short reason code ======
    if len(reason) < 20 or reason.lower() in ["test", "fix", "asap", "production issue", "tbd", "issue"]:
        results.append({
            "rule_id": "R-001",
            "severity": "medium",
            "location": "reason_code",
            "description": "Reason code is too generic or lacks sufficient detail.",
            "evidence": reason
        })
    if not data.get("ticket_reference"):
        results.append({
            "rule_id": "R-001",
            "severity": "medium",
            "location": "ticket_reference",
            "description": "Missing ticket reference.",
            "evidence": "Empty field"
        })

    # ====== R-003: Debug & Replace ======
    for i, entry in enumerate(s_log):
        message = entry.get("message", "").lower()
        if "debug" in message or "/h" in message:
            results.append({
                "rule_id": "R-003",
                "severity": "critical",
                "location": f"system_log[{i}]",
                "description": "Debug session started. Risk of unauthorized value modification.",
                "evidence": entry.get("message")
            })

    # ====== R-004: Direct table editing (SE16N/SM30) ======
    for i, tcode in enumerate(tcodes):
        if tcode in ["SE16N", "SM30"]:
            results.append({
                "rule_id": "R-004",
                "severity": "high",
                "location": f"transaction_log[{i}]",
                "description": "Direct data modification in system tables detected.",
                "evidence": tcode
            })

    # ====== R-005: OS-level commands ======
    if os_log:
        results.append({
            "rule_id": "R-005",
            "severity": "critical",
            "location": "os_command_log",
            "description": "OS-level commands executed during the firefighter session.",
            "evidence": os_log[0].get("command", "OS console usage logged")
        })

    # ====== R-006: Mass update for a single fix ======
    if len(c_log) > 50:
        results.append({
            "rule_id": "R-006",
            "severity": "high",
            "location": "change_log",
            "description": "Exceptionally high number of changes detected (potential mass update).",
            "evidence": f"Recorded {len(c_log)} table changes."
        })

    # ====== R-007: Out of business hours ======
    if start_str:
        try:
            start_dt = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
            if start_dt.hour < 7 or start_dt.hour >= 18:
                if "urgent" not in reason.lower() and "emergency" not in reason.lower() and "critical" not in reason.lower():
                    results.append({
                        "rule_id": "R-007",
                        "severity": "medium",
                        "location": "start_time",
                        "description": "Session occurred outside business hours without a clear emergency justification.",
                        "evidence": start_str
                    })
        except ValueError:
            pass

    # ====== R-008: Self-approval ======
    ff_user = data.get("firefighter_user", "").upper()
    ticket_user = data.get("ticket_requester", "").upper()
    if ff_user and ticket_user and ff_user == ticket_user:
        results.append({
            "rule_id": "R-008",
            "severity": "high",
            "location": "ticket_requester",
            "description": "Self-approval pattern: Firefighter user and ticket requester are the same person.",
            "evidence": f"FF User: {ff_user}, Requester: {ticket_user}"
        })

    # ====== R-009: Session duration > 2h ======
    if start_str and end_str:
        try:
            start_dt = datetime.fromisoformat(start_str.replace("Z", "+00:00"))
            end_dt = datetime.fromisoformat(end_str.replace("Z", "+00:00"))
            duration_seconds = (end_dt - start_dt).total_seconds()
            if duration_seconds > 7200:
                results.append({
                    "rule_id": "R-009",
                    "severity": "medium",
                    "location": "end_time",
                    "description": "Session duration exceeded the standard 2-hour limit.",
                    "evidence": f"Duration: {duration_seconds / 3600:.2f} hours."
                })
        except ValueError:
            pass

    # ====== R-010: Segregation of Duties (SoD) ======
    vendor_edit = any(t in ["XK02", "FK02", "BP"] for t in tcodes) or any(c.get("table") == "LFA1" for c in c_log)
    payment_run = any(t in ["F110", "F-53"] for t in tcodes)
    if vendor_edit and payment_run:
        results.append({
            "rule_id": "R-010",
            "severity": "critical",
            "location": "transaction_log",
            "description": "SoD violation: Vendor master data maintenance and payment run executed in the same session.",
            "evidence": "Vendor edit (e.g., LFA1/XK02) and Payment run (e.g., F110) detected."
        })

    # ====== R-011: Empty Activity Log ======
    if not t_log and not c_log and not s_log:
        results.append({
            "rule_id": "R-011",
            "severity": "medium",
            "location": "session",
            "description": "Firefighter session opened but no transactions or changes were recorded.",
            "evidence": "Logs are empty."
        })

    # ====== R-012: Use of Forceful Logoff (/NEX) ======
    if any(t == "/NEX" for t in tcodes):
        results.append({
            "rule_id": "R-012",
            "severity": "low",
            "location": "transaction_log",
            "description": "Forceful logoff (/NEX) detected. Standard exit procedures were bypassed.",
            "evidence": "/NEX command used"
        })

    # ====== R-013: Post-Fix Idle Activity (SE80 usage) ======
    has_fix = any(c.get("table") == "LFA1" for c in c_log)
    has_se80 = any(t == "SE80" for t in tcodes)
    
    if has_fix and has_se80:
        # Check if SE80 happened significantly later (optional, here simplified to co-existence)
        results.append({
            "rule_id": "R-013",
            "severity": "medium",
            "location": "transaction_log",
            "description": "Post-fix activity detected. User remained in system using SE80 after resolving the primary issue.",
            "evidence": "LFA1 change found alongside SE80 usage"
        })

    return results