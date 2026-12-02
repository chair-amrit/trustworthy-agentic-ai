"""Uncertainty vs correctness for one repeated-run batch (Track A, step 8). EVALUATOR SIDE.

    python scripts/score_runs.py && python scripts/uncertainty.py && \
    python scripts/score_checkpoints.py      # inputs (offline)
    python scripts/analyze_rep5.py [--batch-id rep5-v1]

Joins, per task of the batch:
  - uncertainty, distinct answers      from runs/uncertainty.csv
  - final-answer share correct, runs   from runs/scores.csv (no answer counts as not correct)
  - main checkpoint hit rate           from runs/checkpoints.csv (non-weak checkpoints,
                                       mean over runs; only the 6 checkpoint tasks)
Prints the table, Spearman rank correlations (DESCRIPTIVE ONLY: no inference at n=10 / n=6)
and the count of "consistently wrong" tasks (uncertainty 0 and never correct), and saves two
scatter plots to docs/results/figures/. No answer values are read or printed.
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.score_checkpoints import summarise as summarise_checkpoints  # noqa: E402

RUNS_DIR = ROOT / "runs"
FIG_DIR = ROOT / "docs" / "results" / "figures"
DEFAULT_BATCH = "rep5-v1"


def _read(path: Path) -> list[dict]:
    with Path(path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def join(unc_rows: list[dict], score_rows: list[dict], cp_rows: list[dict],
         batch_id: str) -> list[dict]:
    """One row per task of the batch, sorted by task id. checkpoint_hit_rate is None for
    tasks without checkpoints."""
    unc = {int(r["task_id"]): r for r in unc_rows if r["batch_id"] == batch_id}
    runs, correct = defaultdict(int), defaultdict(int)
    for r in score_rows:
        if r.get("batch_id") == batch_id:
            t = int(r["task_id"])
            runs[t] += 1
            correct[t] += str(r["score"]) == "1"
    cp = summarise_checkpoints([r for r in cp_rows if r["batch_id"] == batch_id]).get(batch_id, {})
    missing = sorted(set(unc) ^ set(runs))
    if missing:
        raise ValueError(f"tasks present in only one of uncertainty/scores: {missing}")
    out = []
    for t in sorted(unc):
        u = unc[t]
        if int(u["n_runs"]) != runs[t]:
            raise ValueError(f"task {t}: {u['n_runs']} runs in uncertainty.csv, {runs[t]} in scores.csv")
        c = cp.get(t) or cp.get(str(t))
        out.append({
            "task_id": t,
            "n_runs": runs[t],
            "uncertainty": float(u["uncertainty"]),
            "n_distinct_answers": int(u["n_distinct_answers"]),
            "share_correct": correct[t] / runs[t],
            "checkpoint_hit_rate": None if c is None else c["mean_hit_rate"],
            "n_main_checkpoints": None if c is None else c["n_main"],
        })
    return out


def _ranks(values: list[float]) -> list[float]:
    """Average ranks (ties share the mean of their positions), 1-based."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    ranks = [0.0] * len(values)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and values[order[j + 1]] == values[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return ranks


def spearman(x: list[float], y: list[float]) -> float | None:
    """Spearman rank correlation (Pearson on average ranks). None if n < 3 or a variable
    is constant. Descriptive only."""
    if len(x) != len(y) or len(x) < 3:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    if sxx == 0 or syy == 0:
        return None
    return sxy / (sxx * syy) ** 0.5


def consistently_wrong(rows: list[dict]) -> list[int]:
    """Tasks where all runs agree (uncertainty 0) and none is correct."""
    return [r["task_id"] for r in rows if r["uncertainty"] == 0 and r["share_correct"] == 0]


def point_labels(points: list[tuple[float, float, int]]) -> dict[tuple[float, float], str]:
    """Group task ids that share the same (x, y) so overlapping labels stay readable."""
    groups: dict[tuple[float, float], list[int]] = defaultdict(list)
    for x, y, t in points:
        groups[(round(x, 9), round(y, 9))].append(t)
    return {xy: ", ".join(str(t) for t in sorted(ts)) for xy, ts in groups.items()}


