# Lessons Learned — `docs/lessons-learned/`

This directory contains the **retrospective writeup** of the
Woosh Open Chassis project — every problem encountered during the
4-month development cycle, the root cause analysis, the fix, and
the validation. Organized by phase.

## Files

| File | Format | Purpose |
|---|---|---|
| `lessons_learned.docx` | Microsoft Word | Print / share with stakeholders |
| `lessons_learned.md`   | Markdown     | Read on GitHub |
| `README.md` (this file) | Markdown     | Directory index |

## What's in it

Each problem is documented in 5 dimensions:

1. **症状 (Symptom)** — what was observed
2. **根因 (Root cause)** — why it happened
3. **解决方案 (Solution)** — what was done
4. **验证 (Validation)** — how we know it worked
5. **教训 (Lesson learned)** — what to remember for next time

The 20 problems are grouped into 7 phases:

| Phase | Problems |
|---|---|
| Mapping & localization (V0.1 / V0.2) | 2 |
| Shadow navigation (V0.3) | 3 |
| Safety bridge (V0.4) | 4 |
| Closed-loop navigation (P1 / P2) | 2 |
| SBUS remote + external interference | 1 |
| Repo cleanup + GitHub push | 4 |
| Documentation + resume polish | 4 |

Plus 4 overarching lessons and a final summary table.

## Sanitization note

This document is **sanitized** — every OEM-proprietary identifier
has been replaced with `[OEM …]` / `[INTERNAL_IP]` / `[REDACTED]`
placeholders. The unsanitized original is in the private companion
repository under
`docs/lessons_learned_original/lessons_learned.docx`.