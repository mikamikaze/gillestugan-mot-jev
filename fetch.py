"""Ask Jev (OpenRouter Decisions API) about the statements in statements.json.

Usage:
  python fetch.py --test    send only the first statement, print request and raw response
  python fetch.py           send all statements in ONE request, write results.json and results.js

The key is read from the OPENROUTER_API_KEY environment variable or from .env.
It is never printed.
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
URL = "https://openrouter.ai/api/alpha/decisions"
MODEL = "typesafe/jev-1.13"


def load_key():
    key = os.environ.get("OPENROUTER_API_KEY", "")
    env_file = HERE / ".env"
    if not key and env_file.exists():
        # utf-8-sig: Notepad may add a byte order mark
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            name, _, value = line.partition("=")
            if name.strip() == "OPENROUTER_API_KEY":
                key = value.strip().strip("\"'")
    if not key:
        sys.exit("Missing OPENROUTER_API_KEY. Copy .env.example to .env and add your key.")
    return key


def question(text):
    # index.html shows this instruction under rule 2 on its first page. Keep the wording the same.
    return {
        "type": "noul",
        "instructions": f'Would a randomly chosen person in the room answer yes to the claim: "{text}"?',
        "criteria": {
            "true": "The person agrees with the claim and votes yes.",
            "false": "The person disagrees with the claim and votes no.",
        },
    }


def main():
    sys.stdout.reconfigure(errors="replace")
    args = sys.argv[1:]
    if args not in ([], ["--test"]):
        sys.exit("Usage: python fetch.py [--test]")
    test = args == ["--test"]

    data = json.loads((HERE / "statements.json").read_text(encoding="utf-8"))
    statements = data["statements"][:1] if test else data["statements"]
    body = {
        "model": MODEL,
        "state": data["state"],
        "questions": {s["id"]: question(s["text"]) for s in statements},
    }
    if test:
        print("REQUEST BODY")
        print(json.dumps(body, indent=2, ensure_ascii=False))
        print()

    request = urllib.request.Request(
        URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {load_key()}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=60) as http_response:
            raw = http_response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        sys.exit(f"HTTP {error.code}: {error.read().decode('utf-8', 'replace')}")
    except urllib.error.URLError as error:
        sys.exit(f"Network error: {error.reason}")

    try:
        response = json.loads(raw)
    except json.JSONDecodeError:
        sys.exit(f"Response is not JSON:\n{raw}")
    print("RAW RESPONSE")
    print(json.dumps(response, indent=2, ensure_ascii=False))
    if test:
        return

    # A refusal or a missing answer means "not answered", never "no".
    results = []
    for s in statements:
        answer = response.get("answers", {}).get(s["id"], {})
        probability = answer.get("noul")
        usable = answer.get("type") == "noul" and isinstance(probability, (int, float))
        if not usable or not 0 <= probability <= 1:
            sys.exit(f"\nNo usable answer for '{s['id']}': {answer}. Nothing written.")
        results.append({"id": s["id"], "text": s["text"], "jev": probability})

    out = json.dumps(
        {
            "model": response.get("model", MODEL),
            "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "statements": results,
        },
        indent=2,
        ensure_ascii=False,
    )
    (HERE / "results.json").write_text(out + "\n", encoding="utf-8")
    # Same data as a script, so index.html works when opened from disk (file://).
    (HERE / "results.js").write_text("window.RESULTS = " + out + ";\n", encoding="utf-8")
    print(f"\nWrote results.json and results.js ({len(results)} statements).")


if __name__ == "__main__":
    main()
