"""Per-task uncertainty from repeated runs (Track A). EVALUATOR SIDE, offline.

    python scripts/score_runs.py      # first: writes runs/scores.csv
    python scripts/uncertainty.py     # then: writes runs/uncertainty.csv

Groups rows of runs/scores.csv by (batch_id, task_id) and computes

    uncertainty = 1 - (count of the most common final answer) / (number of runs)

A run with no final answer (max_steps, api_failed, ...) counts as its own value,
"<no answer>". Example: answers NL, NL, BE, <no answer> -> 1 - 2/4 = 0.5.

Answers are grouped with the official equivalence, agent.answers.answers_match
(so "0.5" and "0.50", or "1, 2" and "2, 1", are one answer). Each answer joins the
first existing group whose representative (the group's first answer, in run order)
it matches, else starts a new group; answers_match is applied pairwise, so this
greedy grouping is deterministic but, for numbers within the 1e-9 tolerance chain,
not guaranteed transitive. Runs without a batch_id (made before batch ids
existed) are grouped by their settings key instead, labelled "settings:<key>".
A group with a single run always has uncertainty 0; n_runs is reported so such
groups can be excluded. Reference answers are not read; correctness comes from
the score column already in scores.csv.
"""
from __future__ import annotations

import csv
import sys
from collections import Counter, OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from agent.answers import answers_match  # noqa: E402

RUNS_DIR = ROOT / "runs"
NO_ANSWER = "<no answer>"
COLUMNS = ["batch_id", "task_id", "n_runs", "n_distinct_answers", "modal_answer",
           "modal_count", "no_answer_count", "uncertainty", "n_correct", "share_correct"]


def answer_value(row: dict) -> str:
    final = (row.get("final_answer") or "").strip()
    return final if final else NO_ANSWER


def group_id(row: dict) -> str:
    bid = (row.get("batch_id") or "").strip()
    return bid if bid else f"settings:{row.get('batch', '?')}"


def equivalence_counts(answers: list[str]) -> Counter:
    """Count answers per equivalence group (answers_match); key = group representative.
    NO_ANSWER is never merged with a real answer."""
    reps: list[str] = []
    counts: Counter = Counter()
    for a in answers:
        for rep in reps:
            same = (a == rep) if NO_ANSWER in (a, rep) else answers_match(a, rep)
            if same:
                counts[rep] += 1
                break
        else:
            reps.append(a)
            counts[a] += 1
    return counts


def compute(rows: list[dict]) -> list[dict]:
    groups: "OrderedDict[tuple[str, int], list[dict]]" = OrderedDict()
    for r in rows:
        groups.setdefault((group_id(r), int(r["task_id"])), []).append(r)
    out = []
    for (gid, task_id), rs in groups.items():
        counts = equivalence_counts([answer_value(r) for r in rs])
        # most common; ties broken by the answer text so the output is deterministic
        modal, modal_count = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0]
        n = len(rs)
        n_correct = sum(1 for r in rs if str(r.get("score")) == "1")
        out.append({
            "batch_id": gid,
            "task_id": task_id,
            "n_runs": n,
            "n_distinct_answers": len(counts),
            "modal_answer": modal,
            "modal_count": modal_count,
            "no_answer_count": counts.get(NO_ANSWER, 0),
            "uncertainty": round(1 - modal_count / n, 6),
            "n_correct": n_correct,
            "share_correct": round(n_correct / n, 6),
        })
    return out


def main(argv: list[str] | None = None, runs_dir: Path = RUNS_DIR) -> list[dict]:
    src = Path(runs_dir) / "scores.csv"
    if not src.exists():
        sys.exit(f"{src} not found; run scripts/score_runs.py first")
    with src.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    result = compute(rows)
    dst = Path(runs_dir) / "uncertainty.csv"
    with dst.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(result)
    repeated = [r for r in result if r["n_runs"] > 1]
    print(f"Wrote {len(result)} (batch, task) groups to {dst}; "
          f"{len(repeated)} have more than one run.")
    return result


if __name__ == "__main__":
    main()
