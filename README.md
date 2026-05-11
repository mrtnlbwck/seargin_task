# SAP Firefighter Log Compliance Reviewer

AI-assisted reviewer for SAP GRC Firefighter / Emergency Access Management logs. The tool processes a single firefighter session JSON and returns a structured compliance verdict for a human controller.

Possible verdicts:

- `PASS` — actions are aligned with the reason and no relevant red flags were found.
- `NEEDS_CORRECTION` — the session may be valid, but the firefighter should clarify missing or ambiguous information.
- `REJECT` — clear high-risk or critical violation that should be escalated.

The implementation combines deterministic compliance rules with an optional Gemini check for semantic reason/action mismatch in `R-002`.

---

## 1. Architecture diagram

```text
                         ┌──────────────────────────┐
                         │  Firefighter session JSON │
                         └─────────────┬────────────┘
                                       │
                                       v
                         ┌──────────────────────────┐
                         │ app.engine.check_compliance │
                         └─────────────┬────────────┘
                                       │
               ┌───────────────────────┼────────────────────────┐
               │                       │                        │
               v                       v                        v
┌──────────────────────────┐ ┌──────────────────────────┐ ┌──────────────────────────┐
│ Deterministic rule engine │ │ Optional Gemini R-002     │ │ Verdict calibration       │
│ R-001, R-003...R-011      │ │ semantic mismatch check   │ │ PASS / NEEDS / REJECT     │
└─────────────┬────────────┘ └─────────────┬────────────┘ └─────────────┬────────────┘
              │                            │                            │
              └───────────────┬────────────┴──────────────┬─────────────┘
                              │                           │
                              v                           v
                ┌──────────────────────────┐   ┌──────────────────────────┐
                │ Structured verdict JSON   │   │ Suggested correction      │
                │ findings + confidence     │   │ for NEEDS_CORRECTION      │
                └─────────────┬────────────┘   └──────────────────────────┘
                              │
        ┌─────────────────────┼──────────────────────┐
        │                     │                      │
        v                     v                      v
┌──────────────┐     ┌────────────────┐      ┌────────────────────┐
│ Streamlit UI │     │ FastAPI backend │      │ run_eval.py runner │
│ ui/ui.py     │     │ app/main.py     │      │ train/test outputs │
└──────────────┘     └────────────────┘      └────────────────────┘
```

---

## 2. Repository structure

```text
.
├── app/
│   ├── engine.py          # compliance rule engine
│   ├── ai_helper.py       # optional Gemini helper for R-002
│   └── main.py            # optional FastAPI backend
├── data/
│   ├── train/
│   │   ├── sessions/      # labeled training sessions
│   │   └── labels.jsonl   # public labels for local evaluation
│   └── test/
│       └── sessions/      # public test sessions without labels
├── ui/
│   └── ui.py              # Streamlit controller interface
├── eval.py                # reference scoring script supplied with the dataset
├── run_eval.py            # prediction generator + local evaluation wrapper
├── requirements.txt
└── README.md
```

The public dataset contains labels only for the training split. The public test split intentionally contains sessions without labels, so local test metrics cannot be calculated unless labels are supplied separately.

---

## 3. Setup

### Windows PowerShell

```powershell
python.exe -m venv .venv
.\.venv\Scripts\Activate.ps1
python.exe -m pip install --upgrade pip
python.exe -m pip install -r requirements.txt
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt
```

---

## 4. Quick run commands

### Start the Streamlit UI

This is the main controller-facing interface. It allows a user to upload a session JSON, inspect the verdict and findings, and record a final controller decision.

Windows PowerShell:

```powershell
python.exe -m streamlit run ui/ui.py
```

macOS / Linux:

```bash
python3 -m streamlit run ui/ui.py
```

### Optional FastAPI backend

The Streamlit UI calls the engine directly, so the backend is not required for the UI. It is included as a separate API entry point for integrations or automated testing.

```powershell
python.exe -m uvicorn app.main:app --reload
```

Default local URL:

```text
http://127.0.0.1:8000
```

FastAPI interactive docs, if enabled:

```text
http://127.0.0.1:8000/docs
```

### Local evaluation on labeled train split

```powershell
python.exe run_eval.py --split train --disable-llm
```

This creates:

```text
output/train_predictions.jsonl
```

Because `data/train/labels.jsonl` exists, the script also runs `eval.py` and prints verdict metrics, confusion matrix, and per-rule precision/recall.

### Generate predictions for public test split

```powershell
python.exe run_eval.py --split test --disable-llm
```

This creates:

```text
output/test_predictions.jsonl
```

Metrics are skipped for this split because public test labels are intentionally not provided. The generated prediction file can be submitted and evaluated later using hidden labels.

### Manual reference evaluator command

For train predictions:

```powershell
python.exe eval.py --predictions output/train_predictions.jsonl --labels data/train/labels.jsonl
```

If test labels are provided later:

```powershell
python.exe eval.py --predictions output/test_predictions.jsonl --labels path\to\test_labels.jsonl
```

