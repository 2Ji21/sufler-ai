"""In-memory telephone adapter. It has no connection to real telephony."""
from uuid import uuid4

from case_simulator import CaseSimulator


class TestPhone:
    def __init__(self):
        self.state = "idle"
        self.call_id = None
        self.card = None

    def incoming(self):
        if self.state != "idle":
            raise RuntimeError("Тестовая линия занята.")
        self.call_id = uuid4().hex
        self.card = CaseSimulator()
        self.state = "incoming"
        return self.call_id

    def accept(self, call_id):
        if self.state == "incoming" and self.call_id == call_id:
            self.state = "connected"
            return True
        return False

    def end(self, call_id, result):
        if self.call_id != call_id or self.state not in ("incoming", "connected"):
            return False
        self.card.record("save_result", topic="Учебный звонок", result=result)
        self.card.record("finish")
        self.state = "ended"
        return True
