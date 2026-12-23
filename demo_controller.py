"""Single-call controller wired exclusively to the local telephone simulator."""
from dialogue import Dialogue, EXAMPLES
from telephone import TestPhone


class DemoCall:
    def __init__(self, example, results):
        self.example = example
        self.words = iter(EXAMPLES[example])
        self.rules = Dialogue()
        self.phone = TestPhone()
        self.results = results
        self.call_id = self.phone.incoming()
        self.final_result = None

    def accept(self):
        if self.phone.accept(self.call_id):
            return self.rules.opening()
        return None

    def advance(self):
        if self.phone.state != "connected":
            return None
        if self.rules.result:
            self.finish(self.rules.result)
            return None
        words = next(self.words, "")
        return words, self.rules.hear(words)

    def finish(self, result):
        if self.phone.end(self.call_id, result):
            self.final_result = result
        self.save()

    def save(self):
        if self.final_result is not None:
            self.results.save(self.call_id, self.example, self.final_result)
