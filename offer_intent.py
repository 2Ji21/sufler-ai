"""Conservative interpretation of replies to the active demo offer."""
import re
from enum import Enum, auto

from match import norm


class Intent(Enum):
    ACCEPT = auto()
    REFUSE = auto()
    DEFER = auto()
    PRICE = auto()
    EXPENSIVE = auto()
    CLARIFY = auto()


APPROVAL = re.compile(
    r"(?:(?:да|хорошо|спасибо)[ ,]+)?(?:я )?"
    r"(?:согласен|согласна|соглашаюсь|подходит|мне подходит|меня устраивает|"
    r"мне все подходит|все подходит|этот (?:тариф|вариант) (?:мне )?подходит|"
    r"давайте подключим|давайте подключаться|подключайте(?: этот тариф)?|"
    r"оформляйте|можно оформлять|беру(?: этот тариф)?|подтверждаю(?: подключение)?)"
    r"(?: спасибо)?"
)
REFUSAL = re.compile(
    r"\b(?:не (?:хочу|надо|нужно|интересно|подходит|устраивает|согласен|согласна|"
    r"буду (?:подключаться|подключать|оформлять))|неинтересно|"
    r"отказываюсь|без подключения|мне это не нужно|мне ничего не надо)\b"
)
DEFER = re.compile(
    r"\b(?:не сейчас|не сегодня|сейчас не (?:могу|готов|готова)|"
    r"не готов(?:а)?|подумаю|надо подумать|мне нужно подумать|"
    r"перезвоните|обсудим позже|вернемся позже|решу позже|в другой раз)\b"
)
PRICE_QUESTION = re.compile(r"\b(?:сколько (?:это )?стоит|скажите цену|какая цена|какая стоимость)\b")
EXPENSE = re.compile(r"\b(?:дорого|дороговато|дорогой|дорогая|дорогие|дешевле)\b")
NEGATED_EXPENSE = re.compile(
    r"\b(?:не|совсем не|вовсе не|не очень|не так уж) (?:слишком )?"
    r"(?:дорого|дороговато|дорогой|дорогая|дорогие)\b|\bнедорого\b|"
    r"\b(?:не надо|не нужно|не хочу) дешевле\b"
)
HESITATION = re.compile(
    r"\b(?:может быть|наверное|кажется|возможно|не уверен(?:а)?|не знаю|"
    r"если|при условии|или|по словам|сказал[аи]?|согласил[а]?сь)\b"
)


def has_price_objection(text):
    return bool(EXPENSE.search(NEGATED_EXPENSE.sub(" ", norm(text))))


def offer_intent(words):
    text = norm(words)
    clauses = [norm(clause) for clause in re.split(r"[,;.!?]+|\bно\b", words.casefold()) if norm(clause)]
    approvals = any(APPROVAL.fullmatch(clause) for clause in clauses)
    refusal = REFUSAL.search(NEGATED_EXPENSE.sub(" ", text)) or "нет" in clauses
    defer = DEFER.search(text)
    uncertain = HESITATION.search(text)
    if re.match(r"^да нет\b", text) or uncertain:
        return Intent.CLARIFY
    if (refusal or defer) and approvals:
        return Intent.CLARIFY
    if "?" not in words and refusal and not defer:
        return Intent.REFUSE
    if "?" not in words and defer and not refusal:
        return Intent.DEFER
    if refusal or defer:
        return Intent.CLARIFY
    if has_price_objection(text):
        return Intent.EXPENSIVE
    if PRICE_QUESTION.search(text):
        return Intent.PRICE
    if "?" not in words and re.fullmatch(r"нет(?: спасибо)?", text):
        return Intent.REFUSE
    if not any(mark in words for mark in ("?", "«", "»", '"')) and (
        text == "да" or APPROVAL.fullmatch(text)
    ):
        return Intent.ACCEPT
    return Intent.CLARIFY
