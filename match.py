import re


def norm(text):
    return " ".join(re.sub(r"[^a-zа-я0-9\s]", " ", text.lower().replace("ё", "е")).split())


def best_reply(text, replies):
    text = norm(text)
    if len(text) < 3:
        return None, 0
    try:
        from rapidfuzz import fuzz
    except ImportError:
        fuzz = None
    best = None, 0
    for reply in replies:
        for trigger in reply["triggers"]:
            phrase = norm(trigger)
            if f" {phrase} " in f" {text} ":
                score = 100
            elif fuzz and len(text) >= 8 and len(phrase) >= 8:
                score = min(99, max(fuzz.partial_ratio(text, phrase), fuzz.token_set_ratio(text, phrase)))
            else:
                continue
            if score >= 78 and score > best[1]:
                best = reply, round(score)
    return best


def price_for(text, prices):
    text = f" {norm(text)} "
    found = [(region, price) for region, price in prices.items()
             if f" {norm(region)} " in text]
    return found[0] if len(found) == 1 else None
