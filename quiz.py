"""CLI quiz for the ISED Basic Qualification question bank.

Run:
    python quiz.py                  # shuffle all 984 questions
    python quiz.py --limit 50       # only 50 questions this session
    python quiz.py --section B-001  # restrict to a chapter
    python quiz.py --misses         # drill only previously-missed questions
    python quiz.py --reset          # wipe stats and start fresh
    python quiz.py --shuffle-opts   # also shuffle the A/B/C/D order each prompt

Stats are stored in stats.json next to this script, so progress and missed
questions persist across sessions.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUESTIONS_FILE = HERE / "questions.json"
STATS_FILE = HERE / "stats.json"

# ANSI colours — falls back gracefully if the terminal doesn't render them.
GREEN = "\033[92m"
RED = "\033[91m"
DIM = "\033[2m"
BOLD = "\033[1m"
RESET = "\033[0m"


def load_questions() -> list[dict]:
    if not QUESTIONS_FILE.exists():
        sys.exit(f"questions.json not found. Run parse_questions.py first.")
    return json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))


def load_stats() -> dict:
    if STATS_FILE.exists():
        return json.loads(STATS_FILE.read_text(encoding="utf-8"))
    return {"per_question": {}, "sessions": 0, "total_seen": 0, "total_correct": 0}


def save_stats(stats: dict) -> None:
    STATS_FILE.write_text(json.dumps(stats, indent=2), encoding="utf-8")


def filter_questions(qs: list[dict], args, stats: dict) -> list[dict]:
    if args.section:
        prefix = args.section.upper()
        qs = [q for q in qs if q["id"].startswith(prefix) or q["section"].startswith(prefix)]
        if not qs:
            sys.exit(f"No questions match section {args.section!r}.")

    if args.misses:
        miss_ids = {
            qid for qid, s in stats["per_question"].items()
            if s.get("wrong", 0) > s.get("right", 0)
        }
        qs = [q for q in qs if q["id"] in miss_ids]
        if not qs:
            sys.exit("No missed questions on record. Take a session first!")

    return qs


def prompt_letter() -> str | None:
    """Read a single letter from stdin. Returns None on quit, '?' for help."""
    while True:
        try:
            raw = input("Your answer (A/B/C/D, ?=help, q=quit): ").strip().upper()
        except EOFError:
            return None
        if raw in ("Q", "QUIT", "EXIT"):
            return None
        if raw in ("?", "H", "HELP"):
            return "?"
        if raw in ("A", "B", "C", "D"):
            return raw
        print("  (please enter A, B, C, D, ? or q)")


def show_question(q: dict, idx: int, total: int, opt_order: list[str]) -> None:
    print(f"\n{BOLD}[{idx}/{total}] {q['id']}{RESET}  {DIM}(section {q['section']}){RESET}")
    print(f"  {q['stem']}\n")
    for displayed_letter, real_letter in zip("ABCD", opt_order):
        print(f"  {displayed_letter}) {q['options'][real_letter]}")
    print()


def run_session(questions: list[dict], stats: dict, shuffle_opts: bool, limit: int | None) -> None:
    order = list(range(len(questions)))
    random.shuffle(order)
    if limit:
        order = order[:limit]
    total = len(order)
    right = wrong = skipped = 0

    print(f"\n{BOLD}=== ISED Basic Qualification Quiz ==={RESET}")
    print(f"{total} question(s) loaded. Type 'q' to stop early.\n")

    for i, qi in enumerate(order, 1):
        q = questions[qi]
        opt_order = list("ABCD")
        if shuffle_opts:
            random.shuffle(opt_order)
        show_question(q, i, total, opt_order)

        while True:
            answer = prompt_letter()
            if answer is None:
                print("\nStopping session.")
                _record_session(stats, right, wrong, skipped + (total - i + 1) - 1)
                save_stats(stats)
                _print_summary(right, wrong, skipped + (total - i + 1) - 1)
                return
            if answer == "?":
                # Reveal the answer and move on, marked as wrong (used the hint).
                correct_letter = q["answer"]
                # Find which displayed slot is the correct one
                displayed = "ABCD"[opt_order.index(correct_letter)]
                print(f"  {DIM}Answer: {displayed}) {q['options'][correct_letter]}{RESET}")
                _mark(stats, q["id"], False)
                wrong += 1
                break
            # Map displayed letter back to real option letter
            chosen_real = opt_order["ABCD".index(answer)]
            if chosen_real == q["answer"]:
                print(f"  {GREEN}Correct.{RESET}\n")
                _mark(stats, q["id"], True)
                right += 1
            else:
                correct_displayed = "ABCD"[opt_order.index(q["answer"])]
                print(
                    f"  {RED}Wrong.{RESET} Correct answer: "
                    f"{correct_displayed}) {q['options'][q['answer']]}\n"
                )
                _mark(stats, q["id"], False)
                wrong += 1
            break

    _record_session(stats, right, wrong, skipped)
    save_stats(stats)
    _print_summary(right, wrong, skipped)


def _mark(stats: dict, qid: str, correct: bool) -> None:
    rec = stats["per_question"].setdefault(qid, {"right": 0, "wrong": 0})
    if correct:
        rec["right"] += 1
        stats["total_correct"] += 1
    else:
        rec["wrong"] += 1
    stats["total_seen"] += 1


def _record_session(stats: dict, right: int, wrong: int, skipped: int) -> None:
    stats["sessions"] += 1


def _print_summary(right: int, wrong: int, skipped: int) -> None:
    answered = right + wrong
    pct = (right / answered * 100) if answered else 0.0
    print(f"\n{BOLD}=== Session summary ==={RESET}")
    print(f"  Answered: {answered}   Correct: {GREEN}{right}{RESET}   "
          f"Wrong: {RED}{wrong}{RESET}   Skipped: {skipped}")
    print(f"  Score:    {pct:.1f}%")


def cmd_stats() -> None:
    stats = load_stats()
    total = len(stats["per_question"])
    if total == 0:
        print("No history yet.")
        return
    print(f"{BOLD}=== Lifetime stats ==={RESET}")
    print(f"  Sessions completed:  {stats['sessions']}")
    print(f"  Total prompts seen:  {stats['total_seen']}")
    print(f"  Total correct:       {stats['total_correct']}")
    if stats['total_seen']:
        print(f"  Lifetime accuracy:   {stats['total_correct'] / stats['total_seen'] * 100:.1f}%")
    print(f"  Distinct questions touched: {total} / 984")

    miss = [(qid, r) for qid, r in stats["per_question"].items() if r.get("wrong", 0) > r.get("right", 0)]
    print(f"\n  Currently 'missed' (wrong > right): {len(miss)}")
    if miss:
        print("  Top 10 troublesome by net wrong:")
        miss.sort(key=lambda kv: kv[1]["wrong"] - kv[1]["right"], reverse=True)
        for qid, r in miss[:10]:
            print(f"    {qid}  right={r.get('right',0)} wrong={r.get('wrong',0)}")


def main() -> int:
    ap = argparse.ArgumentParser(description="ISED Basic Qualification practice quiz")
    ap.add_argument("--limit", type=int, default=None, help="cap this session to N questions")
    ap.add_argument("--section", type=str, default=None,
                    help="restrict to a section prefix, e.g. B-001 or B-005-002")
    ap.add_argument("--misses", action="store_true",
                    help="only ask questions you've gotten wrong more than right")
    ap.add_argument("--reset", action="store_true", help="wipe stats and exit")
    ap.add_argument("--shuffle-opts", action="store_true",
                    help="also shuffle the A/B/C/D order each prompt (anti-memorization)")
    ap.add_argument("--stats", action="store_true", help="show lifetime stats and exit")
    args = ap.parse_args()

    if args.reset:
        if STATS_FILE.exists():
            STATS_FILE.unlink()
        print("Stats reset.")
        return 0
    if args.stats:
        cmd_stats()
        return 0

    questions = load_questions()
    stats = load_stats()
    questions = filter_questions(questions, args, stats)
    run_session(questions, stats, args.shuffle_opts, args.limit)
    return 0


if __name__ == "__main__":
    sys.exit(main())
