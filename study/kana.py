import re
from unicodedata import normalize

from django.core.exceptions import ValidationError


READING_SEPARATOR = re.compile(r"[,、;/|\n]+")
KANJI_READING_SEPARATOR = re.compile(r"[,、・;/|\n]+")
HIRAGANA_CHAR = r"[ぁ-ゖゝゞー]"
HIRAGANA = re.compile(rf"{HIRAGANA_CHAR}+")
KANJI_READING_UNIT = rf"(?:{HIRAGANA_CHAR}|\({HIRAGANA_CHAR}+\))"
WORD_READING = re.compile(rf"{KANJI_READING_UNIT}+")
KANJI_READING = re.compile(rf"{KANJI_READING_UNIT}+(?:\.{KANJI_READING_UNIT}+)*")
WIDE_PARENTHESES = str.maketrans("()", "（）")
WITHOUT_PARENTHESES = str.maketrans("", "", "()（）")
HANGUL = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")
KATAKANA_TO_HIRAGANA = str.maketrans({chr(code): chr(code - 0x60) for code in range(0x30A1, 0x30F7)})
ABSENT_READING = "없음"
ABSENT_READING_MARKERS = (ABSENT_READING, "-")


def to_hiragana(text):
    return normalize("NFKC", text).translate(KATAKANA_TO_HIRAGANA).strip()


def clean_hiragana(value):
    text = to_hiragana(value)
    if not WORD_READING.fullmatch(text):
        raise ValidationError("단어의 발음을 히라가나로 적어 주세요. 괄호는 ‘ひら（く）’처럼 짝을 맞춰 주세요.")
    return text.translate(WIDE_PARENTHESES)


def clean_kanji_reading(value):
    text = to_hiragana(value)
    if text in ABSENT_READING_MARKERS:
        return ABSENT_READING
    parts = [part.strip() for part in KANJI_READING_SEPARATOR.split(text) if part.strip()]
    if not parts or not all(KANJI_READING.fullmatch(part) for part in parts):
        raise ValidationError("히라가나로 적어 주세요. 괄호는 ‘ひら（く）’처럼 짝을 맞추고, 읽기가 없으면 ‘없음’이나 ‘-’를 입력해 주세요.")
    return ", ".join(dict.fromkeys(part.translate(WIDE_PARENTHESES) for part in parts))


def display_reading(text, *, keep_kanji_notation=False):
    readings = []
    separator = KANJI_READING_SEPARATOR if keep_kanji_notation else READING_SEPARATOR
    pattern = KANJI_READING if keep_kanji_notation else WORD_READING
    for part in separator.split(to_hiragana(text)):
        part = part.strip()
        if pattern.fullmatch(part):
            readings.append(part.translate(WIDE_PARENTHESES))
            continue
        # Mixed-script entries sometimes put the other notation in parentheses.
        without_parentheses = part.replace("(", "").replace(")", "").strip()
        if HIRAGANA.fullmatch(without_parentheses):
            readings.append(without_parentheses)
            continue
        for option in re.split(r"[()]", part):
            option = option.strip()
            if HIRAGANA.fullmatch(option):
                readings.append(option)
            elif HANGUL.search(option):
                readings.extend(HIRAGANA.findall(option))
    return ", ".join(dict.fromkeys(readings)) or text


def word_reading_key(text):
    return display_reading(text).translate(WITHOUT_PARENTHESES)


def display_kanji_reading(text):
    if text in ABSENT_READING_MARKERS:
        return ABSENT_READING
    return display_reading(text, keep_kanji_notation=True)
