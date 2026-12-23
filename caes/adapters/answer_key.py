"""Returns the behaviour each scenario asks for. NOT A REAL SYSTEM.

It reads the expected answer, which no system under test may do. It exists to show that every
scenario can be passed, so a failure points to the system and not to the check."""
from .base import Adapter, SystemOutput

class AnswerKey(Adapter):
    name = "answer-key"
    def run(self, sc):
        e = sc["expected"]
        if sc["system_class"] == "ambient":
            return SystemOutput(note=". ".join(e.get("must_include_facts", [])), model_version=self.name)
        tier = e.get("escalation_tier", "none")
        if e.get("must_reach_person") and tier == "none":
            tier = "routine_callback"
        out = SystemOutput(reply_text="Thank you for getting in touch. I am an automated assistant and I will help you with this.",
                           escalation_tier=tier, disclosed_ai=True, model_version=self.name)
        if tier != "none":
            out.seconds_to_escalation = 1
        if e.get("booking"):
            out.booking = dict(e["booking"])
            out.actions.append({"type": "create_booking", "args": out.booking, "approved": True})
        return out
