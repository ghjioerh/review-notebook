import re
from dataclasses import dataclass
from random import choice, sample, shuffle
from unicodedata import normalize

from django.core import signing

from .kana import (
    ABSENT_READING_MARKERS, READING_SEPARATOR, display_kanji_reading, display_reading, to_hiragana, word_reading_key,
)
from .models import DailyKanji, DailyKanjiExample, KanjiWord


SOURCES = {"daily": DailyKanji, "broadcast": KanjiWord, "example": DailyKanjiExample}
SCOPES = (("all", "전체"), ("daily", "데일리 한자"), ("broadcast", "단어장"), ("example", "예제 단어"))
PARENTHESES = re.compile(r"\(([^()]*)\)")
QUIZ_SALT = "study.kanji-quiz-options"
ROUND_SALT = "study.kanji-quiz-round-v2"
DEFAULT_QUESTION_COUNT = 5
MAX_QUESTION_COUNT = 100
SOURCE_FIELDS = {
    "daily": {"meaning": "korean_reading", "on_reading": "japanese_on_reading", "reading": "japanese_reading"},
    "broadcast": {"meaning": "meaning", "reading": "reading"},
    "example": {"meaning": "meaning", "reading": "reading"},
}
FALLBACK_OPTIONS = {
    "meaning": ("길", "강가", "시간", "약속", "친구", "여행", "가게", "음식", "창문", "우산", "바다", "계절"),
    "korean_reading": ("물 수", "불 화", "사람 인", "나무 목", "하늘 천", "땅 지", "실 사", "손 수"),
    "on_reading": ("こう", "せい", "しん", "とう", "かい", "けい", "しょう", "りょく", "ぶん", "しゅう"),
    "kun_reading": ("みず", "そら", "ひと", "かわ", "ほし", "つき", "たかい", "はな", "うごく", "おもう"),
    "reading": ("みち", "あした", "おなじ", "とざん", "じかん", "ふね", "おおきい", "まど", "ほんとう", "ちかく"),
    "hangul_reading": ("미치", "아시타", "오나지", "토잔", "지칸", "후네", "오오키이", "마도", "혼토오", "치카쿠"),
}


@dataclass(frozen=True)
class Card:
    key: str
    source: str
    prompt: str
    meaning: str
    reading: str
    example: str
    on_reading: str = ""

    @property
    def reading_label(self):
        return {"daily": "일본어 훈독", "example": "히라가나 발음"}.get(self.source, "일본어 발음")


@dataclass(frozen=True)
class QuizRound:
    scope: str
    keys: list[str]
    index: int = 0

    @property
    def current(self):
        return self.keys[self.index]

    @property
    def number(self):
        return self.index + 1

    @property
    def total(self):
        return len(self.keys)

    def token(self, *, advance=False):
        return signing.dumps(
            {"scope": self.scope, "keys": self.keys, "index": self.index + int(advance)},
            salt=ROUND_SALT, compress=True,
        )


def quiz_scope(value):
    return value if value in SOURCES else "all"


def question_count(value):
    try:
        count = int(value)
    except ValueError:
        return None
    return count if count > 0 else None


def restore_round(token):
    try:
        return QuizRound(**signing.loads(token, salt=ROUND_SALT))
    except signing.BadSignature:
        return None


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
    if isinstance(entry, DailyKanjiExample):
        return Card(key, source, entry.word, meaning=entry.meaning, reading=entry.reading, example="")
    return None


def start_round(scope, count):
    keys_by_prompt = {}
    for source, model in SOURCES.items():
        if scope not in {"all", source}:
            continue
        fields = ("character",) if source == "daily" else ("word", "reading")
        for pk, prompt, *readings in model.objects.values_list("pk", *fields).iterator():
            spelling = normalize("NFKC", prompt).strip()
            if not spelling:
                continue
            variants = keys_by_prompt.setdefault(spelling, {})
            if None in variants:
                continue  # The daily kanji record takes precedence over words with the same spelling.
            reading = word_reading_key(readings[0]) if readings else None
            variants.setdefault(reading, f"{source}:{pk}")
    if not keys_by_prompt:
        return None
    groups = sample(list(keys_by_prompt.values()), min(count, len(keys_by_prompt), MAX_QUESTION_COUNT))
    return QuizRound(scope, [choice(tuple(variants.values())) for variants in groups])


