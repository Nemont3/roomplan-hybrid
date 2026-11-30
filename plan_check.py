#!/usr/bin/env python3
"""RoomPlan Hybrid: the one cloud half of the entry.

Takes a captured room's structured summary (JSON: dimensions, wall list,
measurement sources, anchor-rule status, and the on-device result) and
makes exactly ONE Gemini call that returns a plain-language plan check:
what looks inconsistent, and what to re-measure first.

The on-device half (LiDAR capture, cleanup, anchor rule: verified
tape/laser numbers never move) already happened before this script runs.
This script never changes geometry. It reads the settled plan and asks
Gemini to sanity-check it, then writes a side-by-side report so the
hybrid split is visible: device result on the left, cloud check on the
right.

Usage:
    GEMINI_API_KEY=<key> python3 plan_check.py sample-room.json
    python3 plan_check.py sample-room.json --print-prompt   # no call

The API key comes from the GEMINI_API_KEY environment variable (Gemini
API free tier). Without it the script stops and says so; it never
invents a check result.

In the shipped iOS app this same single call is made through Firebase
AI Logic; this standalone script is the runnable proof of the call
path, using the Gemini API directly with the same prompt and payload
shape.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

MODEL = "gemini-3.5-flash"
ENDPOINT = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{MODEL}:generateContent"
)

SYSTEM_INSTRUCTION = (
    "You are the cloud plan-checker for a floor-plan capture app. The "
    "phone has already captured the room with LiDAR, settled the "
    "geometry on device, and applied the anchor rule: measurements the "
    "user verified with a tape or laser are fixed and must never be "
    "treated as wrong. Your job is a sanity check only. Read the "
    "room's structured summary and answer in plain language: "
    "(1) anything that looks inconsistent, such as opposite walls that "
    "should match but do not, wall runs that do not add up to the "
    "room dimensions, or an area that does not fit the dimensions; "
    "(2) what the user should re-measure first, in order, preferring "
    "unverified scan measurements over verified ones; "
    "(3) if everything is consistent, say so plainly. "
    "Never suggest changing a verified (tape/laser) measurement. "
    "Keep it short: a few sentences per point, no tables, no code."
)


def build_prompt(room: dict) -> str:
    """Assemble the single user prompt from the room summary."""
    return (
        "Here is the settled on-device plan for one room, as JSON. "
        "Check it and tell me what to re-measure first.\n\n"
        + json.dumps(room, indent=2)
    )


def call_gemini(prompt: str, api_key: str) -> str:
    """Make the one Gemini call and return the response text."""
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1024},
    }
    req = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    parts = body["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


def render_report(room: dict, check_text: str, model: str) -> str:
    """Side-by-side report: on-device result next to the cloud check."""
    dev = room.get("on_device_result", {})
    lines = [
        f"# Plan check: {room.get('room_name', 'unnamed room')}",
        "",
        f"Checked {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} "
        f"with {model} (one Gemini call, free tier).",
        "",
        "## On device (already settled before the call)",
        "",
        f"- Room: {room.get('room_name', 'unnamed')}",
        f"- Dimensions: {dev.get('dimensions', 'not recorded')}",
        f"- Area: {dev.get('area', 'not recorded')}",
        f"- Walls settled: {dev.get('walls_settled', 'not recorded')}",
        f"- Anchor rule: {dev.get('anchor_rule', 'not recorded')}",
        "",
        "## Cloud check (Gemini)",
        "",
        check_text,
        "",
    ]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    print_prompt = "--print-prompt" in argv
    if len(args) != 1:
        print(__doc__)
        return 2
    with open(args[0], encoding="utf-8") as fh:
        room = json.load(fh)

    prompt = build_prompt(room)
    if print_prompt:
        print("SYSTEM INSTRUCTION:\n" + SYSTEM_INSTRUCTION)
        print("\nUSER PROMPT:\n" + prompt)
        return 0

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print(
            "ERROR: GEMINI_API_KEY is not set, so no Gemini call was "
            "made and no plan check exists.\n"
            "Set it to a Gemini API key (free tier is enough) and run "
            "again:\n"
            "  GEMINI_API_KEY=<key> python3 plan_check.py " + args[0],
            file=sys.stderr,
        )
        return 1

    try:
        check_text = call_gemini(prompt, api_key)
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:500]
        print(f"ERROR: Gemini call failed with HTTP {exc.code}: {detail}",
              file=sys.stderr)
        return 1
    except (urllib.error.URLError, KeyError, IndexError) as exc:
        print(f"ERROR: Gemini call failed: {exc}", file=sys.stderr)
        return 1

    report = render_report(room, check_text, MODEL)
    out_path = os.path.splitext(args[0])[0] + ".plan-check.md"
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(report)
    print(report)
    print(f"[saved to {out_path}]")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
