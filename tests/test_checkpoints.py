"""Step 6: checkpoint matchers and scorer with made-up outputs (no API, no real values)."""
import ast
import csv
import json
import subprocess
import sys
from pathlib import Path

import pytest

from eval.checkpoints import (
    CHECKPOINTS, PERCENT_OR_RATIO, all_of, first_hit_step, idset, kv, match,
    num, number_matches, pairs, token,
)

ROOT = Path(__file__).resolve().parents[1]


# --- numbers and rounding ----------------------------------------------------

@pytest.mark.parametrize("tok,true,ok", [
    ("1201", 1201, True),
    ("1201.0", 1201, True),
    ("1200", 1201, False),            # integers exactly
    ("0.123217", 0.1232174, True),
    ("0.1232", 0.123217, True),       # rounded at printed precision
    ("0.123", 0.123217, True),        # exactly 3 significant digits: enough
    ("0.12", 0.123217, False),        # 2 significant digits: too coarse (needs 3)
    ("0.13", 0.123217, False),
    ("10.25", 10.2488, True),
    ("10.2", 10.2488, True),          # 3 significant digits
    ("10.0", 10.2488, False),         # 3 digits but 10.0 is not within half a unit
    ("10", 10.2488, False),           # a whole number never matches a non-integer
    ("10.3", 10.2488, False),
    ("0.5", 0.5000004, True),         # true value has only 1 significant digit (at 6 decimals)
    ("0.50", 0.5000004, True),
    ("0.6", 0.5000004, False),
    ("-0.948103", -0.94810300000017, True),
    ("0.948103", -0.948103, False),   # sign matters
    ("1.23217e-01", 0.123217, True),
    ("0.15000000000000002", 0.15, True),
])
def test_number_matches(tok, true, ok):
    assert number_matches(tok, true) is ok


def test_num_spec_finds_value_among_text_and_ignores_identifiers():
    spec = num(1277)
    assert match(spec, "March transactions: 1277\n")
    assert not match(spec, "id_1277 x1277y 12770")
    assert match(num(116436.32), "volume = 116436.32 EUR")
    assert match(num(116436.32), "volume 1.1643632e+05")


def test_percent_or_ratio_scale():
    spec = num(10.2488, PERCENT_OR_RATIO)
    assert match(spec, "fraud level: 10.25 %")
    assert match(spec, "fraud ratio: 0.102488")
    assert match(spec, "fraud ratio: 0.102")           # 3 significant digits at the ratio scale
    assert not match(spec, "fraud ratio: 0.2")
    assert not match(spec, "fraud ratio: 0.10")        # only 2 significant digits


def test_coarse_average_does_not_count():
    # the rep5-v1 case: a 1-decimal rounding of a 6-decimal average is not a hit
    assert not match(num(0.123217), "average fee: 0.1")
    assert not match(num(0.123217), "average fee: 0.12")
    assert match(num(0.123217), "average fee: 0.123")


def test_significant_digit_counting():
    from eval.checkpoints import _sig_digits, _true_sig_digits
    assert [_sig_digits(t) for t in ("0.123", "0.0123", "10.2", "10.0", "0.50", "1300", "-0.5",
                                     "1.23e-01")] == [3, 3, 3, 3, 2, 2, 1, 3]
    assert [_true_sig_digits(v) for v in (0.5, 0.123217, 10.2488, 0.05, 116436.32, -0.948103,
                                          0.5000004)] == [1, 6, 6, 1, 8, 6, 1]


# --- lists / sets ------------------------------------------------------------

def test_set_needs_all_items_in_one_group():
    spec = idset([3, 1, 2])
    assert match(spec, "ids = [1, 2, 3]")
    assert match(spec, "{3, 2, 1}")
    assert match(spec, "Index([1, 2, 3], dtype='int64')")
    assert match(spec, "[1 2\n 3]")                        # numpy array wrapped over lines
    assert not match(spec, "ids = [1, 2]")                 # missing an item
    assert not match(spec, "ids = [1, 2, 3, 4]")           # superset is not the set
    assert not match(spec, "[1, 2]\n[3]")                  # split over two groups


def test_set_ignores_decimal_values_in_dicts():
    assert match(idset([5, 38]), "{5: 0.199, 38: 0.139}")


# --- pairs, kv, tokens, all ---------------------------------------------------

def test_pairs_dict_series_and_table_row():
    spec = pairs({"NL": 2955, "BE": 2493})
    assert match(spec, "{'NL': 2955, 'BE': 2493}")
    assert match(spec, "ip_country\nNL    2955\nBE    2493\nName: count")
    assert match(spec, "   count     sum\nNL  2955  329134.08\nBE  2493  263833.85".replace("   count     sum\n", ""))
    assert not match(spec, "{'NL': 2955}")                 # every pair needed
    assert not match(spec, "{'NL': 2493, 'BE': 2955}")     # values swapped


def test_pairs_with_rounding():
    spec = pairs({"BE": 263833.851})
    assert match(spec, "BE    263833.85")
    assert not match(spec, "BE    263834")


def test_kv_and_token():
    assert match(kv("account_type", "R"), "{'account_type': 'R', 'mcc': 5942}")
    assert not match(kv("account_type", "R"), "{'account_type': 'RX'}")
    assert match(token("E"), "lowest ACI: E")
    assert not match(token("E"), "EUR total")


def test_all_of():
    spec = all_of(num(12), num(729.31))
    assert match(spec, "12 transactions, 729.31 EUR")
    assert not match(spec, "12 transactions")


