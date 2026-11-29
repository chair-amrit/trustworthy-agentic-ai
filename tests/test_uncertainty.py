"""scripts/uncertainty.py with made-up scores.csv data (offline)."""
import csv

import pytest

from scripts import uncertainty as un


def _row(batch_id, task_id, final, score, batch="c|m|p|v1|minimal|1024"):
    return {"run_id": f"r-{batch_id}-{task_id}-{final}", "task_id": str(task_id),
            "final_answer": final, "score": score, "batch": batch, "batch_id": batch_id}


def _by_key(result):
    return {(r["batch_id"], r["task_id"]): r for r in result}


def test_uncertainty_basic_and_no_answer_is_its_own_value():
    rows = [_row("b1", 5, "NL", "1"), _row("b1", 5, "NL", "1"),
            _row("b1", 5, "BE", "0"), _row("b1", 5, "", "")]
    r = _by_key(un.compute(rows))[("b1", 5)]
    assert (r["n_runs"], r["n_distinct_answers"], r["modal_answer"], r["modal_count"]) == (4, 3, "NL", 2)
    assert r["no_answer_count"] == 1
    assert r["uncertainty"] == 0.5
    assert (r["n_correct"], r["share_correct"]) == (2, 0.5)


def test_all_same_answer_gives_zero_and_all_different_gives_max():
    rows = [_row("b1", 1, "X", "0")] * 3 + [_row("b1", 2, a, "0") for a in ("A", "B", "C")]
    res = _by_key(un.compute(rows))
    assert res[("b1", 1)]["uncertainty"] == 0.0
    assert res[("b1", 2)]["uncertainty"] == pytest.approx(2 / 3, abs=1e-6)


def test_all_no_answer_is_certain_no_answer():
    rows = [_row("b1", 7, "", "")] * 2
    r = _by_key(un.compute(rows))[("b1", 7)]
    assert r["modal_answer"] == un.NO_ANSWER and r["uncertainty"] == 0.0 and r["no_answer_count"] == 2


def test_answers_compared_as_trimmed_exact_strings():
    rows = [_row("b1", 3, " 0.5 ", "1"), _row("b1", 3, "0.5", "1"), _row("b1", 3, "0.50", "1")]
    r = _by_key(un.compute(rows))[("b1", 3)]
    assert (r["n_distinct_answers"], r["modal_answer"], r["uncertainty"]) == (2, "0.5", pytest.approx(1 / 3, abs=1e-6))


def test_groups_by_batch_id_and_task():
    rows = [_row("b1", 5, "NL", "1"), _row("b2", 5, "BE", "0"), _row("b1", 6, "Y", "0")]
    res = _by_key(un.compute(rows))
    assert set(res) == {("b1", 5), ("b2", 5), ("b1", 6)}
    assert all(r["n_runs"] == 1 and r["uncertainty"] == 0.0 for r in res.values())


def test_runs_without_batch_id_grouped_by_settings_key():
    rows = [_row("", 5, "NL", "1", batch="aaa|m|p|v0|n/a|n/a"),
            _row("", 5, "BE", "0", batch="aaa|m|p|v0|n/a|n/a"),
            _row("", 5, "NL", "1", batch="bbb|m|p|v1|low|4096")]
    res = _by_key(un.compute(rows))
    assert res[("settings:aaa|m|p|v0|n/a|n/a", 5)]["n_runs"] == 2
    assert res[("settings:bbb|m|p|v1|low|4096", 5)]["n_runs"] == 1


def test_tie_is_broken_deterministically():
    rows = [_row("b1", 9, "B", "0"), _row("b1", 9, "A", "0")]
    r = _by_key(un.compute(rows))[("b1", 9)]
    assert r["modal_answer"] == "A" and r["uncertainty"] == 0.5


def test_main_reads_scores_and_writes_csv(tmp_path):
    runs = tmp_path / "runs"
    runs.mkdir()
    rows = [_row("b1", 5, "NL", "1"), _row("b1", 5, "", "")]
    with (runs / "scores.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    un.main([], runs_dir=runs)
    with (runs / "uncertainty.csv").open(encoding="utf-8", newline="") as f:
        out = list(csv.DictReader(f))
    assert list(out[0]) == un.COLUMNS
    assert (out[0]["batch_id"], out[0]["uncertainty"], out[0]["no_answer_count"]) == ("b1", "0.5", "1")


def test_main_without_scores_csv_exits(tmp_path):
    with pytest.raises(SystemExit):
        un.main([], runs_dir=tmp_path)
