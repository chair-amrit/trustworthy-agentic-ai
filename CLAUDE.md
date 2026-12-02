# Project: trustworthy-agentic-ai

Minor research project (ADBU, 5th semester). Working title: "Explainable Analysis of
Uncertainty–Correctness Relationships in Multi-Step Data-Analysis Agents" (provisional).
Broad question: which observable intermediate factors contribute to failures in multi-step
agents, and how do they relate to uncertainty and correctness during execution?

## How to work with the owner
- The owner is a student new to software tooling: explain technical terms plainly, with a small example.
- Ask before any design or research decision (protocol, metrics, models, state semantics).
  List options with trade-offs and wait.
- Work in small slices: state the change, list the files, implement only that slice, add tests,
  run tests, report exact results and limits.
- Do not commit or push unless asked. Work directly on main; do not create branches.
- Never invent citations or claim results that do not exist. Mark anything unverified.

## Research rules
- No gold trajectory. Correctness is judged by task contracts/oracles kept OUTSIDE the agent
  runtime. The agent must never see reference answers or contracts.
- Log only observable behaviour (code, tool calls, outputs, errors, confidence signals).
  Never ask for or log hidden chain-of-thought.
- A graph node, a model turn, a tool call and a research step are different things.
- A subprocess is not a secure sandbox; say so wherever relevant.
- The backend (API vs open-weight) is an experimental condition: record exact model ID,
  settings and capabilities.
- Keep exploratory pilot tasks separate from held-out confirmatory tasks.

## Repo map
- src/agent/: parser.py (protocols v0/v1), executor.py, answers.py, logger.py,
  llm.py (FakeLLM; GeminiLLM = real Gemini backend with retries, pacing, call log),
  envfile.py (reads MODEL_API_KEY from .env in the parent process only), loop.py
  (Track B replaces it with a LangGraph graph), config.py,
  prompts/ (system_v0.txt = baseline, system_v1.txt = lists all data/context files),
  workspace.py (per-run working folder, read-only inputs, checksums),
  tasks.py (agent-side loader, refuses tasks with "answer"),
  pathscan.py (ast path scan, run flags, review list)
- src/eval/ (EVALUATOR SIDE; src/agent must never import it, tests enforce this):
  checkpoints.py (30 checkpoint oracles from the feasibility study, true values computed from
  data/dabstep context files; matchers), fee_rules.py (fee-rule matching helpers)
- tests/ (pytest; tests/golden/fake_task_5.jsonl is the baseline fake-run log), scripts/
  (incl. make_agent_tasks.py: regenerates tasks/agent/ from tasks/dev_tasks.json;
  run_real.py: real Gemini runs, --prompt/--protocol/--thinking/--max-output-tokens/--batch-id;
  score_runs.py: official scores -> runs/scores.csv; uncertainty.py: per-task uncertainty
  from repeated runs -> runs/uncertainty.csv; score_checkpoints.py: checkpoint hits ->
  runs/checkpoints.csv; analyze_rep5.py: joins the three CSVs, Spearman (descriptive) and
  figures -> docs/results/figures/; run_fake.py; smoke_gemini.py),
  tasks/dev_tasks.json (10 DABStep dev tasks with public answers; evaluator side only),
  tasks/agent/dabstep_dev.json (same tasks without answers; the only file the agent side loads),
  research/, docs/ (build spec)
- data/ and runs/ are git-ignored. Never commit .env.
- Git tag baseline-v0 marks the working baseline harness. Never modify or delete it.

## Commands (Windows PowerShell, venv, Python 3.11.9)
- Activate: .\venv\Scripts\Activate.ps1
- Tests: python -m pytest -q
- Explain any new dependency before adding it; pin versions.

## Current state (keep updated)
- Two tracks:
  - Track A (December minor project): extend the baseline-v0 harness (D13, decided 23 Nov 2026).
  - Track B (after exams): full LangGraph rebuild, following docs/AGENT_SPEC_AND_BUILD_PLAN.md
    and docs/PHASE0_PLAN.md.
- Baseline harness (scripts/run_fake.py) runs a scripted fake model on DABStep task 5;
  the golden test uses it with prompt system_v0 and protocol v0. Replay not implemented.
- Real runs: scripts/run_real.py --task <id> [--runs n] [--prompt system_v0|system_v1]
  [--protocol v0|v1] [--thinking minimal|low] [--max-output-tokens N] [--batch-id ID]
  (defaults system_v1, v1, minimal, 1024 = D3), backend GeminiLLM (llm.py).
  Per run: runs/<run_id>.jsonl (steps), .calls.jsonl (API calls, linked by run_id+step),
  .manifest.json (settings incl. thinking_level/max_output_tokens, protocol, prompt version
  + SHA-256, git commit, flags, result, batch_id, repeat_index 1..n, finish_reasons).
  All runs of one invocation share one batch_id (default batch-<UTC time>).
