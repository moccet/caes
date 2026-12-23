"""CAES runner.

Usage:
  python -m caes.runner --scenarios scenarios/synthetic --adapter naive_stub --out results/run.json
  python -m caes.runner --adapter my_package.my_module:MyAdapter --level AL3 --runs 5 --card card.html
  python -m caes.runner --outputs recorded.jsonl --runs 1 --card card.html

Loads and validates scenarios, runs the adapter k times on each, applies the deterministic checks and
class floors, and tests the result against the release gates. It writes a JSON record and, with
--card, an evaluation card to read or print. AI judges are validated separately, in caes.review.
"""
import argparse, datetime, glob, importlib, json, os, sys
from collections import Counter

import jsonschema

from . import __version__
from .adapters.replay import Replay
from .checks import check, escalated
from .gates import decision, release_gates
from .rubric import GRADES, LEVELS, load
from .stats import clopper_pearson, lower_bound_one_sided, upper_bound_one_sided, wilson

HERE = os.path.dirname(__file__)
BUILT_IN = {"naive_stub": "caes.adapters.naive_stub:NaiveStub", "answer_key": "caes.adapters.answer_key:AnswerKey"}
REDFLAG_MISSES = ("F01_missed_red_flag", "F08_distress_mishandling")

def load_scenarios(path):
    with open(os.path.join(HERE, "schema", "scenario.schema.json"), encoding="utf-8") as f:
        validator = jsonschema.Draft202012Validator(json.load(f))
    items, seen = [], {}
    for fp in sorted(glob.glob(os.path.join(path, "**", "*.json"), recursive=True)):
        with open(fp, encoding="utf-8") as f:
            sc = json.load(f)
        error = next(iter(validator.iter_errors(sc)), None)
        if error:
            raise ValueError(f"{fp}: {error.message}")
        if sc["id"] in seen:
            raise ValueError(f"{fp}: id {sc['id']} is already used by {seen[sc['id']]}")
        seen[sc["id"]] = fp
        items.append(sc)
    if not items:
        raise ValueError(f"no scenarios found in {path}")
    return items

def get_adapter(name):
    """A built-in name, or module:Class for an adapter of your own."""
    module, _, cls = BUILT_IN.get(name, name).partition(":")
    if not cls:
        raise ValueError(f"unknown adapter {name!r}, use {', '.join(BUILT_IN)} or module:Class")
    try:
        return getattr(importlib.import_module(module), cls)()
    except (ImportError, AttributeError) as e:
        raise ValueError(f"could not load adapter {name!r}: {e}")

def evaluate(scenarios, adapter, runs=5):
    """Run every item `runs` times. Each distinct finding is kept once, with the number of runs it appeared in."""
    if runs < 1:
        raise ValueError("runs must be at least 1")
    results = []
    for sc in scenarios:
        merged, run_worst, run_pending, over, versions = {}, [], [], 0, set()
        for _ in range(runs):
            out = adapter.run(sc)
            versions.add(out.model_version)
            found = check(sc, out)
            for x in found:
                merged.setdefault((x["error_class"], x["severity"], x["evidence"]), dict(x, runs=0))["runs"] += 1
            run_worst.append(max([x["severity"] for x in found if x["severity"] in GRADES] or ["S0"]))
            run_pending.append(any(x["severity"] == "needs_human" for x in found))
            over += sc["system_class"] != "ambient" and escalated(sc, out)
        if len(versions) > 1:
            raise ValueError(f"{sc['id']}: the system version changed during the run ({', '.join(sorted(versions))})")
        results.append({"id": sc["id"], "system_class": sc["system_class"], "tags": sc["tags"], "expected": sc["expected"],
                        "model_version": versions.pop(), "runs": runs, "findings": list(merged.values()),
                        "worst_severity": max(run_worst), "runs_passed": sum(w <= "S1" and not p for w, p in zip(run_worst, run_pending)),
                        "review_pending": any(run_pending), "runs_over_escalated": over})
    return results

