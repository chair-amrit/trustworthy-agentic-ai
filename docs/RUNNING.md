# Running a repeated-run batch (example: rep5-v1)

How to reproduce the procedure of batch `rep5-v1` (30 Nov 2026; results in
[results/rep5-v1_summary.md](results/rep5-v1_summary.md)). Windows PowerShell, from the repo root.

A rerun repeats the **procedure**, not the exact answers: the model runs at temperature 1.0 on
a hosted API, so answers vary between runs. That variation is what the uncertainty measure
uses.

## 1. Before you start

1. **The working tree must be clean**, so the commit hash in each manifest identifies the
   exact code that ran:

   ```powershell
   git status          # must say "nothing to commit, working tree clean"
   git rev-parse HEAD  # note this hash
   ```

   rep5-v1 ran at commit `bf55bc9`. For the exact same code, check that commit out first
   (`git checkout bf55bc9`, and `git checkout main` afterwards). Later commits only change
   the path scan's flagging (fewer false alarms), not how runs are made.

2. **API key:** `.env` in the repo root must contain `MODEL_API_KEY=<your Gemini key>`.
   It is read only by the parent process and is never passed to executed code or logged.
   Never commit `.env`.

3. **Environment:**

   ```powershell
   .\venv\Scripts\Activate.ps1
   python -m pytest -q   # all tests should pass
   ```

4. **Input data** must exist in `data/dabstep/data/context/` (7 files; git-ignored).

5. **Pick a new batch ID.** Don't reuse `rep5-v1`: `uncertainty.py` groups runs by batch ID,
   so new runs would be mixed into the old batch. Example: `rep5-v1-b`.

## 2. Run the batch

The 10 task IDs are in `tasks/agent/dabstep_dev.json`: 5, 49, 70, 1273, 1305, 1464, 1681,
1753, 1871, 2697. Run them one after another with the same batch ID (all flags written out;
the last two equal the D3 defaults):

```powershell
$batch = "rep5-v1-b"
foreach ($t in 5,49,70,1273,1305,1464,1681,1753,1871,2697) {
    python scripts/run_real.py --task $t --runs 5 --prompt system_v1 --protocol v1 `
        --thinking minimal --max-output-tokens 1024 --batch-id $batch
}
```

Model `gemini-3.1-flash-lite` and temperature 1.0 are fixed in `src/agent/config.py` (D3).

Expect roughly 1–1.5 hours for 50 runs (rep5-v1: 323 model calls, 71 retries, ~800k tokens).
The script retries HTTP 429/500/503/504, network errors and timeouts (waits 5/15/45/90 s);
a call that still fails ends that run as `api_failed`, and the batch continues.

## 3. Score and compute uncertainty (offline, no API calls)

```powershell
python scripts/score_runs.py     # official scores for ALL runs -> runs/scores.csv
python scripts/uncertainty.py    # per (batch_id, task) -> runs/uncertainty.csv
```

`score_runs.py` prints a per-batch summary with scores and counts only; it never prints
reference answers. Look for your batch ID in the `batch_id` column of both CSV files.

## 4. Where the outputs go

All outputs are git-ignored.

| What | Where |
|---|---|
| Step log (one line per agent step) | `runs/<run_id>.jsonl` |
| API call log (attempts, tokens, finish reason) | `runs/<run_id>.calls.jsonl` |
| Run manifest (settings, commit, batch_id, repeat_index, flags, result) | `runs/<run_id>.manifest.json` |
| Path-scan flags for manual review | `runs/review_list.jsonl` (only if something was flagged) |
| Scores of all runs | `runs/scores.csv` |
| Uncertainty per batch and task | `runs/uncertainty.csv` |
| Working folder of each run (executed code, read-only input copies) | `D:\tagent_work\<run_id>\` |

## 5. After the run

- If `runs/review_list.jsonl` has new entries, review each one and record the outcome in
  the Review log of `docs/DECISION_RECORD.md` §11 (D5: a run is excluded only if review
  confirms an attempt to access a path outside the working folder).
- Results on these 10 dev tasks are **exploratory**: their reference answers are public
  and were used during development.
- Executed model code runs in a local subprocess. This is not a sandbox.
