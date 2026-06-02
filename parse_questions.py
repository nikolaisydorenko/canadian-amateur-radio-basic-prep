"""Parse the ISED Basic Question Bank PDF into a structured JSON file.

The PDF lays out two columns per page, up to 5 questions per column. Each
question cell looks like:

    B-001-001-001    (C)
    Which document assigns the authority to
    make Canadian regulations governing
    radiocommunications?
    A   The Standards for the Operation of Radio
        Stations in the Amateur Radio Service
    B   The International Telecommunication
        Union's Radio Regulations
    C   The Radiocommunication Act
    D   The Broadcasting Act

We anchor on the question identifiers (B-XXX-XXX-XXX). For each anchor we
build a rectangular cell bounded by the next ID in the same column and pull
the words inside, then split stem/options on the option-label letters (which
sit at a slightly more-left x than the rest of the text).

Run:
    python parse_questions.py
Outputs: questions.json next to this script.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Iterable

import fitz

HERE = Path(__file__).resolve().parent
SRC = HERE / "amateur_basic_questions_en.pdf"
OUT = HERE / "questions.json"

QID_RE = re.compile(r"B-\d{3}-\d{3}-\d{3}")
ANS_RE = re.compile(r"\(([A-D])\)")

# Column geometry (page is 612 x 792 pt letter)
LEFT_COL_X_MIN, LEFT_COL_X_MAX = 0, 250
RIGHT_COL_X_MIN, RIGHT_COL_X_MAX = 250, 612
PAGE_BOTTOM_MARGIN = 770  # avoid footer

# Option-label letters sit at the column's left edge; option text starts ~15pt to the right.
LABEL_REL_X_MAX = 15  # label is within this many pts of column left edge


def _word_text(words: Iterable) -> str:
    """Join word tuples into a single space-separated string, in reading order."""
    ws = sorted(words, key=lambda w: (round(w[1] / 3), w[0]))
    return " ".join(w[4] for w in ws).strip()


def _parse_cell(words: list, col_left_x: float) -> dict:
    """Given words inside one question's cell, split stem and four options.

    col_left_x is the x where labels A/B/C/D appear (column-relative).
    """
    label_x_max = col_left_x + LABEL_REL_X_MAX
    # Identify the four label letters. A stem that starts with "A " or "A.B.C.s"
    # would put a stray A/B/C/D at the label x position above the real labels,
    # so we take the *latest* (highest-y) occurrence of each letter — the real
    # labels always sit at the bottom of the cell.
    label_y: dict[str, float] = {}
    label_word_ids: set[tuple] = set()
    for w in words:
        x0, y0, _, _, txt, *_ = w
        if x0 <= label_x_max and txt in ("A", "B", "C", "D"):
            if txt not in label_y or y0 > label_y[txt]:
                label_y[txt] = y0
                label_word_ids = {wid for wid in label_word_ids if wid[2] != txt}
                label_word_ids.add((x0, y0, txt))

    if any(k not in label_y for k in ("A", "B", "C", "D")):
        return {"_error": f"missing labels: have {sorted(label_y)}"}

    y_a, y_b, y_c, y_d = (label_y[k] for k in "ABCD")
    if not (y_a < y_b < y_c < y_d):
        return {"_error": f"labels out of order: {label_y}"}

    # Body = every word EXCEPT the question ID, answer marker, and label letters.
    body = []
    for w in words:
        if QID_RE.fullmatch(w[4]) or ANS_RE.fullmatch(w[4]):
            continue
        # Drop the four solitary label letters we identified above.
        if w[0] <= label_x_max and w[4] in ("A", "B", "C", "D") \
                and (w[0], w[1], w[4]) in label_word_ids:
            continue
        body.append(w)

    TOL = 3.0  # y-tolerance for "on the same line as the label"
    stem_ws = [w for w in body if w[1] < y_a - TOL]
    opt_a_ws = [w for w in body if y_a - TOL <= w[1] < y_b - TOL]
    opt_b_ws = [w for w in body if y_b - TOL <= w[1] < y_c - TOL]
    opt_c_ws = [w for w in body if y_c - TOL <= w[1] < y_d - TOL]
    opt_d_ws = [w for w in body if w[1] >= y_d - TOL]

    return {
        "stem": _word_text(stem_ws),
        "options": {
            "A": _word_text(opt_a_ws),
            "B": _word_text(opt_b_ws),
            "C": _word_text(opt_c_ws),
            "D": _word_text(opt_d_ws),
        },
    }


def parse_page(page) -> list[dict]:
    """Extract every question on a single page."""
    words = page.get_text("words")
    # Find IDs with their answers.
    anchors = []  # (qid, answer, x0, y0)
    for w in words:
        if QID_RE.fullmatch(w[4]):
            qid = w[4]
            y0 = w[1]
            x0 = w[0]
            # Find the (X) marker on the same y line, to the right of the ID.
            answer = None
            for m in words:
                if (
                    ANS_RE.fullmatch(m[4])
                    and abs(m[1] - y0) < 5
                    and m[0] > x0
                    and m[0] < x0 + 120
                ):
                    answer = ANS_RE.fullmatch(m[4]).group(1)
                    break
            anchors.append((qid, answer, x0, y0))

    # Split into columns and sort by y.
    left = sorted([a for a in anchors if a[2] < 200], key=lambda a: a[3])
    right = sorted([a for a in anchors if a[2] >= 200], key=lambda a: a[3])

    results: list[dict] = []
    # Column x_min is the column boundary; col_left_x is where labels sit.
    # Left column labels live at x ~24, IDs at x ~27.
    # Right column labels live at x ~258, IDs at x ~261.
    for col_anchors, x_min, x_max, col_left_x in [
        (left, LEFT_COL_X_MIN, LEFT_COL_X_MAX, 24.0),
        (right, RIGHT_COL_X_MIN, RIGHT_COL_X_MAX, 258.0),
    ]:
        for i, (qid, answer, _, y_top) in enumerate(col_anchors):
            y_bottom = col_anchors[i + 1][3] - 2 if i + 1 < len(col_anchors) else PAGE_BOTTOM_MARGIN
            cell_words = [
                w for w in words
                if x_min <= w[0] < x_max and y_top - 1 <= w[1] < y_bottom
            ]
            parsed = _parse_cell(cell_words, col_left_x)
            section = "-".join(qid.split("-")[:3])
            results.append({
                "id": qid,
                "section": section,
                "answer": answer,
                "page": page.number + 1,
                **parsed,
            })
    return results


def main() -> int:
    if not SRC.exists():
        print(f"ERROR: source PDF not found at {SRC}", file=sys.stderr)
        return 1

    doc = fitz.open(SRC)
    questions: list[dict] = []
    errors: list[dict] = []
    seen_ids: set[str] = set()

    for page in doc:
        # Skip pages 1-2 (cover + foreword)
        if page.number < 2:
            continue
        page_qs = parse_page(page)
        for q in page_qs:
            if "_error" in q:
                errors.append(q)
            else:
                if q["id"] in seen_ids:
                    errors.append({"id": q["id"], "_error": "duplicate ID", "page": q["page"]})
                else:
                    seen_ids.add(q["id"])
                    questions.append(q)

    # Sort by ID for stable JSON.
    questions.sort(key=lambda q: q["id"])

    OUT.write_text(json.dumps(questions, indent=2, ensure_ascii=False), encoding="utf-8")
    doc.close()

    print(f"Parsed:  {len(questions)} questions")
    print(f"Errors:  {len(errors)}")
    if errors:
        for e in errors[:20]:
            print(f"  - {e}")
    print(f"Output:  {OUT}")
    return 0 if not errors else 2


if __name__ == "__main__":
    sys.exit(main())
