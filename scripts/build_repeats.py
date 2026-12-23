#!/usr/bin/env python3
"""Build repeats_5.json, the list of repeated Wordle solutions, from played_5.json.

Usage:
    build_repeats.py          write repeats_5.json
    build_repeats.py --check  exit 1 if repeats_5.json is missing or its repeats
                              are not the ones played_5.json implies
"""

import argparse
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLAYED = ROOT / "played_5.json"
REPEATS = ROOT / "repeats_5.json"

# Game #0 was the puzzle for 19 June 2021; there is one game per day.
GAME_ZERO = date(2021, 6, 19)


def build(data):
    """Return the contents of repeats_5.json for the played_5.json data."""
    repeats = []
    seen = {}  # word -> (its latest game so far, times it has appeared)
    for game, word in sorted((int(k), w) for k, w in data["played"].items()):
        previous, count = seen.get(word, (None, 0))
        seen[word] = (game, count + 1)
        if count:
            repeats.append(
                {
                    "game": game,
                    "date": (GAME_ZERO + timedelta(days=game)).isoformat(),
                    "word": word,
                    "previous_game": previous,
                    "days_since_previous": game - previous,
                    "occurrence": count + 1,
                }
            )
    repeats.reverse()
    return {
        "info": "Repeated NYT Wordle solutions",
        "last_update": data["last_update"],
        "repeat_count": len(repeats),
        "repeats": repeats,
    }


def check(expected):
    """Return what is wrong with repeats_5.json, or None if it is up to date."""
    try:
        actual = json.loads(REPEATS.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return f"{REPEATS.name} is missing"
    except ValueError as error:
        return f"{REPEATS.name} is not valid JSON: {error}"
    if not isinstance(actual, dict):
        return f"{REPEATS.name} is not a JSON object"
    # last_update is left out: it changes every day, the repeats do not.
    wrong = [k for k in ("repeat_count", "repeats") if actual.get(k) != expected[k]]
    if wrong:
        return f"{REPEATS.name} does not match {PLAYED.name}: {', '.join(wrong)}"
    return None


def main():
    parser = argparse.ArgumentParser(description="Build repeats_5.json from played_5.json.")
    parser.add_argument(
        "--check", action="store_true", help="compare repeats_5.json instead of writing it"
    )
    args = parser.parse_args()

    expected = build(json.loads(PLAYED.read_text(encoding="utf-8")))

    if args.check:
        problem = check(expected)
        if problem:
            print(problem)
            return 1
        print(f"{REPEATS.name}: {expected['repeat_count']} repeats, up to date")
        return 0

    # Replace the file in one step, so a failed run never leaves half of it.
    temporary = REPEATS.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(expected, indent=4) + "\n", encoding="utf-8")
    os.replace(temporary, REPEATS)
    print(f"Wrote {REPEATS.name} with {expected['repeat_count']} repeats")
    return 0


if __name__ == "__main__":
    sys.exit(main())