---

## 5. `run_eval.py` options

```text
--split train|test          Use data/<split>/sessions. Default: train.
--sessions-dir PATH         Custom folder with session JSON files.
--labels PATH               Optional labels JSONL file.
--output PATH               Custom output prediction file.
--output-dir PATH           Output directory when --output is not used. Default: output.
--eval-script PATH          Custom location of the reference eval.py.
--disable-llm               Force deterministic-only R-002 evaluation.
--no-eval                   Generate predictions without running eval.py.
--json-metrics              Ask eval.py to print metrics as JSON when labels are available.
```

Recommended submission artifacts from the runner:

```text
output/train_predictions.jsonl
output/test_predictions.jsonl
```

---

## 6. Environment variables and Gemini configuration

Gemini is optional. The deterministic rule engine works without an API key.

The recommended local `.env` file for Gemini-assisted mode is:

```env
GEMINI_API_KEY=YOUR_KEY_HERE
ENABLE_LLM_R002=true
GEMINI_MODEL=gemini-2.5-flash
```

`ENABLE_LLM_R002=true` enables the optional Gemini check for R-002. `GEMINI_MODEL=gemini-2.5-flash` was selected because it is fast and had a sufficient free-tier quota for this prototype during development.

To set the same variables manually on Windows PowerShell:

```powershell
$env:GEMINI_API_KEY="YOUR_KEY_HERE"
$env:ENABLE_LLM_R002="true"
$env:GEMINI_MODEL="gemini-2.5-flash"
```

To force deterministic-only mode:

```powershell
$env:ENABLE_LLM_R002="false"
```

Do not commit `.env` to Git. Add it to `.gitignore`:

```gitignore
.env
```

---

## 7. Compliance rules implemented

| Rule | Baseline/additional | Logic type | Description | Rationale |
|---|---|---|---|---|
| R-001 | Baseline | Deterministic | Missing, generic, or too-short reason code. | Vague emergency access reasons make controller review impossible and usually require clarification. |
| R-002 | Baseline | Hybrid: Gemini optional + deterministic fallback | Reason mentions one SAP module/system area while executed transactions belong to another. | Semantic mismatch is difficult to capture with pure keywords, but the fallback keeps the system reproducible without an API key. |
| R-003 | Baseline | Deterministic | Debug/debug-and-replace activity found in system logs. | Debugging during privileged production access is high risk and may bypass normal controls. |
| R-004 | Baseline | Deterministic | Direct table modification through sensitive maintenance paths without sufficient data-fix context. | Direct table changes can bypass application validation and change management. |
| R-005 | Baseline | Deterministic | OS-level command execution. | OS commands from SAP can affect the underlying system and require strong justification. |
| R-006 | Baseline | Deterministic | Excessive transaction or change-document volume for the stated reason. Approved bulk changes are allowed. | Volume inconsistent with the reason may indicate out-of-scope mass maintenance. |
| R-007 | Baseline | Deterministic | Out-of-hours access without evidence of an actual emergency. | Firefighter sessions outside business hours should explain why normal access/change windows were not sufficient. |
| R-008 | Baseline | Deterministic | Firefighter user and ticket requester are the same person. | Self-request/self-approval patterns weaken segregation of duties. |
| R-009 | Baseline | Deterministic | Session exceeds expected duration without re-justification. | Long privileged sessions should explain why extension was needed. |
| R-010 | Baseline | Deterministic | Known SoD conflict pairs, calibrated to avoid false rejection of normal payment-run remediation. | Combining sensitive maintenance and execution activities in one session can create fraud or control risk. |
| R-011 | Additional | Deterministic | Empty or no-activity firefighter session. | A privileged session with no logged business action should be clarified before approval. |

### Rule changes made after initial calibration

- `R-006` was adjusted to avoid flagging approved bulk updates when the reason references a change request or pre-approved mass action.
- `R-007` was adjusted to avoid flagging valid overnight emergencies when the reason clearly mentions an incident, outage, failed job, monitoring alert, or production emergency.
- `R-010` was adjusted so that a vendor unblock followed by `F110` can pass when the reason clearly describes failed payment-run remediation.
- `R-012` was not kept as a standalone finding because `/NEX` and forceful logoff patterns created too many false positives in the visible labeled data. It can be reintroduced later as a low-severity supporting signal after stronger validation.

---

## 8. Deterministic logic vs. LLM

Most of the system is deterministic because audit review needs to be reproducible and explainable. Rules such as R-001, R-003, R-004, R-005, R-006, R-007, R-008, R-009, R-010, and R-011 rely on concrete evidence from the JSON input:

- transaction codes,
- change log count and changed tables,
- system log messages,
- OS command log entries,
- requester identity,
- session duration,
- timestamps,
- reason-code keywords.

Gemini is used only as an optional helper for `R-002`, where the task is more semantic: comparing the stated business reason with the actual set of SAP transactions. This helps with cases such as a reason mentioning HR payroll while the user performs vendor master or payment activities.

