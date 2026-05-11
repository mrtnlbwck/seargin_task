# run_eval.py
import glob
import json
import os
import subprocess
import sys

from app.engine import check_compliance


def main():
    input_dir = "data/train/sessions"
    labels_file = "data/train/labels.jsonl"
    output_dir = "output"
    output_file = os.path.join(output_dir, "train_predictions.jsonl")

    os.makedirs(output_dir, exist_ok=True)

    session_files = sorted(glob.glob(os.path.join(input_dir, "*.json")))
    if not session_files:
        print(f"Error: no JSON files found in {input_dir}")
        return

    print(f"Found {len(session_files)} files to process.")
    print("Running deterministic compliance engine...")
    print("-" * 50)

    with open(output_file, "w", encoding="utf-8") as out_f:
        for idx, filepath in enumerate(session_files, 1):
            with open(filepath, "r", encoding="utf-8") as in_f:
                session_data = json.load(in_f)

            session_id = session_data.get("session_id", "unknown")
            print(f"[{idx}/{len(session_files)}] Analyzing {session_id}...")

            verdict_obj = check_compliance(session_data)

            try:
                verdict_dict = verdict_obj.model_dump(exclude_none=True)
            except AttributeError:  # Pydantic v1 fallback
                verdict_dict = verdict_obj.dict(exclude_none=True)

            out_f.write(json.dumps(verdict_dict) + "\n")

    print("-" * 50)
    print(f"Analysis complete. Results saved to: {output_file}")

    print("\nRunning evaluation script...\n")
    try:
        subprocess.run(
            [
                sys.executable,
                "eval.py",
                "--predictions",
                output_file,
                "--labels",
                labels_file,
            ],
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        print(f"Error while running eval.py: {exc}")


if __name__ == "__main__":
    main()
