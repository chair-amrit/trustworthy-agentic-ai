"""Step 8: join logic and descriptive statistics of scripts/analyze_rep5.py (made-up data)."""
import csv

import pytest

from scripts import analyze_rep5 as an


def _unc(task, unc, distinct, n=5, bid="b1"):
    return {"batch_id": bid, "task_id": str(task), "uncertainty": str(unc),
            "n_distinct_answers": str(distinct), "n_runs": str(n)}


def _scores(task, scores, bid="b1"):
    return [{"batch_id": bid, "task_id": str(task), "score": s, "run_id": f"{bid}-{task}-{i}"}
            for i, s in enumerate(scores)]


def _cps(task, run_hits, bid="b1", weak_hits=None):
    rows = []
    for i, hits in enumerate(run_hits):
        for j, h in enumerate(hits):
            rows.append({"batch_id": bid, "task_id": str(task), "run_id": f"{bid}-{task}-{i}",
                         "checkpoint_id": f"{task}.{j}", "hit": str(h), "weak": "0"})
        if weak_hits is not None:
            rows.append({"batch_id": bid, "task_id": str(task), "run_id": f"{bid}-{task}-{i}",
                         "checkpoint_id": f"{task}.w", "hit": str(weak_hits[i]), "weak": "1"})
    return rows


def test_join_basic():
    unc = [_unc(5, 0.0, 1), _unc(70, 0.4, 2), _unc(5, 0.8, 5, bid="other")]
    scores = _scores(5, ["1"] * 5) + _scores(70, ["0", "0", "", "0", "0"]) + _scores(5, ["0"] * 5, "other")
    cps = _cps(5, [[1, 0]] * 5, weak_hits=[1] * 5)                      # task 70: no checkpoints
    rows = an.join(unc, scores, cps, "b1")
    assert [r["task_id"] for r in rows] == [5, 70]
    r5, r70 = rows
    assert (r5["uncertainty"], r5["n_distinct_answers"], r5["share_correct"]) == (0.0, 1, 1.0)
    assert r5["checkpoint_hit_rate"] == 0.5 and r5["n_main_checkpoints"] == 2   # weak excluded
    assert r70["share_correct"] == 0.0                                          # no answer = not correct
    assert r70["checkpoint_hit_rate"] is None and r70["n_main_checkpoints"] is None


def test_join_checkpoint_rate_is_mean_over_runs():
    rows = an.join([_unc(1, 0.2, 2, n=2)], _scores(1, ["0", "0"]),
                   _cps(1, [[1, 1, 1, 1], [0, 0, 0, 0]]), "b1")
    assert rows[0]["checkpoint_hit_rate"] == 0.5


def test_join_rejects_mismatched_inputs():
    with pytest.raises(ValueError, match="only one of"):
        an.join([_unc(1, 0, 1)], _scores(2, ["1"] * 5), [], "b1")
    with pytest.raises(ValueError, match="runs in uncertainty"):
        an.join([_unc(1, 0, 1, n=5)], _scores(1, ["1"] * 4), [], "b1")


def test_spearman():
    assert an.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert an.spearman([1, 2, 3, 4], [40, 30, 20, 10]) == pytest.approx(-1.0)
    assert an.spearman([1, 2, 3], [5, 5, 5]) is None          # constant variable
    assert an.spearman([1, 2], [1, 2]) is None                # too few points
    # ties get average ranks: x ranks [1.5, 1.5, 3], y ranks [1, 2, 3]
    assert an.spearman([0, 0, 1], [1, 2, 3]) == pytest.approx(0.8660254, abs=1e-6)


def test_ranks_with_ties():
    assert an._ranks([0.0, 0.4, 0.0, 0.8]) == [1.5, 3.0, 1.5, 4.0]


def test_consistently_wrong():
    rows = [{"task_id": 5, "uncertainty": 0.0, "share_correct": 1.0},
            {"task_id": 49, "uncertainty": 0.0, "share_correct": 0.0},
            {"task_id": 70, "uncertainty": 0.4, "share_correct": 0.0}]
    assert an.consistently_wrong(rows) == [49]


def test_point_labels_group_overlapping_points():
    labels = an.point_labels([(0.0, 0.0, 49), (0.0, 0.0, 1464), (0.4, 0.0, 70)])
    assert labels == {(0.0, 0.0): "49, 1464", (0.4, 0.0): "70"}


def test_label_offsets_move_crowded_label_below():
    labels = {(0.8, 0.08): "1753", (0.8, 0.05): "2697", (0.0, 0.4): "5", (0.0, 0.233): "49"}
    off = an.label_offsets(labels)
    assert off[(0.8, 0.08)] == (6, 5) and off[(0.8, 0.05)] == (6, -12)   # too close: below
    assert off[(0.0, 0.4)] == (6, 5) and off[(0.0, 0.233)] == (6, 5)     # far apart: both above


def test_main_writes_figures_and_prints_no_answers(tmp_path, capsys):
    runs = tmp_path / "runs"
    runs.mkdir()

    def write(name, rows):
        with (runs / name).open("w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    write("uncertainty.csv", [_unc(5, 0.0, 1), _unc(49, 0.0, 1), _unc(70, 0.4, 2)])
    write("scores.csv", [dict(r, final_answer="SECRET_ANSWER") for r in
                         _scores(5, ["1"] * 5) + _scores(49, ["0"] * 5) + _scores(70, ["0"] * 5)])
    write("checkpoints.csv", _cps(5, [[1, 1]] * 5) + _cps(49, [[1, 0]] * 5))
    res = an.main(["--batch-id", "b1"], runs_dir=runs, fig_dir=tmp_path / "fig")
    assert res["consistently_wrong"] == [49]
    assert all(p.exists() and p.stat().st_size > 1000 for p in res["figures"])
    out = capsys.readouterr().out
    assert "descriptive only: n=3, no inference" in out
    assert "descriptive only: n=2, no inference" in out
    assert "SECRET_ANSWER" not in out
