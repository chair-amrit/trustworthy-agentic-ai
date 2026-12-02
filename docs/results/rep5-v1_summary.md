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

## Checkpoints (intermediate-step correctness; exploratory)

Computed 2 Dec 2026 by `scripts/score_checkpoints.py` (evaluator side, offline) on the 6 tasks
of the feasibility study (5, 49, 1305, 1753, 1871, 2697). The 30 checkpoints are the objectively
checkable intermediate steps of `research/feasibility/reference_tasks.md`; each has an oracle in
`src/eval/checkpoints.py` that computes the true value from the context files (never from stored
answers). No true values are given here.

**How to read a hit.** A checkpoint is *hit* in a run if its true value appears in the printed
output of any code step, i.e. in what the model saw. **"Not hit" does not mean the step was
wrong:** the model may have computed it wrongly, or never reached or printed that step, or printed
it in a form the matcher does not recognise. A hit does not prove the model used the value.
Output beyond the 2,000-character observation limit was never seen by the model and is not matched.

### Hit rates, rep5-v1 (mean over 5 runs)

"Main" = non-weak checkpoints. Weak checkpoints are reported separately and are not in the main
rate.

| Task | Main checkpoints | Main hit rate | Weak checkpoint | Weak hit rate |
|---|---|---|---|---|
| 5 | 2 | 0.400 | 5.3 | 1.000 |
| 49 | 6 | 0.233 | 49.8 | 1.000 |
| 1305 | 4 | 0.250 | none | n/a |
| 1753 | 5 | 0.080 | none | n/a |
| 1871 | 6 | 0.067 | none | n/a |
| 2697 | 4 | 0.050 | 2697.6 | 0.400 |

Hits per checkpoint (of 5 runs): 5.1: 0, 5.2: 4 · 49.1: 0, 49.2: 2, 49.3: 5, 49.4: 0, 49.5: 0,
49.6: 0 · 1305.1: 5, 1305.2: 0, 1305.3: 0, 1305.4: 0 · 1753.1: 2, 1753.2–1753.5: 0 · 1871.1: 1,
1871.2–1871.4: 0, 1871.5: 1, 1871.6: 0 · 2697.1: 1, 2697.2–2697.4: 0.

### Matching rules (decided 2 Dec 2026)

- **Numbers** match at the precision printed: |printed − true| ≤ half a unit of the last printed
  digit. Integers (counts, IDs) must match exactly.
- **Precision floor:** a non-integer true value must be printed with a decimal point and at least
  min(3, significant digits of the true value, taken at 6 decimals) significant digits. A coarse
  rounding does not count: e.g. a 1-decimal rounding of a 6-decimal average is not a hit. (Before
  this rule, 5 of 5 runs "hit" the average-fee checkpoint of task 1305 through such a rounding;
  with it, 0 of 5.)
- **Lists / sets** need every item, exactly: one printed group (a bracket, brace or parenthesis
  group, or one line) must equal the true set. A superset or a list split over two groups does
  not count.
- **Per-key values** (e.g. a count per country) need every key with its value, as `key value`,
  `key: value` or a table row.
- **Weak checkpoints** (5.3, 49.8, 2697.6) are a single token (a country code or ACI letter),
  which can be printed for other reasons (e.g. any country table contains every code). They are
  kept in `runs/checkpoints.csv` with `weak = 1`, reported separately and excluded from the main
  hit rate.
- **Multi-part steps:**
  - 5.1 and 49.1: the number of rows only (not the column count).
  - 1753.1 and 1871.1: the merchant record (account type, capture delay, MCC, acquirer); 1871.1
    also the card scheme, rate and fixed amount of fee rule 384.
  - 1871.4: the January merchant/month rule set (it contains rule 384).
  - 1871.5 and 2697.4: both the transaction count and the volume.
  - 1871.6: the delta only (a closed-form computation never prints old and new totals).
  - Fraud level counts as a percentage or as a ratio.

### Limits

- One matcher decision can move a rate: for example the precision floor changed the main hit
  rate of task 1305 from 0.500 to 0.250. Results are exploratory (10 exposed dev tasks).
- Values printed in unusual formats (e.g. with a thousands separator, or a pandas table whose key
  column is not first) can be missed.
- Checkpoint 2697.6 uses the study's "mean" fee convention.

## Uncertainty vs correctness (exploratory, descriptive only)

Computed 2 Dec 2026 by `scripts/analyze_rep5.py` (evaluator side, offline), which joins
`runs/uncertainty.csv`, `runs/scores.csv` and `runs/checkpoints.csv` for batch `rep5-v1`.
Uncertainty and distinct answers as defined above; share correct = correct runs / 5 (no answer
counts as not correct); main checkpoint hit rate as in the Checkpoints section (6 tasks only).

| Task | Uncertainty | Distinct answers | Final share correct | Main checkpoint hit rate |
|---|---|---|---|---|
| 5 | 0.0 | 1 | 1.0 | 0.400 |
| 49 | 0.0 | 1 | 0.0 | 0.233 |
| 70 | 0.4 | 2 | 0.0 | n/a |
| 1273 | 0.2 | 2 | 0.0 | n/a |
| 1305 | 0.2 | 2 | 0.0 | 0.250 |
| 1464 | 0.0 | 1 | 0.0 | n/a |
| 1681 | 0.4 | 3 | 0.0 | n/a |
| 1753 | 0.8 | 5 | 0.0 | 0.080 |
| 1871 | 0.4 | 3 | 0.0 | 0.067 |
| 2697 | 0.8 | 5 | 0.0 | 0.050 |

**Spearman rank correlations — descriptive only, no inference** (no p-values; far too few tasks):

| Pair | ρ | n |
|---|---|---|
| Uncertainty vs final share correct | −0.42 | 10 |
| Uncertainty vs main checkpoint hit rate | −0.79 | 6 |

**Consistently wrong** (uncertainty 0, never correct): 2 tasks (49, 1464).

![Uncertainty vs final-answer share correct, 10 tasks](figures/rep5-v1_uncertainty_vs_final.png)

![Uncertainty vs main checkpoint hit rate, 6 tasks](figures/rep5-v1_uncertainty_vs_checkpoints.png)

**Observations** (associations in this batch only; no causal claims):

- Agreement across runs did not go together with correctness: uncertainty was 0 for the one task
  that was always correct (5) and for two tasks that were always wrong (49, 1464).
- Only one task was ever correct, so final share correct is 0 for 9 of 10 tasks; the negative
  ρ for final correctness mostly reflects where that single correct task sits, not a trend
  across tasks.
- Across the 6 checkpoint tasks, higher uncertainty went together with fewer checkpoint hits; the
  two tasks with the most varied answers (1753, 2697) had among the lowest hit rates. This may
  simply reflect task difficulty and rests on 6 tasks.
- All results are exploratory: 10 exposed dev tasks, 5 runs each, one model and one setting.

## Source files (git-ignored, on the laptop)

`runs/scores.csv`, `runs/uncertainty.csv`, `runs/checkpoints.csv` (rows with
`batch_id = rep5-v1`), and per run
`runs/<run_id>.manifest.json`, `.jsonl` (steps) and `.calls.jsonl` (API calls).
