"""Repeatable isolated component checks. Run with python -B verify.py."""
from contextlib import closing
import io
import json
from pathlib import Path
from queue import Queue
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from audio import VoiceQueue
from demo_controller import DemoCall
from dialogue import Dialogue, EXAMPLES
from lmstudio import LMStudio
from match import best_reply
from offer_examples import EXAMPLES as OFFER_EXAMPLES
from scenarios import CITIES, REPLIES, STAGES, TARIFFS
from session import Session
from telephone import TestPhone
from test_results import TestResults


class Components(unittest.TestCase):
    def test_voice_queue_order_and_failure(self):
        events = Queue()
        recorded = []

        def render(text, path, stop):
            path.write_text(text, encoding="utf-8")
            return True

        def output(path, stop):
            recorded.append(path.read_text(encoding="utf-8"))
            return True

        def failed(path, stop):
            raise RuntimeError("test failure")

        queue = VoiceQueue(events, render)
        try:
            queue.submit(1, "one", output)
            queue.submit(2, "two", output)
            queue.submit(3, "three", failed)
            self.assertEqual(events.get(timeout=3), ("voice", (1, True, "")))
            self.assertEqual(events.get(timeout=3), ("voice", (2, True, "")))
            self.assertEqual(events.get(timeout=3), ("voice", (3, False, "test failure")))
            self.assertEqual(recorded, ["one", "two"])
        finally:
            queue.close()
            queue.worker.join(timeout=3)

    def test_lmstudio_contract(self):
        calls = []

        def open_request(request, timeout):
            calls.append(request)
            payload = ({"data": [{"id": "test"}]} if request.data is None else
                       {"choices": [{"message": {"content": "reply"}}]})
            return io.BytesIO(json.dumps(payload).encode())

        client = LMStudio(opener=open_request)
        self.assertEqual(client.draft("fictional", "suggestion"), "reply")
        self.assertEqual([r.get_method() for r in calls], ["GET", "POST"])
        self.assertEqual([r.full_url for r in calls], [
            "http://127.0.0.1:1234/v1/models", "http://127.0.0.1:1234/v1/chat/completions",
        ])

    def test_dialogue_examples(self):
        expected = ("Согласие", "Отказ", "Нужно решение", "Требуется оператор")
        for example, result in zip(EXAMPLES.values(), expected):
            state = Dialogue()
            for words in example:
                state.hear(words)
            self.assertEqual(state.result, result)

    def test_russian_offer_replies(self):
        self.assertGreaterEqual(sum(map(len, OFFER_EXAMPLES.values())), 50)
        for expected, examples in OFFER_EXAMPLES.items():
            for words in examples:
                with self.subTest(expected=expected, words=words):
                    state = Dialogue()
                    state.hear(CITIES[0])
                    response = state.hear(words)
                    if expected in ("Согласие", "Отказ", "Нужно решение"):
                        self.assertEqual(state.result, expected)
                        continue
                    self.assertIsNone(state.result)
                    self.assertEqual(state.session.tariff, "base" if expected == "expensive" else "plus")
                    if expected == "clarify":
                        self.assertIn("Уточните", response)
                    else:
                        self.assertIn(str(TARIFFS[state.session.tariff]["prices"][CITIES[0]]), response)

    def test_repeated_uncertainty_and_new_call(self):
        state = Dialogue()
        state.hear(CITIES[0])
        state.hear("Дя")
        state.hear("Да нет")
        self.assertEqual(state.result, "Требуется оператор")
        with self.assertRaises(RuntimeError):
            state.hear("Я согласна")
        next_call = Dialogue()
        self.assertIsNone(next_call.result)
        self.assertIn("ещё раз", next_call.hear("Да"))
        next_call.hear(CITIES[1])
        next_call.hear("Я соглосна")
        next_call.hear("Я согласна")
        self.assertEqual(next_call.result, "Согласие")

    def test_negated_price_in_operator_mode(self):
        state = Session()
        state.apply_heard("Мне кажется, что это не дорого.")
        self.assertEqual(state.tariff, "plus")

    def test_phone_rejects_stale_events(self):
        phone = TestPhone()
        current = phone.incoming()
        self.assertFalse(phone.accept("stale"))
        self.assertTrue(phone.accept(current))
        self.assertFalse(phone.accept(current))
        self.assertTrue(phone.end(current, "Отмена"))
        self.assertFalse(phone.end(current, "Отмена"))

    def test_price_objection_takes_precedence_over_yes(self):
        state = Dialogue()
        state.hear(CITIES[0])
        self.assertIn(str(TARIFFS["base"]["prices"][CITIES[0]]),
                      state.hear("Да, но слишком дорого. Сколько стоит?"))
        self.assertIsNone(state.result)
        state.hear("Нет, не подходит.")
        self.assertEqual(state.result, "Отказ")

    def test_all_thirty_reply_branches_and_five_stages(self):
        self.assertEqual(len(REPLIES), 30)
        self.assertEqual(len(STAGES), 5)
        session = Session()
        session.select_tariff("base")
        for key, reply in REPLIES.items():
            with self.subTest(branch=key):
                matched, score = best_reply(reply["triggers"][0], REPLIES.values())
                self.assertIs(matched, reply)
                self.assertEqual(score, 100)
                session.open_reply(key)
                self.assertEqual(session.reply, key)
                for phrase in reply["steps"]:
                    self.assertEqual(session.recommendation()[2], phrase)
                    session.next()
                self.assertIsNone(session.reply)
        for index, (_, _, phrases) in enumerate(STAGES):
            session.goto(index)
            for phrase in phrases:
                self.assertEqual(session.recommendation()[2], session.format_text(phrase["text"]))
                session.next()

    def test_call_persisted_once_and_save_can_be_retried(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "missing" / "results.sqlite3"
            call = DemoCall("Согласие", TestResults(path))
            self.assertTrue(call.accept())
            for _ in EXAMPLES["Согласие"]:
                self.assertIsNotNone(call.advance())
            with self.assertRaises(sqlite3.OperationalError):
                call.advance()
            path.parent.mkdir()
            call.finish("Отмена")
            call.save()
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT result FROM demo_calls").fetchall(), [("Согласие",)])


if __name__ == "__main__":
    unittest.main()
