from django import forms

from .kana import clean_hiragana
from .models import Broadcast, BroadcastStudyNote, JLPTQuestion, KanjiWord, SpeakingQuestion, WSELesson


WORD_INPUT_FIELDS = ("word", "reading", "meaning")
DUPLICATE_WORD_MESSAGE = "이 표기의 단어가 이미 단어장에 있어요. 기존 기록을 수정해 주세요."


class StudyForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field.widget, forms.Textarea):
                field.widget.attrs["rows"] = 3

    class Meta:
        widgets = {"date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})}


class JLPTForm(StudyForm):
    class Meta(StudyForm.Meta):
        model = JLPTQuestion
        fields = (
            "title", "date", "level", "kind", "prompt", "choices_text", "my_answer", "correct_answer",
            "explanation", "script", "notes", "source_url",
        )
        help_texts = {"choices_text": "선택지가 문제에 포함되어 있으면 비워 두어도 됩니다."}


class SpeakingForm(StudyForm):
    time_limit = forms.IntegerField(label="권장 답변 시간(초)", min_value=1, max_value=600, initial=60, required=False)

    class Meta(StudyForm.Meta):
        model = SpeakingQuestion
        fields = (
            "title", "date", "time_limit", "prompt", "my_answer", "feedback", "sample_answer",
            "improvements", "notes", "source_url",
        )


class WSELessonForm(StudyForm):
    transcript = forms.CharField(label="Whisper 대본", strip=False, required=False, widget=forms.Textarea)

    class Meta(StudyForm.Meta):
        model = WSELesson
        fields = ("lesson_type", "date", "topic", "transcript", "study_points", "expressions", "corrections")
        labels = {"date": "수업 날짜"}
        widgets = {
            **StudyForm.Meta.widgets,
            "topic": forms.TextInput(attrs={"placeholder": "예: Giving advice at work"}),
            "corrections": forms.Textarea(attrs={"placeholder": "내가 말한 문장\n추천 표현\n교정 이유"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["transcript"].widget.attrs.update(rows=12, placeholder="Whisper로 받아쓴 수업 대본을 붙여 넣으세요.")


class KanjiForm(StudyForm):
    core_fields = WORD_INPUT_FIELDS

    class Meta(StudyForm.Meta):
        model = KanjiWord
        fields = (*WORD_INPUT_FIELDS, "date", "example", "broadcast", "broadcast_records", "notes", "source_url")
        labels = {"word": "일본어 단어"}
        widgets = {
            **StudyForm.Meta.widgets,
            "word": forms.TextInput(attrs={"placeholder": "機会", "lang": "ja"}),
            "meaning": forms.TextInput(attrs={"placeholder": "기회"}),
            "reading": forms.TextInput(attrs={"placeholder": "きかい", "lang": "ja"}),
        }
        help_texts = {
            "word": "한자, 히라가나, 가타카나 표기를 그대로 입력하세요.",
            "broadcast_records": "같은 단어를 여러 방송에 연결하려면 Ctrl(Windows) 또는 Command(Mac)를 누르고 선택하세요.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["broadcast_records"].queryset = Broadcast.objects.defer("transcript", "chat_log")
        self.fields["date"].required = False
        if self.instance.pk and not self.is_bound:
            self.initial["reading"] = self.instance.reading_display

    def clean_date(self):
        return self.cleaned_data["date"] or self.instance.date

    def clean_reading(self):
        reading = self.cleaned_data["reading"]
        try:
            return clean_hiragana(reading)
        except forms.ValidationError:
            if self.instance.pk and reading == self.instance.reading:
                return reading
            raise

    def duplicates(self):
        word = self.cleaned_data.get("word")
        if not word:
            return KanjiWord.objects.none()
        matches = KanjiWord.objects.filter(word=word)
        if self.instance.pk and word == self.initial["word"]:
            # Older records with the same spelling can still retain distinct readings or meanings.
            return matches.filter(
                reading=self.cleaned_data.get("reading"), meaning=self.cleaned_data.get("meaning"),
            ).exclude(pk=self.instance.pk)
        return matches

    def clean(self):
        cleaned_data = super().clean()
        if self.duplicates().exists():
            self.add_error("word", DUPLICATE_WORD_MESSAGE)
        return cleaned_data


class PlatformSelect(forms.Select):
    template_name = "study/broadcast/platform_select.html"


class BroadcastForm(StudyForm):
    transcript = forms.CharField(label="방송 대본", strip=False, required=False, widget=forms.Textarea)
    chat_log = forms.CharField(label="채팅방 기록", strip=False, required=False, widget=forms.Textarea)

    class Meta(StudyForm.Meta):
        model = Broadcast
        fields = ("streamer", "platform", "date", "title", "source_url", "transcript", "chat_log")
        widgets = {**StudyForm.Meta.widgets, "platform": PlatformSelect}
        help_texts = {"source_url": "다시보기나 원본 방송 링크를 붙여 넣을 수 있어요."}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["platform"].choices = [("", "플랫폼 선택"), *Broadcast.Platform.choices]
        self.fields["transcript"].widget.attrs.update(rows=12, placeholder="Whisper로 받아쓴 대본을 붙여 넣으세요.")
        self.fields["chat_log"].widget.attrs.update(rows=12, placeholder="추출한 채팅방 기록을 붙여 넣으세요.")


class BroadcastNoteForm(StudyForm):
    class Meta:
        model = BroadcastStudyNote
        fields = ("kind", "title", "quote", "reading", "explanation", "source", "timestamp")
        help_texts = {"timestamp": "예를 들어 00:12:30 또는 23시 51분 23초로 적을 수 있어요."}
