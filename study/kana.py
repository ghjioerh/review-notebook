import re
from unicodedata import normalize

from django.core.exceptions import ValidationError


READING_SEPARATOR = re.compile(r"[,、;/|\n]+")
HIRAGANA = re.compile(r"[ぁ-ゖゝゞー]+")
HANGUL = re.compile(r"[가-힣ㄱ-ㅎㅏ-ㅣ]")
KATAKANA_TO_HIRAGANA = str.maketrans({chr(code): chr(code - 0x60) for code in range(0x30A1, 0x30F7)})
ABSENT_READING = "없음"
ABSENT_READING_MARKERS = (ABSENT_READING, "-")


def to_hiragana(text):
    return normalize("NFKC", text).translate(KATAKANA_TO_HIRAGANA).strip()


def clean_hiragana(value, *, multiple=False, allow_absent=False):
    text = to_hiragana(value)
    if allow_absent and text in ABSENT_READING_MARKERS:
        return ABSENT_READING
    parts = [part.strip() for part in READING_SEPARATOR.split(text) if part.strip()] if multiple else [text]
    if not parts or not all(HIRAGANA.fullmatch(part) for part in parts):
        if allow_absent:
            raise ValidationError("히라가나로 적어 주세요. 읽기가 없으면 ‘없음’이나 ‘-’를 입력해 주세요.")
        message = "히라가나를 입력하고, 읽기가 여러 개면 쉼표나 새 줄로 구분해 주세요." if multiple else "단어의 발음을 히라가나로 입력해 주세요."
        raise ValidationError(message)
    return ", ".join(dict.fromkeys(parts))


def display_reading(text):
    readings = []
    for part in READING_SEPARATOR.split(to_hiragana(text)):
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


def display_kanji_reading(text):
    if text in ABSENT_READING_MARKERS:
        return ABSENT_READING
    return display_reading(text)
