# run_eval.py
import os
import json
import glob
import time
import subprocess
from app.engine import check_compliance

def main():
    # Preparing folders and paths
    input_dir = "data/train/sessions"
    labels_file = "data/train/labels.jsonl"
    output_dir = "output"
    output_file = os.path.join(output_dir, "train_predictions.jsonl")

    os.makedirs(output_dir, exist_ok=True)

    # We are looking for all JSON files in the train/sessions folder
    session_files = glob.glob(os.path.join(input_dir, "*.json"))
    
    if not session_files:
        print(f"Error: No files found in {input_dir}")
        return

    print(f"Found {len(session_files)} files to be processed.")
    print("Starting the analysis (a 13-second delay has been added to avoid exceeding the free limits of the Gemini API).")
    print("-" * 50)

    # Main loop for analyzing files
    with open(output_file, "w", encoding="utf-8") as out_f:
        for idx, filepath in enumerate(session_files, 1):
            with open(filepath, "r", encoding="utf-8") as in_f:
                session_data = json.load(in_f)
            
            session_id = session_data.get("session_id", "unknown")
            print(f"[{idx}/{len(session_files)}] Session analysis: {session_id}...")
            
            # Rule engine
            verdict_obj = check_compliance(session_data)
            
            # Convert a Pydantic object to a dictionary and save it to JSONL
            try:
                verdict_dict = verdict_obj.model_dump(exclude_none=True)
            except AttributeError:
                verdict_dict = verdict_obj.dict(exclude_none=True)
                
            out_f.write(json.dumps(verdict_dict) + "\n")
            
            # Pause to prevent the free Gemini API from blocking us (5 requests per minute)
            time.sleep(13)

    print("-" * 50)
    print(f"Analysis complete! Results saved to: {output_file}")
    
    # Running the eval.py evaluation script
    print("\nRunning the evaluation script (eval.py)...\n")
    try:
        subprocess.run([
            "python", "eval.py",
            "--predictions", output_file,
            "--labels", labels_file
        ], check=True)
    except subprocess.CalledProcessError as e:
        print(f"Error during startup eval.py: {e}")

if __name__ == "__main__":
    main()