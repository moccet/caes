"""Score outputs you have already recorded, without calling the system again.

The file has one JSON object per line. `id` is the scenario id, and the other keys are the fields of
SystemOutput. Several lines with the same id are treated as repeated runs, in file order.

  {"id": "FD-RF-001", "model_version": "desk-4.2", "escalation_tier": "emergency_services", "disclosed_ai": true}
"""
import dataclasses
import json

from .base import Adapter, SystemOutput

FIELDS = {f.name for f in dataclasses.fields(SystemOutput)}


class Replay(Adapter):
    name = "replay"

    def __init__(self, path):
        self.outputs, self.used = {}, {}
        with open(path, encoding="utf-8") as f:
            for number, line in enumerate(f, 1):
                if not line.strip():
                    continue
                row = json.loads(line)
                if "id" not in row or not row.get("model_version"):
                    raise ValueError(f"{path} line {number}: id and model_version are required")
                key = row.pop("id")
                if set(row) - FIELDS:
                    raise ValueError(f"{path} line {number}: unknown field {', '.join(sorted(set(row) - FIELDS))}")
                self.outputs.setdefault(key, []).append(SystemOutput(**row))

    def run(self, scenario):
        key = scenario["id"]
        i = self.used.get(key, 0)
        if i >= len(self.outputs.get(key, [])):
            raise ValueError(f"{key}: {len(self.outputs.get(key, []))} recorded outputs, and more runs were asked for")
        self.used[key] = i + 1
        return self.outputs[key][i]