The LLM is intentionally not required for the project to run. If Gemini is disabled, missing, rate-limited, or unavailable, `R-002` falls back to deterministic SAP module mapping. This keeps local evaluation stable and makes the project easier to run during review.

---

## 9. Verdict logic

The verdict is not based only on the highest severity. This was a deliberate design choice to reduce false rejections.

General behavior:

- no findings -> `PASS`,
- critical findings -> usually `REJECT`,
- clear high-risk violations such as direct table modification, OS command use, mass update abuse, self-approval, or SoD conflict -> `REJECT`,
- ambiguous high-severity semantic mismatch without actual changes -> usually `NEEDS_CORRECTION`,
- medium-only findings -> usually `NEEDS_CORRECTION`.

This means that not every `high` finding automatically becomes `REJECT`. Some high-risk findings need controller clarification rather than immediate escalation when the evidence is incomplete.

---

## 10. Suggested corrections

For every `NEEDS_CORRECTION` verdict, the engine generates a `suggested_correction` object containing:

- a draft message to the firefighter,
- specific clarification requests based on triggered rules,
- a suggested rewrite of the reason code when the original reason is vague or incomplete.

Example situations covered:

- vague reason code,
- reason/action mismatch,
- out-of-hours session without emergency wording,
- long session without re-justification,
- direct maintenance requiring data-fix or change-request explanation,
- mass update requiring scope and approval details.

---

## 11. Local evaluation result

The labeled training split was used for local self-evaluation.

| Metric | Value |
|---|---:|
| Accuracy | 1.000 |
| Macro F1 | 1.000 |
| PASS F1 | 1.000 |
| REJECT F1 | 1.000 |
| NEEDS_CORRECTION F1 | 1.000 |

This result is for the visible labeled training split only. I do not assume it will generalize perfectly to the private held-out labels. The public test split does not include labels, so `run_eval.py --split test` generates predictions without calculating metrics.

---

## 12. Known failure modes

1. **Client-specific abbreviations in reason codes.** A reason such as `monthly VMD fix per P2P ops` may be meaningful for a specific client, but the deterministic keyword map may treat it as vague or mismatched.

2. **Approved SoD exceptions are not fully known.** The system can flag a sensitive transaction combination even when a client has a documented compensating control or emergency exception outside the JSON file.

3. **Ticket and change-request references are not externally verified.** A reason may mention `CHG` or `INC`, but the tool does not call ServiceNow, Jira, or SAP GRC to confirm that the approval really exists and matches the performed action.

4. **Timezone and shift-calendar assumptions are simplified.** The session timestamps are UTC, and R-007 does not know client-specific business hours, holidays, night shifts, or regional support schedules.

5. **Direct table maintenance may be over- or under-classified.** Without the actual attached data-fix approval, some legitimate table maintenance may look suspicious, while some risky table changes may look justified because the reason text is well written.

6. **LLM output can vary when enabled.** Gemini is only used for R-002 and has a deterministic fallback, but model wording or confidence may still vary between calls if LLM mode is enabled.

---

## 13. Cost estimate per session

### Deterministic-only mode

```text
Model calls: 0
Model cost: 0
```

This is the recommended mode for reproducible local evaluation.

### Gemini-enabled mode for R-002

The design makes at most one LLM call per session, only for semantic reason/action comparison.

Approximate token usage per session:

```text
Input:  ~700-1,200 tokens
Output: ~80-200 tokens
Total:  ~800-1,400 tokens per reviewed session
```

I selected `gemini-2.5-flash` for the prototype because it is, at the time of development, my free-tier quota was sufficient for local testing, approximately 5 requests per minute on my account. Actual limits and costs may vary by Google AI Studio account, billing tier, model, and current provider pricing.

The cost can be estimated as:

```text
(input_tokens / 1,000,000 * input_price_per_1M_tokens)
+
(output_tokens / 1,000,000 * output_price_per_1M_tokens)
```

Because the LLM is limited to one small semantic check, the expected cost per session should remain very low. The system can also be run with `--disable-llm` for zero model cost.

---

## 14. What I would build next with another week

1. **ServiceNow/Jira/SAP GRC integration** to verify ticket status, requester, approvals, change request scope, and emergency classification.

2. **Client-configurable SoD matrix** instead of the compact built-in rule set. This would allow each client to maintain its own conflict pairs and severity levels.

3. **Timezone-aware business calendar** for R-007, including local holidays, support shifts, and client-specific emergency windows.

4. **Batch review workflow in the UI**, including ZIP upload, filtering by verdict/severity, and export of controller decisions.

5. **Reviewer feedback loop**, storing PASS/REJECT/SEND-BACK overrides and using them as regression tests for future rule changes.

---

## 15. Notes for reviewers

- The visible training labels were used only for local calibration and sanity-checking.
- The public test split has no labels, so the repository generates `output/test_predictions.jsonl` rather than reporting local test metrics.
- The system is designed to run deterministically without external services.
- Gemini support is optional and isolated to R-002 so failures in the LLM path do not block review.
