from collections import Counter

from match import best_reply, price_for
from offer_intent import has_price_objection
from scenarios import REPLIES, STAGES, TARIFFS


class Session:
    def __init__(self):
        self.name = "Сотрудник"
        self.reset()

    def reset(self):
        self.hits = Counter()
        self.tariff = "plus"
        self.region = None
        self.heard = ""
        self.goto(0)

    def goto(self, stage):
        self.stage, self.step, self.reply, self.reply_step, self.reference = stage, 0, None, 0, None

    def back(self):
        self.reply = self.reference = None

    def next(self):
        if self.reference:
            self.back()
        elif self.reply:
            if self.reply_step + 1 < len(REPLIES[self.reply]["steps"]):
                self.reply_step += 1
            else:
                self.back()
        elif self.step + 1 < len(STAGES[self.stage][2]):
            self.step += 1
        elif self.stage < 3:
            self.goto(self.stage + 1)

    def prev(self):
        if self.reference or (self.reply and not self.reply_step):
            self.back()
        elif self.reply:
            self.reply_step -= 1
        elif self.step:
            self.step -= 1
        elif 0 < self.stage <= 3:
            self.stage -= 1
            self.step = len(STAGES[self.stage][2]) - 1

    def open_reply(self, key):
        self.hits[key] += 1
        if key == "expensive" and self.tariff == "plus":
            self.select_tariff("base")
            self.goto(2)
            return f"Можно рассмотреть более доступный вариант «{TARIFFS['base']['title']}»."
        self.reply, self.reply_step, self.reference = key, 0, None
        return ""

    def update_region(self, text):
        found = price_for(text, TARIFFS[self.tariff]["prices"])
        if found:
            self.region = found[0]
        return found

    def select_tariff(self, key):
        self.tariff = key
        self.update_region(self.heard)

    @property
    def price(self):
        if self.region:
            return f"{self.region} · {TARIFFS[self.tariff]['prices'][self.region]} б./мес."
        return ""

    def apply_heard(self, text):
        self.heard = text
        found = self.update_region(text)
        candidates = [reply for key, reply in REPLIES.items()
                      if key != "expensive" or has_price_objection(text)]
        match, score = best_reply(text, candidates)
        if match:
            result = self.open_reply(next(key for key, reply in REPLIES.items() if match is reply))
            return result or f"Подсказка: {match['title']} ({score}/100)"
        if found and self.stage == 1:
            self.goto(2)
            return "Город найден в учебном справочнике."
        if self.stage == 1:
            return "Город не подтверждён. Уточните его или выберите «Другой регион»."
        return "Совпадений нет. Текущий этап сохранён."

    def format_text(self, text):
        tariff = TARIFFS[self.tariff]
        return text.format(name=self.name.strip() or "Сотрудник", tariff=tariff["title"],
                           charge=tariff["charge"], data=tariff["data"], minutes=tariff["minutes"])

    def recommendation(self):
        if self.reference:
            title, lines = self.reference
            return title, "", self.format_text("\n\n".join(f"• {line}" for line in lines))
        if self.reply:
            reply = REPLIES[self.reply]
            detail = f"{self.reply_step + 1} из {len(reply['steps'])}"
            if reply["variants"]:
                detail += " · альтернативные формулировки"
            if self.hits[self.reply] > 1:
                detail += f" · повтор темы №{self.hits[self.reply]}"
            return reply["title"], detail, self.format_text(reply["steps"][self.reply_step])
        _, title, steps = STAGES[self.stage]
        entry = steps[self.step]
        return title, entry["label"], self.format_text(entry["text"])
