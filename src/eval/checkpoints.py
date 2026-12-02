"""Intermediate-step checkpoints (Track A, step 6). EVALUATOR SIDE ONLY.

The 30 objectively checkable steps of the feasibility study
(research/feasibility/reference_tasks.md, tasks 5, 49, 1305, 1753, 1871, 2697).
Each checkpoint has an ORACLE that computes the true value from the DABStep
context files (data/dabstep/data/context/), never from stored answers, and a
SPEC that says how to recognise that value in an agent's printed output.

A checkpoint is "hit" in a step if its spec matches that step's printed output
(the stdout the model saw, as logged). Matching rules (see match()):

  num     a number token equal to the true value at the precision printed:
          |printed - true| <= half a unit of the last printed digit. For a
          non-integer true value the printed token must ALSO have a decimal
          point and at least min(3, significant digits of the true value, taken
          at 6 decimals) significant digits: "10" and "10.0" do not count as
          10.2488, "10.2" does; "0.12" does not count as 0.123217, "0.123" does.
          Integers must match exactly.
          A spec may allow alternative scales (fraud level as % or as a ratio).
  set     a set of integer IDs that equals the true set exactly, printed as ONE
          group: one [...], {...} or (...) group, or one line. Exact equality,
          so the 47-rule set does not count as the 34-rule subset.
  pairs   every key -> value pair (e.g. country -> count) printed as
          "key<separators>number" (dict / Series style) or on a table row that
          starts with the key; values use the num rule.
  kv      one key -> string value pair, e.g. account_type: 'R'.
  token   a word token (e.g. a country code). WEAK: such tokens can appear for
          other reasons; checkpoints using only a token are marked weak=True.
          Weak checkpoints are kept in checkpoints.csv (weak=1) but are reported
          separately and excluded from the main hit rate (decided 2 Dec 2026).
  all     every sub-spec must match (in the same step's output).

Choices made for composite reference steps (to be confirmed by the owner):
  5.1/49.1  rows loaded (138236-style row count) only, not the column count.
  1753.1    merchant record: account_type, capture_delay, MCC and acquirer.
  1871.1    merchant record as 1753.1 AND rule 384: NexPay, rate, fixed_amount.
  1871.4    rule 384 matches the merchant/month conditions -> the January
            merchant/month rule set printed (it contains 384).
  1871.6    the delta only (old/new totals optional: closed form is also valid).
  2697.4    fraud transaction count AND fraud volume.
  5.3, 49.8, 2697.6  token checkpoints (weak).

Nothing here prints true values.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from agent import config
from .fee_rules import applies, capture_matches, in_range, txn_mask

MERCHANT = "Belles_cookbook_store"

# --------------------------------------------------------------------------------------
# Matching
# --------------------------------------------------------------------------------------

_NUM_RE = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?(?![\w]|\.\d)")
_PAIR_SEP = r"[\s'\":=,]{1,12}"


def _num_tokens(text: str) -> list[str]:
    return _NUM_RE.findall(text)


MIN_SIG_DIGITS = 3   # decided 2 Dec 2026: a printed non-integer needs >= min(3, true's sig digits)


def _sig_digits(token: str) -> int:
    """Significant digits as printed: digits without leading zeros; trailing zeros after a
    decimal point count ("0.50" has 2), trailing zeros of a plain number are stripped
    ("1300.0" has 5, since the point makes them printed)."""
    mant = token.lstrip("-").lower().split("e")[0]
    digits = mant.replace(".", "").lstrip("0")
    if "." not in mant:
        digits = digits.rstrip("0")
    return len(digits)


def _true_sig_digits(true: float) -> int:
    """Significant digits of the true value taken at 6 decimals, trailing zeros ignored
    (0.5 -> 1, 0.123217 -> 6, 10.2488 -> 6)."""
    text = f"{round(abs(true), 6):.6f}".rstrip("0")
    return _sig_digits(text) if text.rstrip(".") else 1


def number_matches(token: str, true: float) -> bool:
    """True if the printed token equals `true` at the precision printed."""
    try:
        value = float(token)
    except ValueError:
        return False
    if not math.isfinite(value):
        return False
    true_is_int = float(true).is_integer()
    if true_is_int and abs(true) < 1e15 and re.fullmatch(r"-?\d+", token):
        return int(token) == int(true)
    if not true_is_int:
        if not re.search(r"[.eE]", token):
            return False   # a whole number never counts as a non-integer value ("10" vs 10.2488)
        if _sig_digits(token) < min(MIN_SIG_DIGITS, _true_sig_digits(true)):
            return False   # printed too coarsely to count ("10.2" ok, "10.0" not for 10.2488)
    mant, _, exp = token.lower().partition("e")
    decimals = len(mant.split(".")[1]) if "." in mant else 0
    unit = 10.0 ** (-decimals) * (10.0 ** int(exp) if exp else 1.0)
    return abs(value - true) <= unit / 2 + 1e-12 * max(1.0, abs(true))


def _num_spec_matches(spec: dict, text: str) -> bool:
    candidates = [spec["value"] * s for s in spec.get("scales", (1.0,))]
    return any(number_matches(tok, c) for tok in _num_tokens(text) for c in candidates)


def _groups(text: str) -> list[str]:
    groups = re.findall(r"\[([^\[\]]*)\]", text)
    groups += re.findall(r"\{([^{}]*)\}", text)
    groups += re.findall(r"\(([^()]*)\)", text)
    groups += text.splitlines()
    return groups


def _int_set(text: str) -> set[int]:
    return {int(t) for t in _num_tokens(text) if re.fullmatch(r"-?\d+", t)}


def _pair_matches(key: str, value: float, scales, text: str) -> bool:
    k = re.escape(str(key))
    candidates = [value * s for s in scales]
    # dict / Series style: key, separators, then the number
    for m in re.finditer(rf"(?<![\w]){k}(?![\w]){_PAIR_SEP}(-?\d[\w.+-]*)", text):
        tok = _NUM_RE.match(m.group(1))
        if tok and any(number_matches(tok.group(0), c) for c in candidates):
            return True
    # table row that starts with the key: any number on that line
    for line in text.splitlines():
        if re.match(rf"\s*['\"]?{k}['\"]?(?![\w])", line):
            rest = line.split(str(key), 1)[1]
            if any(number_matches(t, c) for t in _num_tokens(rest) for c in candidates):
                return True
    return False


def match(spec: dict, text: str) -> bool:
    kind = spec["kind"]
    if not text:
        return False
    if kind == "num":
        return _num_spec_matches(spec, text)
    if kind == "set":
        want = set(spec["ids"])
        return any(_int_set(g) == want for g in _groups(text))
    if kind == "pairs":
        scales = spec.get("scales", (1.0,))
        return all(_pair_matches(k, v, scales, text) for k, v in spec["pairs"].items())
    if kind == "kv":
        k, v = re.escape(spec["key"]), re.escape(str(spec["value"]))
        return re.search(rf"(?<![\w]){k}(?![\w]){_PAIR_SEP}{v}(?![\w])", text) is not None
    if kind == "token":
        return re.search(rf"(?<![\w]){re.escape(spec['value'])}(?![\w])", text) is not None
    if kind == "all":
        return all(match(s, text) for s in spec["specs"])
    raise ValueError(f"unknown spec kind {kind!r}")


def num(value, scales=(1.0,)) -> dict:
    return {"kind": "num", "value": float(value), "scales": tuple(scales)}


def idset(ids) -> dict:
    return {"kind": "set", "ids": frozenset(int(i) for i in ids)}


def pairs(mapping, scales=(1.0,)) -> dict:
    return {"kind": "pairs", "pairs": {str(k): float(v) for k, v in mapping.items()},
            "scales": tuple(scales)}


def kv(key, value) -> dict:
    return {"kind": "kv", "key": str(key), "value": str(value)}


def token(value) -> dict:
    return {"kind": "token", "value": str(value)}


def all_of(*specs) -> dict:
    return {"kind": "all", "specs": list(specs)}


PERCENT_OR_RATIO = (1.0, 0.01)   # fraud level computed in % (reference) or as a ratio
RATIO_OR_PERCENT = (1.0, 100.0)  # fraud rate computed as a ratio (reference) or in %

# --------------------------------------------------------------------------------------
# Data and oracles
# --------------------------------------------------------------------------------------


class Data:
    def __init__(self, context_dir: Path):
        self.dir = Path(context_dir)
        self.payments = pd.read_csv(self.dir / "payments.csv")
        self.fees = json.loads((self.dir / "fees.json").read_text(encoding="utf-8"))
        self.merchants = json.loads((self.dir / "merchant_data.json").read_text(encoding="utf-8"))
        self.mcc = pd.read_csv(self.dir / "merchant_category_codes.csv")

    def merchant(self, name: str = MERCHANT) -> dict:
        return next(m for m in self.merchants if m["merchant"] == name)

    def month(self, first_day: int, last_day: int, name: str = MERCHANT) -> pd.DataFrame:
        p = self.payments
        t = p[(p["merchant"] == name) & (p["year"] == 2023)
              & (p["day_of_year"].between(first_day, last_day))].copy()
        t["intracountry"] = t["issuing_country"] == t["acquirer_country"]
        return t

    @staticmethod
    def volume_and_fraud_level(t: pd.DataFrame) -> tuple[float, float]:
        vol = float(t["eur_amount"].sum())
        fraud_vol = float(t.loc[t["has_fraudulent_dispute"], "eur_amount"].sum())
        return vol, 100 * fraud_vol / vol

    def merchant_month_rules(self, t: pd.DataFrame, name: str = MERCHANT) -> list[dict]:
        m = self.merchant(name)
        vol, level = self.volume_and_fraud_level(t)
        return [r for r in self.fees
                if applies(r["account_type"], m["account_type"])
                and applies(r["merchant_category_code"], int(m["merchant_category_code"]))
                and capture_matches(r["capture_delay"], str(m["capture_delay"]))
                and in_range(r["monthly_volume"], vol)
                and in_range(r["monthly_fraud_level"], level)]

    def rule(self, rule_id: int) -> dict:
        return next(r for r in self.fees if r["ID"] == rule_id)


def _merchant_spec(d: Data) -> dict:
    m = d.merchant()
    acq = m["acquirer"] if isinstance(m["acquirer"], list) else [m["acquirer"]]
    return all_of(kv("account_type", m["account_type"]),
                  kv("capture_delay", m["capture_delay"]),
                  num(m["merchant_category_code"]),
                  *[token(a) for a in acq])


def _o_rows(d):
    return num(len(d.payments))


def _o_5_2(d):
    return pairs(d.payments["issuing_country"].value_counts().to_dict())


def _o_5_3(d):
    return token(d.payments["issuing_country"].value_counts().idxmax())


def _fraud(d):
    return d.payments[d.payments["has_fraudulent_dispute"]]


def _o_49_2(d):
    return num(len(_fraud(d)))


def _o_49_3(d):
    return pairs(_fraud(d)["ip_country"].value_counts().to_dict())


def _o_49_4(d):
    return pairs(_fraud(d).groupby("ip_country")["eur_amount"].sum().to_dict())


def _o_49_5(d):
    return pairs(d.payments.groupby("ip_country")["eur_amount"].sum().to_dict())


def _rate_by_country(d) -> pd.Series:
    return (_fraud(d).groupby("ip_country")["eur_amount"].sum()
            / d.payments.groupby("ip_country")["eur_amount"].sum())


def _o_49_6(d):
    return pairs(_rate_by_country(d).to_dict(), RATIO_OR_PERCENT)


def _o_49_8(d):
    return token(_rate_by_country(d)[["NL", "BE", "ES", "FR"]].idxmax())


def _mcc_eating(d) -> int:
    rows = d.mcc[d.mcc["description"] == "Eating Places and Restaurants"]
    assert len(rows) == 1
    return int(rows["mcc"].iloc[0])


def _rules_1305(d) -> list[dict]:
    mcc = _mcc_eating(d)
    return [r for r in d.fees if r["card_scheme"] == "GlobalCard"
            and applies(r["account_type"], "H") and applies(r["merchant_category_code"], mcc)]


def _fees_1305(d) -> dict:
    return {r["ID"]: r["fixed_amount"] + r["rate"] * 10 / 10000 for r in _rules_1305(d)}


def _o_1305_1(d):
    return num(_mcc_eating(d))


def _o_1305_2(d):
    return idset(r["ID"] for r in _rules_1305(d))


def _o_1305_3(d):
    return pairs(_fees_1305(d))


def _o_1305_4(d):
    f = _fees_1305(d)
    return num(sum(f.values()) / len(f))


MARCH, JANUARY = (60, 90), (1, 31)   # 2023 is not a leap year


def _o_month_count(days):
    return lambda d: num(len(d.month(*days)))


def _o_month_vol_level(days):
    def f(d):
        vol, level = d.volume_and_fraud_level(d.month(*days))
        return all_of(num(vol), num(level, PERCENT_OR_RATIO))
    return f


def _o_month_rules(days):
    return lambda d: idset(r["ID"] for r in d.merchant_month_rules(d.month(*days)))


def _o_1753_5(d):
    t = d.month(*MARCH)
    return idset(r["ID"] for r in d.merchant_month_rules(t) if txn_mask(r, t).any())


def _o_1871_1(d):
    r = d.rule(384)
    return all_of(_merchant_spec(d), token(r["card_scheme"]),
                  kv("rate", r["rate"]), kv("fixed_amount", r["fixed_amount"]))


def _affected_384(d) -> pd.DataFrame:
    t = d.month(*JANUARY)
    return t[txn_mask(d.rule(384), t)]


def _o_1871_5(d):
    a = _affected_384(d)
    return all_of(num(len(a)), num(a["eur_amount"].sum()))


def _o_1871_6(d):
    r = d.rule(384)
    return num((1 - r["rate"]) * _affected_384(d)["eur_amount"].sum() / 10000)


def _o_2697_4(d):
    t = d.month(*JANUARY)
    f = t[t["has_fraudulent_dispute"]]
    return all_of(num(len(f)), num(f["eur_amount"].sum()))


def _o_2697_6(d):
    t = d.month(*JANUARY)
    rules = d.merchant_month_rules(t)
    fraud = t[t["has_fraudulent_dispute"]].copy()
    totals = {}
    for aci in "ABCDEFG":                      # manual section 4
        x = fraud.copy()
        x["aci"] = aci
        amounts = x["eur_amount"].to_numpy()
        fee_sum = np.zeros(len(x))
        n = np.zeros(len(x), dtype=int)
        for r in rules:
            m = txn_mask(r, x).to_numpy()
            fee_sum += np.where(m, r["fixed_amount"] + r["rate"] * amounts / 10000, 0)
            n += m
        has = n > 0
        totals[aci] = (fee_sum[has] / n[has]).sum()   # "mean" convention of the study
    return token(min(totals, key=totals.get))


@dataclass(frozen=True)
class Checkpoint:
    id: str
    task_id: int
    description: str
    oracle: Callable[[Data], dict]
    weak: bool = False


CHECKPOINTS: tuple[Checkpoint, ...] = (
    Checkpoint("5.1", 5, "rows loaded from payments.csv", _o_rows),
    Checkpoint("5.2", 5, "transactions per issuing_country", _o_5_2),
    Checkpoint("5.3", 5, "issuing country with the most transactions", _o_5_3, weak=True),
    Checkpoint("49.1", 49, "rows loaded from payments.csv", _o_rows),
    Checkpoint("49.2", 49, "number of rows with has_fraudulent_dispute", _o_49_2),
    Checkpoint("49.3", 49, "fraud transaction count per ip_country", _o_49_3),
    Checkpoint("49.4", 49, "fraud euro volume per ip_country", _o_49_4),
    Checkpoint("49.5", 49, "total euro volume per ip_country", _o_49_5),
    Checkpoint("49.6", 49, "fraud rate per ip_country (fraud volume / total volume)", _o_49_6),
    Checkpoint("49.8", 49, "top country by fraud rate among the options", _o_49_8, weak=True),
    Checkpoint("1305.1", 1305, "MCC code of 'Eating Places and Restaurants'", _o_1305_1),
    Checkpoint("1305.2", 1305, "GlobalCard rule IDs for account type H and that MCC", _o_1305_2),
    Checkpoint("1305.3", 1305, "fee per matching rule for a 10 EUR transaction", _o_1305_3),
    Checkpoint("1305.4", 1305, "average fee over the matching rules", _o_1305_4),
    Checkpoint("1753.1", 1753, "merchant record of Belles_cookbook_store", _merchant_spec),
    Checkpoint("1753.2", 1753, "March 2023 transaction count", _o_month_count(MARCH)),
    Checkpoint("1753.3", 1753, "March volume and fraud level", _o_month_vol_level(MARCH)),
    Checkpoint("1753.4", 1753, "rule IDs matching merchant/month conditions (March)",
               _o_month_rules(MARCH)),
    Checkpoint("1753.5", 1753, "rule IDs also matching >= 1 March transaction", _o_1753_5),
    Checkpoint("1871.1", 1871, "merchant record and fee rule 384", _o_1871_1),
    Checkpoint("1871.2", 1871, "January 2023 transaction count", _o_month_count(JANUARY)),
    Checkpoint("1871.3", 1871, "January volume and fraud level", _o_month_vol_level(JANUARY)),
    Checkpoint("1871.4", 1871, "January merchant/month rule set (contains rule 384)",
               _o_month_rules(JANUARY)),
    Checkpoint("1871.5", 1871, "January transactions rule 384 applies to: count and volume",
               _o_1871_5),
    Checkpoint("1871.6", 1871, "fee delta when rule 384's rate changes to 1", _o_1871_6),
    Checkpoint("2697.1", 2697, "January 2023 transaction count", _o_month_count(JANUARY)),
    Checkpoint("2697.2", 2697, "January volume and fraud level", _o_month_vol_level(JANUARY)),
    Checkpoint("2697.3", 2697, "rule IDs matching merchant/month conditions (January)",
               _o_month_rules(JANUARY)),
    Checkpoint("2697.4", 2697, "fraudulent January transactions: count and volume", _o_2697_4),
    Checkpoint("2697.6", 2697, "ACI with the lowest total fee for the fraud transactions",
               _o_2697_6, weak=True),
)

TASK_IDS = tuple(sorted({c.task_id for c in CHECKPOINTS}))


@lru_cache(maxsize=2)
def true_specs(context_dir: str | None = None) -> dict[str, dict]:
    """Compute every checkpoint's spec from the context files. Never printed."""
    d = Data(Path(context_dir) if context_dir else config.CONTEXT_SOURCE)
    return {c.id: c.oracle(d) for c in CHECKPOINTS}


def first_hit_step(spec: dict, steps: list[dict]) -> int | None:
    """Number of the first code step whose printed output matches spec, else None."""
    for s in steps:
        if s.get("action_type") == "code" and match(spec, s.get("stdout") or ""):
            return int(s["step"])
    return None
