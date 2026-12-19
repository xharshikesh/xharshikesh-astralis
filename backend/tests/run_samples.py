"""Runs the sample messages through the REAL AI so you can read the results.

Run from the scopeline folder:   python -m backend.tests.run_samples
"""
import json
import time
from pathlib import Path

from dotenv import load_dotenv

from backend.app import ai
from backend.app.brief import build_brief, load_checklist

load_dotenv(Path(__file__).resolve().parents[2] / ".env", encoding="utf-8-sig")
samples = json.loads((Path(__file__).parent / "sample_messages.json").read_text(encoding="utf-8"))

for number, sample in enumerate(samples, 1):
    message, kind = sample["text"], sample["type"]
    print(f"\n=== {number}. {message}")
    try:
        brief = build_brief(ai.extract([message], kind, load_checklist(kind)), [message], kind)
        for item in brief["confirmed"]:
            print(f'  CONFIRMED: {item["text"]}   <- "{item["quote"]}"')
        for item in brief["assumed"]:
            print(f'  ASSUMED:   {item["text"]}')
    except ai.AIError as exc:
        print("  FAILED:", exc)
    time.sleep(7)  # stay inside the free limit