# --- first step, checkpoint list -----------------------------------------------

def test_first_hit_step_uses_code_steps_only():
    steps = [
        {"step": 1, "action_type": "invalid", "stdout": "1277"},
        {"step": 2, "action_type": "code", "stdout": "nothing"},
        {"step": 3, "action_type": "code", "stdout": "count 1277"},
        {"step": 4, "action_type": "code", "stdout": "1277 again"},
    ]
    assert first_hit_step(num(1277), steps) == 3
    assert first_hit_step(num(9), steps) is None


def test_thirty_checkpoints_six_tasks():
    assert len(CHECKPOINTS) == 30
    by_task = {}
    for c in CHECKPOINTS:
        by_task[c.task_id] = by_task.get(c.task_id, 0) + 1
    assert by_task == {5: 3, 49: 7, 1305: 4, 1753: 5, 1871: 6, 2697: 5}
    assert len({c.id for c in CHECKPOINTS}) == 30


def test_exactly_three_weak_checkpoints():
    assert sorted(c.id for c in CHECKPOINTS if c.weak) == ["2697.6", "49.8", "5.3"]


# --- scorer script --------------------------------------------------------------

def test_score_checkpoints_script(tmp_path, capsys):
    from scripts import score_checkpoints as sc

    specs = {c.id: num(-424242) for c in CHECKPOINTS}       # made-up "true values"
    specs["5.1"] = num(111)
    specs["5.2"] = idset([7, 8, 9])
    runs = tmp_path / "runs"
    runs.mkdir()

    def run(run_id, task, outs, batch_id="b1"):
        (runs / f"{run_id}.manifest.json").write_text(json.dumps(
            {"run_id": run_id, "task_id": task, "batch_id": batch_id}), encoding="utf-8")
        (runs / f"{run_id}.jsonl").write_text("".join(
            json.dumps({"step": i, "action_type": "code", "stdout": o}) + "\n"
            for i, o in enumerate(outs, 1)), encoding="utf-8")

    specs["5.3"] = token("NL")                              # weak checkpoint
    run("r1", 5, ["x", "rows 111", "[9, 8, 7]"])           # main: 2 of 2 hit; weak: miss
    run("r2", 5, ["nothing", "NL"])                       # main: 0 of 2; weak: hit
    run("r3", 70, ["111"])                                # not a checkpoint task: skipped
    rows = sc.main([], runs_dir=runs, specs=specs)

    by = {(r["run_id"], r["checkpoint_id"]): r for r in rows}
    assert by[("r1", "5.1")]["hit"] == 1 and by[("r1", "5.1")]["first_step_hit"] == 2
    assert by[("r1", "5.2")]["first_step_hit"] == 3 and by[("r1", "5.3")]["hit"] == 0
    assert by[("r2", "5.3")]["hit"] == 1 and by[("r2", "5.3")]["first_step_hit"] == 2
    assert by[("r1", "5.3")]["weak"] == 1 and by[("r1", "5.1")]["weak"] == 0
    assert not any(r["run_id"] == "r3" for r in rows)
    with (runs / "checkpoints.csv").open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        assert reader.fieldnames == sc.COLUMNS
        assert len(list(reader)) == 6
    out = capsys.readouterr().out
    assert "task    5: main 0.500 (2 run(s), 2 cp) | weak 0.500 (1 cp)" in out
    assert "424242" not in out and "111" not in out.split("Wrote")[0]


def test_weak_checkpoints_are_excluded_from_the_main_rate_and_none_when_absent():
    from scripts import score_checkpoints as sc
    rows = [
        {"run_id": "a", "batch_id": "b", "task_id": 1, "checkpoint_id": "1.1", "hit": 1, "weak": 0},
        {"run_id": "a", "batch_id": "b", "task_id": 1, "checkpoint_id": "1.2", "hit": 0, "weak": 0},
        {"run_id": "a", "batch_id": "b", "task_id": 1, "checkpoint_id": "1.3", "hit": 1, "weak": 1},
        {"run_id": "a", "batch_id": "b", "task_id": 2, "checkpoint_id": "2.1", "hit": 1, "weak": 0},
    ]
    s = sc.summarise(rows)["b"]
    assert s[1]["mean_hit_rate"] == 0.5 and s[1]["mean_weak_hit_rate"] == 1.0
    assert s[2]["mean_hit_rate"] == 1.0 and s[2]["mean_weak_hit_rate"] is None


def test_oracles_compute_from_context_files():
    from agent import config
    from eval.checkpoints import true_specs
    if not (config.CONTEXT_SOURCE / "payments.csv").exists():
        pytest.skip("data/ not present (git-ignored)")
    specs = true_specs()
    assert set(specs) == {c.id for c in CHECKPOINTS}
    assert all(isinstance(s, dict) and "kind" in s for s in specs.values())


# --- separation: agent side never imports the evaluator ------------------------

def test_agent_modules_do_not_import_eval_statically():
    for path in (ROOT / "src" / "agent").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            assert not any(n == "eval" or n.startswith("eval.") for n in names), path.name


def test_importing_agent_modules_does_not_load_eval():
    code = ("import sys, pkgutil, importlib, agent\n"
            "for m in pkgutil.iter_modules(agent.__path__):\n"
            "    importlib.import_module('agent.' + m.name)\n"
            "print(any(k == 'eval' or k.startswith('eval.') for k in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True,
                         env={**__import__('os').environ, "PYTHONPATH": str(ROOT / "src")})
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "False"
