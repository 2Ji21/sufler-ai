"""Deterministic rules for fictional demonstration calls."""
from offer_intent import Intent, offer_intent
from scenarios import CITIES, SERVICE, TARIFFS
from session import Session


EXAMPLES = {
    "Согласие": (f"Я из города {CITIES[0]}.", "Получается дорого. Сколько стоит вариант попроще?", "Да, подходит."),
    "Отказ": (CITIES[1], "Спасибо, мне не интересно."),
    "Переспрос": ("", CITIES[2], "Я подумаю и решу позже."),
    "Тишина": ("", ""),
}


class Dialogue:
    def __init__(self):
        self.session = Session()
        self.stage = "region"
        self.repeated = False
        self.result = None

    def opening(self):
        return f"Добрый день! На связи учебный сервис «{SERVICE}». Какой город из каталога проверить?"

    def hear(self, words):
        if self.result:
            raise RuntimeError("Учебный диалог уже завершён.")
        intent = offer_intent(words)
        if intent is Intent.REFUSE:
            return self.finish("Отказ", "Принято. Спасибо, что ответили на учебный звонок.")
        if self.stage == "region":
            if not self.session.update_region(words):
                return self.repeat()
            self.stage, self.repeated = "offer", False
            tariff = TARIFFS[self.session.tariff]
            return (f"Посмотрите пакет «{tariff['title']}». В учебном примере это {tariff['minutes']} минут "
                    f"и {tariff['data']} гигабайт. {self.price()} Вам подходит?")
        if intent is Intent.DEFER:
            return self.finish("Нужно решение", "Отмечу в пробной карточке, что решение будет позже.")

        if intent is Intent.EXPENSIVE:
            self.session.select_tariff("base")
            self.repeated = False
            return f"Есть вариант с меньшим пакетом, «{TARIFFS['base']['title']}». {self.price()} Подходит?"
        if intent is Intent.PRICE:
            self.repeated = False
            return f"{self.price()} Подходит?"
        if intent is Intent.ACCEPT:
            return self.finish("Согласие", "Спасибо! Отмечаю ваш выбор в пробной карточке «Листка».")
        return self.repeat()

    def price(self):
        price = TARIFFS[self.session.tariff]["prices"][self.session.region]
        return f"Стоимость за учебный месяц в баллах: {price}."

    def repeat(self):
        if self.repeated:
            return self.finish("Требуется оператор", "Не удалось разобрать ответ. В пробной карточке отмечу, что нужна помощь оператора.")
        self.repeated = True
        if self.stage == "offer":
            return "Уточните, пожалуйста: вы соглашаетесь на учебное предложение, отказываетесь или хотите решить позже?"
        return "Не получилось разобрать реплику. Можете сказать ещё раз?"

    def finish(self, result, reply):
        self.result = result
        return reply
