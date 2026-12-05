from unicodedata import name, normalize

from django import forms
from django.utils import timezone

from .forms import WORD_INPUT_FIELDS
from .kana import clean_hiragana
from .kanji_quiz import answer_fields
from .models import DailyKanji, DailyKanjiExample


DUPLICATE_CHARACTER_MESSAGE = "이미 기록한 한자예요. 기존 기록을 수정해 주세요."


class StudyDateForm(forms.Form):
    date = forms.DateField(
        label="학습 날짜", initial=timezone.localdate,
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )


class DailyKanjiForm(forms.ModelForm):
    class Meta:
        model = DailyKanji
        fields = ("character", "korean_reading", "japanese_reading", "japanese_on_reading")
        widgets = {
            "character": forms.TextInput(attrs={"placeholder": "山", "lang": "ja"}),
            "korean_reading": forms.TextInput(attrs={"placeholder": "뫼 산"}),
            "japanese_on_reading": forms.TextInput(attrs={"placeholder": "さん", "lang": "ja"}),
            "japanese_reading": forms.TextInput(attrs={"placeholder": "やま", "lang": "ja"}),
        }
        help_texts = {
            "korean_reading": "허용할 뜻을 추가하려면 쉼표로 나눠 적으세요.",
            "japanese_on_reading": "음독이 여러 개면 쉼표로 구분해 주세요.",
            "japanese_reading": "훈독이 여러 개면 쉼표로 구분해 주세요.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The form validates Unicode code points, while HTML maxlength counts UTF-16 units.
        self.fields["character"].widget.attrs.pop("maxlength", None)
        for field_name in ("japanese_on_reading", "japanese_reading"):
            self.fields[field_name].widget.template_name = "study/daily_kanji/reading_widget.html"
        if self.instance.pk and not self.is_bound:
            self.initial.update(
                japanese_on_reading=self.instance.on_reading_display,
                japanese_reading=self.instance.kun_reading_display,
            )

    def clean_character(self):
        character = normalize("NFKC", self.cleaned_data["character"])
        if character == "ニ":
            raise forms.ValidationError("‘ニ’는 가타카나예요. 숫자 2의 한자인 ‘二’를 입력해 주세요.")
        if character == "〇" or (len(character) == 1 and name(character, "").startswith("CJK UNIFIED IDEOGRAPH-")):
            return character
        raise forms.ValidationError("山처럼 한자 한 글자를 입력해 주세요.")

    def clean_japanese_on_reading(self):
        return clean_hiragana(self.cleaned_data["japanese_on_reading"], multiple=True, allow_absent=True)

    def clean_japanese_reading(self):
        return clean_hiragana(self.cleaned_data["japanese_reading"], multiple=True, allow_absent=True)


class DailyKanjiEditForm(DailyKanjiForm):
    class Meta(DailyKanjiForm.Meta):
        fields = ("date", *DailyKanjiForm.Meta.fields)
        widgets = {**DailyKanjiForm.Meta.widgets, "date": StudyDateForm.base_fields["date"].widget}


class DailyKanjiSingleForm(DailyKanjiEditForm):
    class Meta(DailyKanjiEditForm.Meta):
        widgets = {
            **DailyKanjiEditForm.Meta.widgets,
            "japanese_on_reading": forms.Textarea(attrs={"rows": 3, "lang": "ja", "placeholder": "せい\nしょう"}),
            "japanese_reading": forms.Textarea(attrs={"rows": 3, "lang": "ja", "placeholder": "いきる\nうまれる"}),
        }
        help_texts = {
            **DailyKanjiForm.Meta.help_texts,
            "japanese_on_reading": "여러 음독은 한 줄에 하나씩 적으세요. 음독이 없으면 입력칸의 화살표에서 ‘없음’을 고르세요.",
            "japanese_reading": "여러 훈독은 한 줄에 하나씩 적으세요. 훈독이 없으면 입력칸의 화살표에서 ‘없음’을 고르세요.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and not self.is_bound:
            for name in ("japanese_on_reading", "japanese_reading"):
                self.initial[name] = self.initial[name].replace(", ", "\n")

    def character_exists(self):
        character = self.cleaned_data.get("character")
        if not character or character == self.initial.get("character"):
            return False
        return DailyKanji.objects.filter(character=character).exists()

    def clean(self):
        cleaned_data = super().clean()
        if self.character_exists():
            self.add_error("character", DUPLICATE_CHARACTER_MESSAGE)
        return cleaned_data


class DailyKanjiExampleForm(forms.ModelForm):
    class Meta:
        model = DailyKanjiExample
        fields = WORD_INPUT_FIELDS
        labels = {"word": "일본어 단어"}
        widgets = {
            "word": forms.TextInput(attrs={"placeholder": "山道", "lang": "ja"}),
            "reading": forms.TextInput(attrs={"placeholder": "やまみち", "lang": "ja"}),
            "meaning": forms.TextInput(attrs={"placeholder": "산길"}),
        }

    def clean_reading(self):
        return clean_hiragana(self.cleaned_data["reading"])


DailyKanjiExampleFormSet = forms.formset_factory(
    DailyKanjiExampleForm, extra=1, max_num=200, absolute_max=200, validate_max=True,
)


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
    max_num=200, absolute_max=200, validate_max=True,
)


class QuizAnswerForm(forms.Form):
    def __init__(self, *args, card, options, **kwargs):
        super().__init__(*args, **kwargs)
        for field, label, _ in answer_fields(card):
            self.fields[field] = forms.ChoiceField(
                label=label, required=False, widget=forms.RadioSelect,
                choices=[(answer, answer) for answer in options[field]],
            )

    def clean(self):
        cleaned_data = super().clean()
        if not self.errors and not any(cleaned_data.values()):
            raise forms.ValidationError("보기를 하나 이상 골라 주세요.")
        return cleaned_data
