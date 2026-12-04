from django import forms

from .models import JLPTQuestion, KanjiWord, SpeakingQuestion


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


class KanjiForm(StudyForm):
    class Meta(StudyForm.Meta):
        model = KanjiWord
        fields = ("word", "date", "reading", "meaning", "example", "broadcast", "notes", "source_url")

    def duplicates(self):
        keys = ("word", "reading", "meaning")
        if not all(self.cleaned_data.get(key) for key in keys):
            return KanjiWord.objects.none()
        return KanjiWord.objects.filter(**{key: self.cleaned_data[key] for key in keys}).exclude(pk=self.instance.pk)

    def clean(self):
        cleaned_data = super().clean()
        if self.duplicates().exists():
            self.add_error("word", "같은 단어, 발음, 뜻이 이미 단어장에 있어요.")
        return cleaned_data
