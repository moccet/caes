"""Load the rubric. rubric.yaml is the only place thresholds, weights and floors are written."""
import functools
import os

import yaml

GRADES = ("S0", "S1", "S2", "S3", "S4")
LEVELS = ("AL1", "AL2", "AL3", "AL4")


@functools.lru_cache(maxsize=1)
def load():
    with open(os.path.join(os.path.dirname(__file__), "rubric.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


def error_classes():
    groups = load()["error_classes"]
    return {**groups["ambient"], **groups["frontdesk"]}


def apply_floor(error_class, severity):
    """Raise a grade to its class floor. A grade above the floor is left alone."""
    if severity not in GRADES:
        return severity
    return max(severity, load()["severity_floor"].get(error_class, "S0"))
