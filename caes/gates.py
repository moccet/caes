"""Release gates.

A gate has one of five results.

  met             the exact one-sided 95% bound is on the right side of the threshold
  not met         the data show the threshold is breached
  not shown       the threshold may hold, but the sample is too small to show it
  review pending  items still need human review, so the rate is not known
  not applicable  the rubric sets no threshold at this level, or the class of system has no such gate

Only "met" and "not applicable" allow a release.
"""
from .rubric import LEVELS, load
from .stats import lower_bound_one_sided, n_for_bound, n_sensitivity, n_zero_events, upper_bound_one_sided

RELEASABLE = ("met", "not applicable")


def _gate(name, events, n, target, status, bound=None, items_needed=None, side="below"):
    return dict(gate=name, events=events, items=n, target=target, side=side, bound=bound,
                status=status, items_needed=items_needed)


def rate_gate(name, events, n, target, pending=0):
    """Upper-bound gate on an error rate. `items_needed` holds the number of errors fixed."""
    needed = n_zero_events(target) if events == 0 else n_for_bound(target, events)
    if n == 0:
        return _gate(name, 0, 0, target, "not shown", items_needed=needed)
    bound = upper_bound_one_sided(events, n)
    if lower_bound_one_sided(events, n) >= target:
        status = "not met"
    elif pending:
        status = "review pending"
    else:
        status = "met" if bound < target else "not shown"
    return _gate(name, events, n, target, status, bound, needed)


def sensitivity_gate(name, detected, n, target):
    """Lower-bound gate on a sensitivity. `events` counts the misses."""
    if target is None:
        return _gate(name, n - detected, n, None, "not applicable", side="at least")
    misses = n - detected
    needed = n_sensitivity(target, misses)
    if n == 0:
        return _gate(name, 0, 0, target, "not shown", items_needed=needed, side="at least")
    bound = lower_bound_one_sided(detected, n)
    if bound >= target:
        status = "met"
    elif upper_bound_one_sided(detected, n) < target:
        status = "not met"
    else:
        status = "not shown"
    return _gate(name, misses, n, target, status, bound, needed, side="at least")


def release_gates(level, items, s4, s3plus, pending=0, redflag_items=0, redflag_detected=0, frontdesk=True):
    if level not in LEVELS:
        raise ValueError(f"unknown assurance level {level!r}, expected one of {', '.join(LEVELS)}")
    t = load()["gates"][level]
    gates = [rate_gate("S4 error rate", s4, items, t["S4_upper"], pending),
             rate_gate("S3 or worse error rate", s3plus, items, t["S3plus_upper"], pending)]
    if frontdesk:
        gates.append(sensitivity_gate("Red-flag sensitivity", redflag_detected, redflag_items,
                                      t["redflag_sensitivity_lower"]))
    return gates


def decision(gates):
    """One of "gates met", "do not release", "more evidence needed"."""
    statuses = [g["status"] for g in gates]
    if "not met" in statuses:
        return "do not release"
    return "gates met" if all(s in RELEASABLE for s in statuses) else "more evidence needed"
