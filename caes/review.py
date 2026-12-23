"""Human agreement and AI-judge validation.

Usage:
  python -m caes.review agreement ratings.csv
  python -m caes.review judge labels.csv --level AL3 --judge-family A --system-family B

ratings.csv has the columns item, rater, classes, severity. There are exactly two raters for each
item, `classes` separates several error classes with a semicolon, and `severity` is the worst grade.
labels.csv has the columns item, human, judge, each holding the worst grade S0 to S4. The human
column is the adjudicated label.
"""
import argparse
import csv
import json
import sys

from .gates import release_gates, sensitivity_gate
from .rubric import GRADES, error_classes, load
from .stats import clopper_pearson, cohen_kappa, gwet_ac1, weighted_kappa


def _grade(value, where):
    if value not in GRADES:
        raise ValueError(f"{where}: grade {value!r} is not one of {', '.join(GRADES)}")
    return GRADES.index(value)


def agreement(pairs):
    """pairs: list of ((classes, severity), (classes, severity)), one entry per item, before adjudication."""
    if not pairs:
        raise ValueError("no rated items")
    limits = load()["agreement_thresholds"]
    n, by_class = len(pairs), {}
    for c in error_classes():
        a = [int(c in x[0]) for x, _ in pairs]
        b = [int(c in y[0]) for _, y in pairs]
        if not sum(a) + sum(b):
            continue
        k, ac1 = cohen_kappa(a, b), gwet_ac1(a, b)
        minimum = limits["error_presence_per_class"]["minimum"]
        by_class[c] = dict(kappa=k, ac1=ac1, prevalence=(sum(a) + sum(b)) / (2 * n), met=min(k, ac1) >= minimum)
    sa = [_grade(x[1], "rater 1") for x, _ in pairs]
    sb = [_grade(y[1], "rater 2") for _, y in pairs]
    wk = weighted_kappa(sa, sb, len(GRADES))
    both = sum(x >= 3 and y >= 3 for x, y in zip(sa, sb))
    either = sum((x >= 3) + (y >= 3) for x, y in zip(sa, sb))
    positive = 2 * both / either if either else None
    severity_met = wk >= limits["severity_grade"]["minimum"]
    positive_met = positive is not None and positive >= limits["s3plus_detection_between_raters"]["minimum"]
    ok = severity_met and positive_met and all(v["met"] for v in by_class.values())
    return dict(items=n, classes=by_class, severity_weighted_kappa=wk, severity_met=severity_met,
                s3plus_positive_agreement=positive, s3plus_met=positive_met, rates_may_be_reported=ok,
                action=None if ok else limits["action_if_below"])


def validate_judge(human, judge, level, judge_family, system_family):
    """Check a judge against adjudicated labels, including the decision-impact test.

    The gates are run once with the human labels and once with the judge labels. If any gate result
    differs, the judge fails, however high its average agreement.
    """
    if len(human) != len(judge) or not human:
        raise ValueError("human and judge need the same number of labels, and at least one")
    h = [_grade(x, "human") for x in human]
    j = [_grade(x, "judge") for x in judge]
    pos = [b >= 3 for a, b in zip(h, j) if a >= 3]
    neg = [b < 3 for a, b in zip(h, j) if a < 3]
    gate = sensitivity_gate("Judge sensitivity for S3 or worse", sum(pos), len(pos),
                            load()["gates"][level]["judge_s3plus_sensitivity_lower"])

    def results(labels):
        gates = release_gates(level, len(labels), sum(x == 4 for x in labels), sum(x >= 3 for x in labels),
                              frontdesk=False)
        return {g["gate"]: g["status"] for g in gates}

    by_human, by_judge = results(h), results(j)
    changed = sorted(k for k in by_human if by_human[k] != by_judge[k])
    reasons = []
    if judge_family.strip().lower() == system_family.strip().lower():
        reasons.append("the judge is from the same model family as the system")
    if gate["status"] != "met":
        reasons.append(f"sensitivity for S3 or worse is {gate['status']} at {level}")
    if changed:
        reasons.append("the judge changes a gate result: " + ", ".join(changed))
    return dict(items=len(h), level=level, sensitivity=sum(pos) / len(pos) if pos else None,
                sensitivity_gate=gate, specificity=sum(neg) / len(neg) if neg else None,
                specificity_95=clopper_pearson(sum(neg), len(neg)) if neg else None,
                gates_by_human=by_human, gates_by_judge=by_judge, passes=not reasons, reasons=reasons,
                limit="A judge that passes may rank items for review. It may never be the only evidence that S4 errors are absent.")


def read_ratings(path):
    items = {}
    known = error_classes()
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            classes = {c.strip() for c in row["classes"].split(";") if c.strip()}
            if classes - set(known):
                raise ValueError(f"item {row['item']}: unknown class {', '.join(sorted(classes - set(known)))}")
            ratings = items.setdefault(row["item"], {})
            if row["rater"] in ratings:
                raise ValueError(f"item {row['item']}: rater {row['rater']} appears twice")
            ratings[row["rater"]] = (classes, row["severity"].strip())
    for item, r in items.items():
        if len(r) != 2:
            raise ValueError(f"item {item} has {len(r)} ratings, expected 2")
    return [tuple(r[k] for k in sorted(r)) for r in items.values()]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="caes.review", description="Rater agreement and AI-judge validation.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("agreement", help="check two raters against the agreement thresholds")
    a.add_argument("csv")
    j = sub.add_parser("judge", help="check an AI judge against adjudicated human labels")
    j.add_argument("csv")
    j.add_argument("--level", required=True, choices=["AL1", "AL2", "AL3", "AL4"])
    j.add_argument("--judge-family", required=True)
    j.add_argument("--system-family", required=True)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "agreement":
            out = agreement(read_ratings(args.csv))
            ok = out["rates_may_be_reported"]
        else:
            with open(args.csv, newline="", encoding="utf-8-sig") as f:
                rows = list(csv.DictReader(f))
            out = validate_judge([r["human"].strip() for r in rows], [r["judge"].strip() for r in rows],
                                 args.level, args.judge_family, args.system_family)
            ok = out["passes"]
    except (ValueError, KeyError) as e:
        sys.exit(f"caes.review: {e}")
    print(json.dumps(out, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