def label_offsets(labels: dict[tuple[float, float], str], close: float = 0.06
                  ) -> dict[tuple[float, float], tuple[int, int]]:
    """Offset (points) for each label: above-right, or below-right when another label sits
    at the same x just above it (so near-identical points don't overlap)."""
    offsets = {}
    keys = sorted(labels, key=lambda xy: (xy[0], -xy[1]))
    for i, (x, y) in enumerate(keys):
        above = keys[i - 1] if i else None
        crowded = (above is not None and above[0] == x and above[1] - y < close
                   and offsets.get(above) == (6, 5))
        offsets[(x, y)] = (6, -12) if crowded else (6, 5)
    return offsets


def scatter(points: list[tuple[float, float, int]], xlabel: str, ylabel: str, title: str,
            path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(6, 4.5), dpi=150)
    ax.scatter([p[0] for p in points], [p[1] for p in points], s=40, color="#333333", zorder=3)
    labels = point_labels(points)
    offsets = label_offsets(labels)
    for (x, y), label in labels.items():
        ax.annotate(label, (x, y), textcoords="offset points", xytext=offsets[(x, y)], fontsize=9)
    ax.set_xlim(-0.05, 1.0)
    ax.set_ylim(-0.05, 1.05)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontsize=10)
    ax.grid(True, color="#dddddd", linewidth=0.6, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path)
    plt.close(fig)


def _fmt(v, digits=3):
    return "n/a" if v is None else f"{v:.{digits}f}"


def main(argv=None, runs_dir: Path = RUNS_DIR, fig_dir: Path = FIG_DIR) -> dict:
    p = argparse.ArgumentParser()
    p.add_argument("--batch-id", default=DEFAULT_BATCH)
    args = p.parse_args(argv)
    bid = args.batch_id

    rows = join(_read(runs_dir / "uncertainty.csv"), _read(runs_dir / "scores.csv"),
                _read(runs_dir / "checkpoints.csv"), bid)
    if not rows:
        sys.exit(f"no rows for batch {bid!r}")

    print(f"Batch {bid}: per task (no answer values)")
    print("task | runs | uncertainty | distinct | share correct | main checkpoint hit rate")
    for r in rows:
        print(f"{r['task_id']:>4} | {r['n_runs']:>4} | {r['uncertainty']:>11.3f} | "
              f"{r['n_distinct_answers']:>8} | {r['share_correct']:>13.3f} | "
              f"{_fmt(r['checkpoint_hit_rate'])}")

    cp_rows = [r for r in rows if r["checkpoint_hit_rate"] is not None]
    rho_final = spearman([r["uncertainty"] for r in rows], [r["share_correct"] for r in rows])
    rho_cp = spearman([r["uncertainty"] for r in cp_rows], [r["checkpoint_hit_rate"] for r in cp_rows])
    wrong = consistently_wrong(rows)
    print(f"\nSpearman rho, uncertainty vs final share correct: {_fmt(rho_final)} "
          f"(descriptive only: n={len(rows)}, no inference)")
    print(f"Spearman rho, uncertainty vs main checkpoint hit rate: {_fmt(rho_cp)} "
          f"(descriptive only: n={len(cp_rows)}, no inference)")
    print(f"Consistently wrong (uncertainty 0, never correct): {len(wrong)} task(s): {wrong}")

    f1 = fig_dir / f"{bid}_uncertainty_vs_final.png"
    f2 = fig_dir / f"{bid}_uncertainty_vs_checkpoints.png"
    scatter([(r["uncertainty"], r["share_correct"], r["task_id"]) for r in rows],
            "Uncertainty (1 - share of most common answer)", "Final answer: share correct",
            f"{bid}: uncertainty vs final-answer correctness ({len(rows)} tasks, 5 runs each)", f1)
    scatter([(r["uncertainty"], r["checkpoint_hit_rate"], r["task_id"]) for r in cp_rows],
            "Uncertainty (1 - share of most common answer)", "Main checkpoint hit rate",
            f"{bid}: uncertainty vs checkpoint hit rate ({len(cp_rows)} tasks, 5 runs each)", f2)
    print(f"\nSaved {f1}\nSaved {f2}")
    return {"rows": rows, "rho_final": rho_final, "rho_checkpoints": rho_cp,
            "consistently_wrong": wrong, "figures": [f1, f2]}


if __name__ == "__main__":
    main()
