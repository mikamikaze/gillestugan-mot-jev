"""Ask Jev (OpenRouter Decisions API) about the statements in statements.json.

Usage:
  python fetch.py --test    send only the first statement, print request and raw response

The key is read from the OPENROUTER_API_KEY environment variable or from .env.
It is never printed.
"""
import json
import os
import sys
import urllib.error
import urllib.request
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
    return {
        "type": "noul",
        "instructions": f'Skulle en slumpvis vald person i rummet svara ja på påståendet: "{text}"?',
        "criteria": {
            "true": "Personen håller med om påståendet och röstar ja.",
            "false": "Personen håller inte med om påståendet och röstar nej.",
        },
    }


def main():
    sys.stdout.reconfigure(errors="replace")
    if sys.argv[1:] != ["--test"]:
        sys.exit("Only --test exists so far. The full run is added once the test call is approved.")

    data = json.loads((HERE / "statements.json").read_text(encoding="utf-8"))
    statements = data["statements"][:1]
    body = {
        "model": MODEL,
        "state": data["state"],
        "questions": {s["id"]: question(s["text"]) for s in statements},
    }
    print("REQUEST BODY")
    print(json.dumps(body, indent=2, ensure_ascii=False))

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
        with urllib.request.urlopen(request, timeout=60) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        sys.exit(f"HTTP {error.code}: {error.read().decode('utf-8', 'replace')}")
    except urllib.error.URLError as error:
        sys.exit(f"Network error: {error.reason}")

    print("\nRAW RESPONSE")
    try:
        print(json.dumps(json.loads(raw), indent=2, ensure_ascii=False))
    except json.JSONDecodeError:
        print(raw)


if __name__ == "__main__":
    main()
