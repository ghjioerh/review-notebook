from unicodedata import name, normalize

from django import forms
from django.utils import timezone

from .models import DailyKanji


class StudyDateForm(forms.Form):
    date = forms.DateField(
        label="학습 날짜", initial=timezone.localdate,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )


class DailyKanjiForm(forms.ModelForm):
    class Meta:
        model = DailyKanji
        fields = ("character", "korean_reading", "japanese_on_reading", "japanese_reading", "example")
        widgets = {
            "character": forms.TextInput(attrs={"placeholder": "山", "lang": "ja"}),
            "korean_reading": forms.TextInput(attrs={"placeholder": "뫼 산"}),
            "japanese_on_reading": forms.TextInput(attrs={"placeholder": "さん, 산"}),
            "japanese_reading": forms.TextInput(attrs={"placeholder": "やま, 야마"}),
            "example": forms.TextInput(attrs={"placeholder": "山道 (야마미치) · 산길"}),
        }
        help_texts = {
            "korean_reading": "허용할 뜻을 추가하려면 쉼표로 나눠 적으세요.",
            "japanese_on_reading": "예를 들어 さん, 산을 함께 저장하면 두 표기 모두 채점에 사용돼요.",
            "japanese_reading": "예를 들어 やま, 야마를 함께 저장하면 두 표기 모두 채점에 사용돼요.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The form validates Unicode code points, while HTML maxlength counts UTF-16 units.
        self.fields["character"].widget.attrs.pop("maxlength", None)

    def clean_character(self):
        character = normalize("NFKC", self.cleaned_data["character"])
        if character == "〇" or (len(character) == 1 and name(character, "").startswith("CJK UNIFIED IDEOGRAPH-")):
            return character
        raise forms.ValidationError("山처럼 한자 한 글자를 입력해 주세요.")


class DailyKanjiEditForm(DailyKanjiForm):
    class Meta(DailyKanjiForm.Meta):
        fields = ("date", *DailyKanjiForm.Meta.fields)
        widgets = {**DailyKanjiForm.Meta.widgets, "date": StudyDateForm.base_fields["date"].widget}


class DailyKanjiBatch(forms.BaseFormSet):
    def clean(self):
        super().clean()
        if any(self.errors):
            return
        forms_with_entries = [form for form in self.forms if form.cleaned_data]
        if not forms_with_entries:
            raise forms.ValidationError("한자를 한 개 이상 입력해 주세요.")
        seen = set()
        for form in forms_with_entries:
            character = form.cleaned_data["character"]
            if character in seen:
                form.add_error("character", "이 입력 화면에서 이미 작성한 한자예요.")
            seen.add(character)


DailyKanjiFormSet = forms.formset_factory(
    DailyKanjiForm, formset=DailyKanjiBatch, extra=DailyKanji.DAILY_GOAL,
    max_num=DailyKanji.DAILY_GOAL, absolute_max=DailyKanji.DAILY_GOAL, validate_max=True,
)


class QuizAnswerForm(forms.Form):
    meaning = forms.CharField(label="한국어 뜻", max_length=240, required=False)
    on_reading = forms.CharField(label="일본어 음독", max_length=240, required=False)
    reading = forms.CharField(label="일본어 발음", max_length=240, required=False)

    def __init__(self, *args, card, **kwargs):
        super().__init__(*args, **kwargs)
        if card is None or not card.on_reading:
            self.fields.pop("on_reading")
        if card is not None and card.source == "daily":
            self.fields["reading"].label = "일본어 훈독"

    def clean(self):
        cleaned_data = super().clean()
        if not self.errors and not any(cleaned_data.values()):
            raise forms.ValidationError("답변을 하나 이상 입력해 주세요.")
        return cleaned_data