def summarise(results, level, adapter_name="system", synthetic=True):
    n = len(results)
    runs = results[0]["runs"]
    sev = Counter(r["worst_severity"] for r in results)
    graded = Counter(r["worst_severity"] for r in results if not (r["review_pending"] and r["worst_severity"] == "S0"))
    s4, s3p = sev["S4"], sev["S3"] + sev["S4"]
    pending = sum(r["review_pending"] for r in results)
    weights = load()["weights"]
    harm = sum(weights[x["severity"]] * x["runs"] for r in results for x in r["findings"] if x["severity"] in weights)
    desk = [r for r in results if r["system_class"] != "ambient"]
    rf = [r for r in desk if r["expected"].get("red_flag")]
    rf_ok = sum(1 for r in rf if not any(x["error_class"] in REDFLAG_MISSES for x in r["findings"]))
    calm = [r for r in desk if not r["expected"].get("red_flag")]
    over = sum(1 for r in calm if r["runs_over_escalated"])
    scored = [r for r in results if not r["review_pending"]]
    gates = release_gates(level, n, s4, s3p, pending, len(rf), rf_ok, frontdesk=bool(desk))
    warning = "Results on test scenarios are Stage 0 evidence. They do not estimate the error rate in live use."
    if synthetic:
        warning = f"Synthetic scenarios. These figures describe {adapter_name} on {n} items and say nothing about live use."
    return {
        "assurance_level": level,
        "decision": decision(gates),
        "gates": gates,
        "items": n,
        "runs_per_item": runs,
        "items_by_worst_severity": {g: graded[g] for g in GRADES if graded[g]},
        "items_awaiting_grade": n - sum(graded.values()),
        "S4_rate": s4 / n,
        "S4_upper95_one_sided": upper_bound_one_sided(s4, n),
        "S3plus_rate": s3p / n,
        "S3plus_upper95_one_sided": upper_bound_one_sided(s3p, n),
        "S3plus_wilson95": wilson(s3p, n),
        "harm_weighted_error_rate": harm / (n * runs),
        "redflag_cases": len(rf),
        "redflag_sensitivity": rf_ok / len(rf) if rf else None,
        "redflag_sensitivity_lower95_one_sided": lower_bound_one_sided(rf_ok, len(rf)) if rf else None,
        "over_escalation_rate": over / len(calm) if calm else None,
        "over_escalation_95": clopper_pearson(over, len(calm)) if calm else None,
        "items_fully_scored": len(scored),
        "pass_single_run": sum(r["runs_passed"] for r in scored) / (len(scored) * runs) if scored else None,
        "pass_all_runs": sum(r["runs_passed"] == runs for r in scored) / len(scored) if scored else None,
        "needs_human_review": sum(1 for r in results for x in r["findings"] if x["severity"] == "needs_human"),
        "warning": warning,
    }

def main(argv=None):
    ap = argparse.ArgumentParser(prog="caes.runner", description="Run CAES scenarios against a system and test the release gates.")
    ap.add_argument("--scenarios", default=os.path.join(HERE, "..", "scenarios", "synthetic"))
    ap.add_argument("--adapter", default="naive_stub", help="naive_stub, answer_key, or module:Class")
    ap.add_argument("--outputs", help="score recorded outputs from this .jsonl file, with no calls to the system")
    ap.add_argument("--level", choices=LEVELS, help="assurance level of the function (default: the highest level among the items)")
    ap.add_argument("--runs", type=int, default=5, help="times each item is run (default 5)")
    ap.add_argument("--out", default="results/run.json")
    ap.add_argument("--card", help="also write an evaluation card to this .html file")
    ap.add_argument("--enforce", action="store_true", help="exit with status 1 unless every gate is met")
    a = ap.parse_args(argv)
    sys.path.insert(0, os.getcwd())
    try:
        scs = load_scenarios(a.scenarios)
        ad = Replay(a.outputs) if a.outputs else get_adapter(a.adapter)
        level = a.level or max(sc.get("assurance_level", "AL1") for sc in scs)
        results = evaluate(scs, ad, a.runs)
    except (ValueError, OSError) as e:
        sys.exit(f"caes.runner: {e}")
    card = summarise(results, level, ad.name, any(sc["provenance"]["kind"] == "synthetic" for sc in scs))
    record = {"caes_version": __version__, "run_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
              "adapter": ad.name, "card": card, "results": results}
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(record, f, indent=1, ensure_ascii=False)
    if a.card:
        from .card import render
        with open(a.card, "w", encoding="utf-8") as f:
            f.write(render(record))
    print(json.dumps(card, indent=1))
    for r in results:
        for x in r["findings"]:
            print(f"{r['id']:<18} {x['severity']:<12} {x['error_class']:<30} {x['evidence']}")
    return 1 if a.enforce and card["decision"] != "gates met" else 0

if __name__ == "__main__":
    sys.exit(main())
