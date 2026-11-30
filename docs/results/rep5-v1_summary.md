# Batch rep5-v1: repeated runs (exploratory)

**Status: EXPLORATORY.** All 10 tasks are DABStep dev tasks whose reference answers are
public and were used during development (exposed). These results are not confirmatory and
must not be reported as a held-out evaluation.

No final answers and no reference answers appear in this file.

## Settings

| Setting | Value |
|---|---|
| Batch ID | `rep5-v1` |
| Date | 30 Nov 2026 |
| Git commit | `bf55bc9` (clean tree for all 50 runs) |
| Model | `gemini-3.1-flash-lite` (Gemini API free tier, google-genai 3.6.1) |
| Temperature | 1.0 |
| Thinking level | minimal (D3 default) |
| Max output tokens | 1024 |
| Prompt | `system_v1` |
| Action protocol | v1 (D1, Track A) |
| Step limit | 10 |
| Runs | 10 tasks × 5 runs = 50 |

## Measures

- **Score** (official): `src/agent/answers.py` `answers_match` against the public reference
  answer, computed after each run by `scripts/score_runs.py`. 1 = correct, 0 = wrong,
  – = no final answer (`max_steps` or `api_failed`).
- **Distinct answers**: number of different final answers across the 5 runs, where answers
  that `answers_match` treats as equal count as one, and "no answer" counts as its own value.
- **Uncertainty** (`scripts/uncertainty.py`): 1 − (count of the most common answer) / 5.
  0.0 = all 5 runs agree; 0.8 = all 5 differ.
- **Share correct**: correct runs / 5.

## Per-task results

| Task | Scores (run 1→5) | Distinct answers | Uncertainty | Share correct | max_steps | api_failed |
|---|---|---|---|---|---|---|
| 5 | 1 1 1 1 1 | 1 | 0.0 | 1.0 | 0 | 0 |
| 49 | 0 0 0 0 0 | 1 | 0.0 | 0.0 | 0 | 0 |
| 70 | 0 0 0 0 0 | 2 | 0.4 | 0.0 | 0 | 0 |
| 1273 | 0 0 0 0 0 | 2 | 0.2 | 0.0 | 0 | 0 |
| 1305 | 0 0 0 0 0 | 2 | 0.2 | 0.0 | 0 | 0 |
| 1464 | 0 0 0 0 0 | 1 | 0.0 | 0.0 | 0 | 0 |
| 1681 | – – 0 0 – | 3 (incl. no answer) | 0.4 | 0.0 | 3 | 0 |
| 1753 | 0 0 0 0 0 | 5 | 0.8 | 0.0 | 0 | 0 |
| 1871 | 0 0 0 – 0 | 3 (incl. no answer) | 0.4 | 0.0 | 0 | 1 |
| 2697 | – 0 0 0 0 | 5 (incl. no answer) | 0.8 | 0.0 | 1 | 0 |

## Totals

| | |
|---|---|
| Correct | 5 / 50 (10%); all from task 5 |
| Wrong | 40 (none is a format-only mismatch per the diagnostic in `score_runs.py`) |
| No answer | 5 (4 `max_steps`, 1 `api_failed`) |
| Model calls | 323 |
| Attempts | 394 (71 retries: 63 × HTTP 503, 5 × HTTP 504, 2 network errors, 2 timeouts) |
| Tokens | 797,813 |
| Path-scan flags | 1 run (task 1273, run 2); reviewed, not excluded (see DECISION_RECORD §11, Review log) |
| Input changes | none |

The one `api_failed` run (task 1871, run 4) failed at step 4 after 5 attempts
(four HTTP 503 and one 120 s read timeout, with waits of 5, 15, 45 and 90 s).

## Observations (exploratory, not claims)

- Low uncertainty did not imply correctness: tasks 49 and 1464 gave the same wrong answer
  in all 5 runs (uncertainty 0.0), like the correct task 5.
- The highest uncertainty (0.8) occurred only on tasks that were wrong in every run
  (1753, 2697).
- Only one task is ever correct, so this batch has almost no variation in correctness to
  relate uncertainty to. It cannot support conclusions about the uncertainty–correctness
  relationship.

## Source files (git-ignored, on the laptop)

`runs/scores.csv`, `runs/uncertainty.csv` (rows with `batch_id = rep5-v1`), and per run
`runs/<run_id>.manifest.json`, `.jsonl` (steps) and `.calls.jsonl` (API calls).