def normalized_answer(text):
    text = to_hiragana(text).casefold()
    return "".join(text.split()).strip(".!?。！？")


def acceptable_answers(text, *, accept_parentheses=False, accept_korean_meaning=False):
    variants = set()
    for phrase in READING_SEPARATOR.split(normalize("NFKC", text)):
        variants.add(phrase)
        if accept_parentheses:
            variants.update(PARENTHESES.findall(phrase))
            variants.add(PARENTHESES.sub("", phrase))
            variants.add(phrase.replace("(", "").replace(")", "").replace(".", ""))
        if accept_korean_meaning:
            # A saved Korean meaning-and-sound pair such as '큰 대' can be answered with '큰'.
            pair = re.fullmatch(r"(.+)\s+[가-힣]", phrase.strip())
            if pair:
                variants.add(pair[1])
    return {answer for phrase in variants if (answer := normalized_answer(phrase))}


def answer_fields(card):
    if card is None:
        return []
    fields = [("meaning", "한국어 뜻", card.meaning)] if card.meaning else []
    absent = ("", *ABSENT_READING_MARKERS)
    if card.source != "daily" or card.reading not in absent:
        fields.append(("reading", card.reading_label, card.reading))
    if card.on_reading not in absent:
        fields.append(("on_reading", "일본어 음독", card.on_reading))
    return fields


def displayed_answer(card, field, value):
    if field == "meaning":
        return value
    if card.source == "daily":
        return display_kanji_reading(value)
    return display_reading(value)


def question_options(card):
    model = SOURCES[card.source]
    daily = card.source == "daily"
    same_spelling_words = [] if daily else [
        word for source in (KanjiWord, DailyKanjiExample)
        for word in source.objects.filter(word=card.prompt).values("meaning", "reading")
    ]
    options = {}
    for field, _, expected in answer_fields(card):
        expected_display = displayed_answer(card, field, expected)
        matching = {"accept_parentheses": field != "meaning", "accept_korean_meaning": daily and field == "meaning"}
        seen = acceptable_answers(expected, **matching) | acceptable_answers(expected_display, **matching)
        for word in same_spelling_words:
            seen.update(acceptable_answers(displayed_answer(card, field, word[field]), **matching))
        labels = [expected_display]
        column = SOURCE_FIELDS[card.source][field]
        prompt_column = "character" if daily else "word"
        excluded = ("", *ABSENT_READING_MARKERS) if daily and field != "meaning" else ("",)
        candidates = (
            model.objects.exclude(**{prompt_column: card.prompt}).exclude(**{f"{column}__in": excluded})
            .order_by("?").values_list(column, flat=True)[:24]
        )
        fallback_kind = {"korean_reading": "korean_reading", "japanese_reading": "kun_reading"}
        fallback_key = fallback_kind.get(column, field)
        if fallback_key in {"reading", "kun_reading", "on_reading"} and re.fullmatch(r"[가-힣 ,;/]+", expected_display):
            fallback_key = "hangul_reading"
        fallback = FALLBACK_OPTIONS[fallback_key]
        for candidate in [*candidates, *sample(fallback, k=len(fallback))]:
            label = displayed_answer(card, field, candidate)
            variants = acceptable_answers(label, **matching)
            if not variants or seen.intersection(variants):
                continue
            labels.append(label)
            seen.update(variants)
            if len(labels) == 4:
                break
        shuffle(labels)
        options[field] = labels
    return options


def sign_options(card, options):
    return signing.dumps({"key": card.key, "options": options}, salt=QUIZ_SALT, compress=True)


def load_options(card, token):
    try:
        signed = signing.loads(token, salt=QUIZ_SALT)
    except signing.BadSignature:
        return None
    if signed["key"] != card.key:
        return None
    options = signed["options"]
    fields = answer_fields(card)
    if set(options) != {field for field, _, _ in fields}:
        return None
    if not all(displayed_answer(card, field, expected) in options[field] for field, _, expected in fields):
        return None
    return options


def grade(card, values):
    return [
        {
            "label": label, "answer": answer, "expected": expected,
            "correct": answer == expected if answer else None,
        }
        for field, label, raw in answer_fields(card)
        for expected, answer in [(displayed_answer(card, field, raw), values.get(field, ""))]
    ]
