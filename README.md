# HAM Prep — ISED Basic Qualification practice quiz

CLI study tool built from the official Canadian *Basic Qualification Question
Bank for Amateur Radio Operator Certificate Examinations* (Innovation, Science
and Economic Development Canada, 26 August 2025 edition).

## Files

- `amateur_basic_questions_en.pdf` — the original question bank, untouched
- `amateur_basic_questions_en_NO_ANSWERS.pdf` — same PDF with the `(A)/(B)/(C)/(D)` answer letters redacted, for offline reading
- `parse_questions.py` — one-time parser, PDF → `questions.json` (run again if the source PDF is updated)
- `questions.json` — 984 parsed questions: id, section, stem, four options, correct answer
- `quiz.py` — the interactive quiz CLI
- `stats.json` — your running stats (created on first session)

## Quick start

```powershell
python quiz.py                  # all 984 questions, random order
python quiz.py --limit 20       # only 20 random questions this session
python quiz.py --section B-001  # only the "Regulations and Policies" chapter
python quiz.py --misses         # drill only questions you've gotten wrong more than right
python quiz.py --shuffle-opts   # also shuffle A/B/C/D ordering each prompt
python quiz.py --stats          # show lifetime stats
python quiz.py --reset          # wipe stats and start over
```

During a session: type `A`, `B`, `C`, or `D` to answer. Type `?` to reveal the
answer (marked wrong). Type `q` to stop early — your progress is saved.

## Section prefixes

Sections follow the ISED `B-NNN-NNN-NNN` convention. Top-level chapters:

- `B-001` — Regulations and Policies
- `B-002` — Operating and Procedures
- `B-003` — Station Assembly, Practice and Safety
- `B-004` — Circuit Components
- `B-005` — Basic Electronics and Theory
- `B-006` — Feedlines and Antenna Systems
- `B-007` — Radio Wave Propagation
- `B-008` — Interference and Suppression

You can pass any prefix length: `B-001`, `B-001-007`, etc.

## Re-running the parser

If ISED publishes a new question bank PDF, drop it in this folder as
`amateur_basic_questions_en.pdf` and run:

```powershell
python parse_questions.py
```

It will regenerate `questions.json`. Your `stats.json` is preserved.
