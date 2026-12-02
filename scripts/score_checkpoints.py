"""Score intermediate checkpoints of all runs (Track A, step 6). EVALUATOR SIDE ONLY.

    python scripts/score_checkpoints.py

For every runs/*.manifest.json of the 6 feasibility tasks (5, 49, 1305, 1753, 1871,
2697), each of the task's checkpoints (src/eval/checkpoints.py) is "hit" if its true
value appears in the printed output (logged stdout, i.e. what the model saw) of any
code step; first_step_hit is the first such step. True values are computed from
the context files and are NEVER printed.

Writes runs/checkpoints.csv (run_id, batch_id, task_id, checkpoint_id, hit,
first_step_hit, weak) and prints, per batch and task, the mean hit rate across
runs (mean over runs of: hits / checkpoints of that task).

Weak checkpoints (a single token such as a country code or ACI letter, which can
be printed for other reasons) are marked weak=1, EXCLUDED from the main hit rate
and reported separately ("weak"). Runs without a batch_id (made before batch ids
existed) are grouped by their settings key. "Not hit" means the value did not
appear in printed output: the step may have been wrong or never reached.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from eval.checkpoints import CHECKPOINTS, TASK_IDS, first_hit_step, true_specs  # noqa: E402
from scripts.score_runs import thinking_settings  # noqa: E402

RUNS_DIR = ROOT / "runs"
COLUMNS = ["run_id", "batch_id", "task_id", "checkpoint_id", "hit", "first_step_hit", "weak"]


def _batch_label(m: dict) -> str:
    if m.get("batch_id"):
        return m["batch_id"]
    commit = (m.get("git_commit") or "")[:7] or "no-commit"
    thinking, max_out = thinking_settings(m)
    return (f"settings:{commit}|{m.get('model', '?')}|{m.get('prompt_version') or 'system_v0'}"
            f"|{m.get('protocol') or 'v0'}|{thinking}|{max_out}")


def score_runs(runs_dir: Path, specs: dict[str, dict]) -> list[dict]:
    rows = []
    for path in sorted(Path(runs_dir).glob("*.manifest.json")):
        m = json.loads(path.read_text(encoding="utf-8"))
        task_id = int(m["task_id"])
        if task_id not in TASK_IDS:
            continue
        log = Path(runs_dir) / f"{m['run_id']}.jsonl"
        steps = ([json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l]
                 if log.exists() else [])
        for cp in (c for c in CHECKPOINTS if c.task_id == task_id):
            first = first_hit_step(specs[cp.id], steps)
            rows.append({"run_id": m["run_id"], "batch_id": _batch_label(m), "task_id": task_id,
                         "checkpoint_id": cp.id, "hit": int(first is not None),
                         "first_step_hit": "" if first is None else first,
                         "weak": int(cp.weak)})
    return rows


def summarise(rows: list[dict]) -> "OrderedDict[str, OrderedDict[int, dict]]":
    """Per batch and task: mean over runs of the run's hit rate, for the MAIN checkpoints
    (weak=0) and, separately, for the WEAK ones (None if the task has none)."""
    per_run: "OrderedDict[tuple, dict[str, list[int]]]" = OrderedDict()
    for r in rows:
        kind = "weak" if int(r["weak"]) else "main"
        per_run.setdefault((r["batch_id"], r["task_id"], r["run_id"]),
                           {"main": [], "weak": []})[kind].append(int(r["hit"]))
    out: "OrderedDict[str, OrderedDict[int, dict]]" = OrderedDict()
    for (batch, task, _), hits in per_run.items():
        t = out.setdefault(batch, OrderedDict()).setdefault(
            task, {"runs": 0, "main_sum": 0.0, "weak_sum": 0.0,
                   "n_main": len(hits["main"]), "n_weak": len(hits["weak"])})
        t["runs"] += 1
        t["main_sum"] += sum(hits["main"]) / len(hits["main"]) if hits["main"] else 0.0
        t["weak_sum"] += sum(hits["weak"]) / len(hits["weak"]) if hits["weak"] else 0.0
    for batch in out.values():
        for t in batch.values():
            t["mean_hit_rate"] = t["main_sum"] / t["runs"]
            t["mean_weak_hit_rate"] = t["weak_sum"] / t["runs"] if t["n_weak"] else None
    return out


def main(argv=None, runs_dir: Path = RUNS_DIR, specs: dict | None = None) -> list[dict]:
    specs = specs if specs is not None else true_specs()
    rows = score_runs(runs_dir, specs)
    dst = Path(runs_dir) / "checkpoints.csv"
    with dst.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print("Mean checkpoint hit rate per batch and task (hit rates only; no true values).")
    print("main = non-weak checkpoints; weak (single-token) checkpoints are reported separately.")
    for batch, tasks in summarise(rows).items():
        print(f"- {batch}")
        for task, t in sorted(tasks.items()):
            weak = ("" if t["mean_weak_hit_rate"] is None
                    else f" | weak {t['mean_weak_hit_rate']:.3f} ({t['n_weak']} cp)")
            print(f"    task {task:>4}: main {t['mean_hit_rate']:.3f} "
                  f"({t['runs']} run(s), {t['n_main']} cp){weak}")
    print(f"Wrote {len(rows)} rows to {dst}")
    return rows


if __name__ == "__main__":
    main()
