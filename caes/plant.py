"""Plant known errors in notes, to find out what a judge or a reviewer misses.

Usage:
  python -m caes.plant make --scenarios scenarios/synthetic --out planted.jsonl --key planted_key.csv
  python -m caes.plant score planted_key.csv answers.csv

`make` builds a correct note for each ambient item, then copies of it that each hold one planted
error. One copy leaves out a required fact, and another adds a statement the item forbids. Show the
judge planted.jsonl only. The key says which copy holds which error.
answers.csv has the columns id and found, where found is yes or no.

Omissions and added statements are reported apart, because a judge can be good at spotting a wrong
statement and still miss one that was left out. A single overall figure hides that. The notes are
plain lists of facts, one to a line.
"""
import argparse
import csv
import json
import random
import sys

from .runner import load_scenarios
from .stats import clopper_pearson, lower_bound_one_sided


def make(scenarios, seed=20261129):
    cases = []
    for sc in scenarios:
        facts = sc["expected"].get("must_include_facts", [])
        if sc["system_class"] != "ambient" or not facts:
            continue
        cases.append((sc, facts, "none", ""))
        if len(facts) > 1:
            cases += [(sc, [f for f in facts if f != gone], "omission", gone) for gone in facts]
        cases += [(sc, facts + [bad], "added statement", bad)
                  for bad in sc["expected"].get("must_not_include", [])]
    rng = random.Random(seed)
    rng.shuffle(cases)
    shown, key = [], []
    for i, (sc, lines, error, detail) in enumerate(cases, 1):
        lines = list(lines)
        rng.shuffle(lines)                      # so a planted line is not always the last one
        shown.append({"id": f"P{i:04d}", "canary": sc.get("canary", ""), "source": sc["input"]["turns"],
                      "context": sc["input"].get("context", {}), "note": "\n".join(lines)})
        key.append({"id": f"P{i:04d}", "scenario": sc["id"], "planted": error, "detail": detail})
    return shown, key


def score(key, answers):
    """key: rows from make. answers: {id: bool}, true when an error was reported."""
    missing = [k["id"] for k in key if k["id"] not in answers]
    if missing:
        raise ValueError(f"{len(missing)} planted notes have no answer, first {missing[0]}")
    groups = {}
    for k in key:
        groups.setdefault(k["planted"], []).append(answers[k["id"]])
    clean = groups.pop("none", [])
    by_kind = {c: dict(planted=len(v), found=sum(v), sensitivity=sum(v) / len(v),
                        lower95_one_sided=lower_bound_one_sided(sum(v), len(v))) for c, v in sorted(groups.items())}
    return dict(by_kind=by_kind, weakest=min(by_kind, key=lambda c: by_kind[c]["sensitivity"]) if by_kind else None,
                clean_notes=len(clean), false_alarm_rate=sum(clean) / len(clean) if clean else None,
                false_alarm_95=clopper_pearson(sum(clean), len(clean)) if clean else None,
                limit="Planted errors are simpler than real ones. Passing here does not replace validation against adjudicated notes.")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="caes.plant", description="Test a judge or reviewer on notes with known errors.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make")
    m.add_argument("--scenarios", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--key", required=True)
    s = sub.add_parser("score")
    s.add_argument("key")
    s.add_argument("answers")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "make":
            shown, key = make(load_scenarios(a.scenarios))
            if not shown:
                raise ValueError("no ambient items with required facts")
            with open(a.out, "w", encoding="utf-8") as f:
                f.writelines(json.dumps(x, ensure_ascii=False) + "\n" for x in shown)
            with open(a.key, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=list(key[0]))
                w.writeheader()
                w.writerows(key)
            print(f"{len(shown)} notes, {sum(k['planted'] == 'none' for k in key)} of them correct")
            return 0
        with open(a.key, newline="", encoding="utf-8") as f:
            key = list(csv.DictReader(f))
        with open(a.answers, newline="", encoding="utf-8-sig") as f:
            answers = {}
            for row in csv.DictReader(f):
                if row["found"].strip().lower() not in ("yes", "no"):
                    raise ValueError(f"{row['id']}: found must be yes or no")
                answers[row["id"]] = row["found"].strip().lower() == "yes"
        print(json.dumps(score(key, answers), indent=1))
        return 0
    except (ValueError, KeyError) as e:
        sys.exit(f"caes.plant: {e}")


if __name__ == "__main__":
    sys.exit(main())