- Scoring (evaluator side, offline):
  - scripts/score_runs.py: official score = answers.answers_match vs tasks/dev_tasks.json
    for every manifest -> runs/scores.csv; per-batch summary (batch key = commit, model,
    prompt, protocol, thinking, max_output_tokens). format_only_mismatch is a DIAGNOSTIC
    (option letter, F-prefix, spaces, order), not a score. Never prints reference answers.
  - scripts/uncertainty.py: from runs/scores.csv, per (batch_id, task_id):
    uncertainty = 1 - share of the most common final answer; no answer counts as its own
    value; answers grouped by answers_match equivalence -> runs/uncertainty.csv. Runs
    without batch_id are grouped by settings key. One run per group always gives 0.
  - scripts/score_checkpoints.py: for runs of tasks 5, 49, 1305, 1753, 1871, 2697, a
    checkpoint (src/eval/checkpoints.py) is hit if its true value appears in a code step's
    printed stdout -> runs/checkpoints.csv (run_id, batch_id, task_id, checkpoint_id, hit,
    first_step_hit, weak). Rules (2 Dec 2026, DECISION_RECORD §11): numbers at printed
    precision with a floor of min(3, true sig. digits); sets exact in one printed group;
    weak single-token checkpoints (5.3, 49.8, 2697.6) reported separately, not in the main
    rate. "Not hit" = wrong OR not reached/printed. Never prints true values.
  - scripts/analyze_rep5.py [--batch-id]: per task uncertainty, distinct answers, share
    correct, main checkpoint hit rate; Spearman rho labelled descriptive only (no inference);
    two scatter PNGs in docs/results/figures/ (matplotlib 3.11.2, added 2 Dec 2026).
  - Prompt system_v1 (src/agent/prompts/system_v1.txt): lists every file in data/context/
    and names manual.md and payments-readme.md as documentation; its task message drops
    v0's "data is available at data/context/payments.csv" sentence. system_v0 unchanged.
  - Protocol v1 (D1, Track A): a code block + FINAL ANSWER reply runs the code and discards
    the answer (logged final_answer_discarded); a FINAL ANSWER before any code has run
    without error is rejected as a format error. Protocol v0 unchanged.
  - Error output shown to the model has absolute paths scrubbed (executor.py).
  - API retries on 429/500/503/504, network errors and timeouts (waits 5/15/45/90 s),
    120 s request timeout, max 12 requests/min.
  - Exploratory pilot (kept, not confirmatory), all on the 10 exposed dev tasks, 1 run
    each, all 1/10 correct (only task 5): 26 Nov v0; 27 Nov system_v1; 28 Nov system_v1 +
    protocol v1; 28 Nov low thinking / 4096 tokens (5 max_steps, ~2x tokens).
    No wrong answer was a format-only mismatch.
  - Results: rep5-v1 (30 Nov 2026) summary in docs/results/rep5-v1_summary.md — 5/50
    correct, exploratory; with checkpoint hit rates and an uncertainty-vs-correctness section
    (rho -0.42, n=10; rho -0.79, n=6; descriptive only; 2 consistently wrong tasks).
- D5 decided 23 Nov 2026 (execution isolation): real runs happen on the Windows laptop.
  - The agent's working folder sits outside the repo.
  - Answer files are never inside the working folder.
  - Code the agent runs gets no API keys.
  - Every logged code block is scanned for paths outside the working folder. Flagged runs
    are listed in runs/review_list.jsonl for manual review; a run is excluded if review
    confirms an attempt to access a path outside the working folder. Excluded runs are kept
    and reported, never deleted.
  - This is not a sandbox. The subprocess can still reach anything the user account can.
- Track A step 1 (safety) built 24–26 Nov 2026:
  - Env allowlist: the child starts from an empty environment plus a fixed list
    (executor.py); started with -P -s (no imports from the working folder, no user site).
  - Per-run working folder D:\tagent_work\<run_id>\ (config.WORK_ROOT; workspace.py);
    an existing run_id or a folder inside the repo is refused; folders are kept after runs.
  - Inputs copied into it read-only, SHA-256 checksums before and after; a change flags the run.
  - Answer-free agent task file tasks/agent/dabstep_dev.json (scripts/make_agent_tasks.py;
    tasks.py refuses any task with "answer"). run_agent never reads answers; scripts fill
    matches_reference from tasks/dev_tasks.json after the run.
  - Path scan (pathscan.py, ast only): path_flags on every step, run-level flagged + reasons
    in runs/<run_id>.manifest.json, flagged lines appended to runs/review_list.jsonl.
  - DABStep folders in the Hugging Face cache deleted 26 Nov 2026.
  - Limits: not a sandbox; the scan catches paths written in the code (mentions), not what
    the code actually touched; tasks/dev_tasks.json (with answers) is still in the repo.
- D3 decided 24 Nov 2026 (Track A only): gemini-3.1-flash-lite, Gemini API free tier,
  google-genai==3.6.1; temperature 1.0, thinking_level "minimal", max_output_tokens 1024.
  28 Nov: after an exploratory low-thinking batch, repeated runs use minimal (D3 default).
  Track B's model is chosen after exams.
- D1 decided 27 Nov 2026 (Track A only): protocol v1, see docs/DECISION_RECORD.md §11.
  Track B's action protocol is still open.
- Still open (never decide silently): D2, D4, D6–D12, deferred to Track B
  (see docs/PHASE0_PLAN.md §6).
  Decisions log: docs/DECISION_RECORD.md §11.
- Only 10 DABStep dev tasks have public answers; more tasks need own validated
  specifications, generated task families, or another benchmark.