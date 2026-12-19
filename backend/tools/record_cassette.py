"""Record the REAL AI's answers for your demo messages, so the stage demo can replay them offline.

Run once on good Wi-Fi, with your key in .env:   python -m backend.tools.record_cassette
Then commit backend/demo/cassettes.json. On stage set DEMO_MODE=1 and the app replays these recordings
instantly, even with no internet. (Recordings are only used for these exact messages.)
"""
import json
import os
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env", encoding="utf-8-sig")
os.environ.pop("DEMO_MODE", None)  # we want the live AI here

from backend.app import ai, example  # noqa: E402
from backend.app.brief import load_checklist  # noqa: E402


def main():
    if not ai.is_configured():
        raise SystemExit("Add your GEMINI_API_KEY to the .env file first.")
    todo = json.loads((ROOT / "backend" / "demo" / "demo_messages.json").read_text(encoding="utf-8"))
    todo += [{"type": e["type"], "messages": e["messages"]} for e in example.EXAMPLES]
    for n, item in enumerate(todo, 1):
        try:
            extraction, info = ai.extract_with_info(item["messages"], item["type"], load_checklist(item["type"]))
            ai.cassette_record(item["messages"], item["type"], extraction, f"live AI ({info['model'] or 'cache'}), recorded {date.today()}")
            print(f"{n}/{len(todo)} recorded: {item['messages'][0][:60]}")
        except ai.AIError as exc:
            print(f"{n}/{len(todo)} FAILED: {exc}")
        time.sleep(7)  # stay inside the free limit


if __name__ == "__main__":
    main()
