from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import Truncator

from .kana import HANGUL, display_kanji_reading, display_reading


class StudyEntry(models.Model):
    date = models.DateField("학습 날짜", default=timezone.localdate)
    notes = models.TextField("복습 메모", blank=True)
    source_url = models.URLField("출처 링크", blank=True)
    reviewed_at = models.DateTimeField("복습 완료 시각", null=True, blank=True)
    updated_at = models.DateTimeField("마지막 수정", auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-date", "-updated_at", "-pk"]

    def __str__(self):
        return self.heading

    def get_absolute_url(self):
        return reverse("study:detail", kwargs={"section_key": self.section_key, "pk": self.pk})


class PracticeQuestion(StudyEntry):
    title = models.CharField("제목", max_length=120, blank=True)
    prompt = models.TextField("문제")
    my_answer = models.TextField("내 답변", blank=True)

    class Meta(StudyEntry.Meta):
        abstract = True

    @property
    def heading(self):
        return self.title or Truncator(" ".join(self.prompt.split())).chars(75)


class JLPTQuestion(PracticeQuestion):
    class Level(models.TextChoices):
        N5 = "N5", "N5"
        N4 = "N4", "N4"
        N3 = "N3", "N3"
        N2 = "N2", "N2"
        N1 = "N1", "N1"

    class Kind(models.TextChoices):
        LISTENING = "listening", "청해"
        READING = "reading", "독해"
        GRAMMAR = "grammar", "문법"
        VOCABULARY = "vocabulary", "어휘"

    section_key = "jlpt"
    level = models.CharField("급수", max_length=2, choices=Level, default=Level.N5)
    kind = models.CharField("유형", max_length=12, choices=Kind, default=Kind.LISTENING)
    choices_text = models.TextField("선택지", blank=True)
    script = models.TextField("청해 대본 · 한글 발음", blank=True)
    correct_answer = models.TextField("정답", blank=True)
    explanation = models.TextField("해설 · 핵심 문법", blank=True)

    @property
    def subtitle(self):
        return f"{self.level} · {self.get_kind_display()}"


class SpeakingQuestion(PracticeQuestion):
    section_key = "speaking"
    time_limit = models.PositiveSmallIntegerField("권장 답변 시간(초)", default=60, null=True, blank=True)
    feedback = models.TextField("문법·표현 교정", blank=True)
    sample_answer = models.TextField("영어 답변 예시", blank=True)
    improvements = models.TextField("핵심 개선점", blank=True)

    @property
    def subtitle(self):
        return f"{self.time_limit}초 답변" if self.time_limit else "IH 연습"


class WSELesson(StudyEntry):
    class LessonType(models.TextChoices):
        SPEAK_PLUS = "speak_plus", "스픽+"
        EC = "ec", "EC"

    section_key = "wse"
    lesson_type = models.CharField("수업 종류", max_length=10, choices=LessonType)
    topic = models.CharField("수업 주제", max_length=120, blank=True)
    transcript = models.TextField("Whisper 대본", blank=True)
    study_points = models.TextField("공부할 만한 내용", blank=True)
    expressions = models.TextField("기억할 만한 표현", blank=True)
    corrections = models.TextField("내 발화 교정", blank=True)

    @property
    def heading(self):
        return self.topic or f"{self.get_lesson_type_display()} 수업"

    @property
    def subtitle(self):
        return self.get_lesson_type_display() if self.topic else ""


class Broadcast(models.Model):
    class Platform(models.TextChoices):
        TIKTOK = "tiktok", "틱톡"
        YOUTUBE = "youtube", "유튜브"
        SOOP = "soop", "SOOP"
        CHZZK = "chzzk", "치지직"
        OTHER = "other", "기타"

    streamer = models.CharField("스트리머", max_length=140)
    platform = models.CharField("플랫폼", max_length=12, choices=Platform)
    title = models.CharField("방송 제목", max_length=180, blank=True)
    date = models.DateField("방송 날짜", default=timezone.localdate)
    source_url = models.URLField("방송 링크", blank=True)
    transcript = models.TextField("방송 대본", blank=True)
    chat_log = models.TextField("채팅방 기록", blank=True)

    class Meta:
        ordering = ["-date", "-pk"]

    @property
    def heading(self):
        return self.title or f"{self.streamer} 방송"

    def __str__(self):
        return f"{self.date:%Y.%m.%d} · {self.get_platform_display()} · {self.heading}"

    def get_absolute_url(self):
        return reverse("study:broadcasts:detail", kwargs={"pk": self.pk})


class BroadcastStudyNote(models.Model):
    class Kind(models.TextChoices):
        GRAMMAR = "grammar", "문법"
        EXPRESSION = "expression", "표현"
        VOCABULARY = "vocabulary", "어휘"
        MEMO = "memo", "메모"

    class Source(models.TextChoices):
        TRANSCRIPT = "transcript", "대본"
        CHAT = "chat", "채팅"

    broadcast = models.ForeignKey(Broadcast, on_delete=models.CASCADE, related_name="study_notes")
    kind = models.CharField("유형", max_length=12, choices=Kind, default=Kind.GRAMMAR)
    title = models.CharField("학습 항목", max_length=140)
    quote = models.TextField("일본어 원문·예문", blank=True)
    reading = models.CharField("한글 발음", max_length=160, blank=True)
    explanation = models.TextField("뜻·해설")
    source = models.CharField("원문 위치", max_length=12, choices=Source, blank=True)
    timestamp = models.CharField("시각", max_length=40, blank=True)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return self.title


class KanjiWord(StudyEntry):
    section_key = "kanji"
    word = models.CharField("한자 단어", max_length=120)
    reading = models.CharField("히라가나 표기", max_length=160)
    meaning = models.CharField("한국어 뜻", max_length=200)
    example = models.TextField("짧은 예문", blank=True)
    broadcast = models.CharField("방송 이름", max_length=140, blank=True)
    broadcast_records = models.ManyToManyField(Broadcast, verbose_name="연결된 방송 기록", related_name="kanji_words", blank=True)

    class Meta(StudyEntry.Meta):
        constraints = [
            models.UniqueConstraint(fields=("word", "reading", "meaning"), name="unique_kanji_word_reading_meaning")
        ]

    @property
    def heading(self):
        return self.word

    @property
    def subtitle(self):
        return self.broadcast

    @property
    def reading_display(self):
        return display_reading(self.reading)

    @property
    def reading_label(self):
        return "기존 발음" if HANGUL.search(self.reading_display) else "히라가나 표기"


class DailyKanji(models.Model):
    DAILY_GOAL = 5

    date = models.DateField("학습 날짜", default=timezone.localdate)
    character = models.CharField("한자", max_length=1)
    korean_reading = models.CharField("한국어 훈음", max_length=160)
    japanese_on_reading = models.CharField("일본어 음독", max_length=160)
    japanese_reading = models.CharField("일본어 훈독", max_length=160)
    example = models.CharField("예제 단어", max_length=240, blank=True)

    class Meta:
        ordering = ["-date", "pk"]
        indexes = [models.Index(fields=["character"], name="daily_kanji_character_idx")]
        constraints = [
            models.UniqueConstraint(fields=("date", "character"), name="unique_daily_kanji_date_character"),
        ]

    def __str__(self):
        return self.character

    @property
    def on_reading_display(self):
        return display_kanji_reading(self.japanese_on_reading)

    @property
    def kun_reading_display(self):
        return display_kanji_reading(self.japanese_reading)


class DailyKanjiExample(models.Model):
    kanji = models.ForeignKey(DailyKanji, on_delete=models.CASCADE, related_name="examples")
    word = models.CharField("한자 단어", max_length=120)
    reading = models.CharField("히라가나 표기", max_length=160)
    meaning = models.CharField("한국어 뜻", max_length=200)

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return self.word
