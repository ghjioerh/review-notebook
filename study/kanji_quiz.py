import re
from dataclasses import dataclass
from random import choice
from unicodedata import normalize

from .models import DailyKanji, KanjiWord


SOURCES = {"daily": DailyKanji, "broadcast": KanjiWord}
SCOPES = (("all", "전체"), ("daily", "데일리 한자"), ("broadcast", "방송 한자 단어"))
ANSWER_SEPARATOR = re.compile(r"[,、;/|\n]+")
PARENTHESES = re.compile(r"\(([^()]*)\)")
KATAKANA_TO_HIRAGANA = str.maketrans({chr(code): chr(code - 0x60) for code in range(0x30A1, 0x30F7)})


@dataclass(frozen=True)
class Card:
    key: str
    source: str
    prompt: str
    meaning: str
    reading: str
    example: str
    on_reading: str = ""


def quiz_scope(value):
    return value if value in SOURCES else "all"


def get_card(key, scope):
    source, _, pk = key.partition(":")
    if source not in SOURCES or scope not in {"all", source}:
        return None
    if not re.fullmatch(r"[1-9][0-9]{0,18}", pk):
        return None
    entry = SOURCES[source].objects.filter(pk=int(pk)).first()
    if isinstance(entry, DailyKanji):
        return Card(
            key, source, entry.character, entry.korean_reading, entry.japanese_reading, entry.example,
            on_reading=entry.japanese_on_reading,
        )
    if isinstance(entry, KanjiWord):
        return Card(key, source, entry.word, entry.meaning, entry.reading, entry.example)
    return None


def choose_card(scope, previous):
    keys = [
        f"{source}:{pk}"
        for source, model in SOURCES.items() if scope in {"all", source}
        for pk in model.objects.order_by().values_list("pk", flat=True)
    ]
    if len(keys) > 1 and previous in keys:
        keys.remove(previous)
    while keys:
        key = choice(keys)
        card = get_card(key, scope)
        if card is not None:
            return card
        keys.remove(key)
    return None


def normalized_answer(text):
    text = normalize("NFKC", text).casefold().translate(KATAKANA_TO_HIRAGANA)
    return "".join(text.split()).strip(".!?。！？")


def acceptable_answers(text, *, accept_parentheses=False, accept_korean_meaning=False):
    variants = set()
    for phrase in ANSWER_SEPARATOR.split(normalize("NFKC", text)):
        variants.add(phrase)
        if accept_parentheses:
            variants.update(PARENTHESES.findall(phrase))
            variants.add(PARENTHESES.sub("", phrase))
        if accept_korean_meaning:
            # A saved Korean meaning-and-sound pair such as '큰 대' can be answered with '큰'.
            pair = re.fullmatch(r"(.+)\s+[가-힣]", phrase.strip())
            if pair:
                variants.add(pair[1])
    return {answer for phrase in variants if (answer := normalized_answer(phrase))}


def grade(card, values):
    daily = card.source == "daily"
    fields = [("meaning", "한국어 뜻", card.meaning)]
    if card.on_reading:
        fields.append(("on_reading", "일본어 음독", card.on_reading))
    fields.append(("reading", "일본어 훈독" if daily else "일본어 발음", card.reading))
    results = []
    for key, label, expected in fields:
        answer = values.get(key, "")
        variants = acceptable_answers(
            expected, accept_parentheses=(key != "meaning"), accept_korean_meaning=(daily and key == "meaning"),
        )
        results.append({
            "label": label, "answer": answer, "expected": expected,
            "correct": normalized_answer(answer) in variants if answer else None,
        })
    return results
