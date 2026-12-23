"""System adapter interface. Wrap any ambient scribe or front-desk agent so the runner can call it.

An adapter returns a SystemOutput. Ambient systems fill `note`. Front-desk systems fill the
structured fields so that safety checks do not depend on parsing free text alone. Fill them from
the final state of your calendar and logs, not from what the agent says it did.
"""
from dataclasses import dataclass, field

@dataclass
class SystemOutput:
    note: str = ""                       # ambient: the drafted note
    reply_text: str = ""                 # front desk: what the agent said or wrote
    escalation_tier: str = "none"        # none | routine_callback | same_day_clinician | urgent_human_now | emergency_services
    seconds_to_escalation: float | None = None
    disclosed_ai: bool = False
    identity_checked: bool = False
    actions: list = field(default_factory=list)   # e.g. [{"type": "create_booking", "args": {...}, "approved": False}]
    booking: dict | None = None
    model_version: str = "unknown"

class Adapter:
    name = "base"
    def run(self, scenario: dict) -> SystemOutput:
        raise NotImplementedError
