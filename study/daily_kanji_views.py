from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from .daily_kanji_forms import (
    DUPLICATE_CHARACTER_MESSAGE, DailyKanjiExampleForm, DailyKanjiExampleFormSet, DailyKanjiFormSet,
    DailyKanjiSingleForm, QuizAnswerForm, StudyDateForm,
)
from .kanji_quiz import (
    DEFAULT_QUESTION_COUNT, MAX_QUESTION_COUNT, SCOPES, get_card, grade, load_options, question_count,
    question_options, quiz_scope, restore_round, sign_options, start_round,
)
from .kana import word_reading_key
from .models import DailyKanji, DailyKanjiExample, KanjiWord


@require_GET
def entries(request):
    today = timezone.localdate()
    date_form = StudyDateForm(request.GET if request.GET.get("date") else None, initial={"date": None})
    date = date_form.cleaned_data["date"] if date_form.is_valid() else None
    records = DailyKanji.objects.all()
    query = request.GET.get("q", "").strip()[:120]
    if date is not None:
        records = records.filter(date=date)
    if query:
        records = records.filter(
            Q(character__icontains=query) | Q(korean_reading__icontains=query)
            | Q(japanese_on_reading__icontains=query) | Q(japanese_reading__icontains=query)
            | Q(example__icontains=query) | Q(examples__word__icontains=query)
            | Q(examples__reading__icontains=query) | Q(examples__meaning__icontains=query),
        ).distinct()
    return render(request, "study/daily_kanji/list.html", {
        "date_form": date_form, "selected_date": date,
        "query": query,
        "page": Paginator(records, 20).get_page(request.GET.get("page")),
        "today": today, "today_count": DailyKanji.objects.filter(date=today).count(),
        "goal": DailyKanji.DAILY_GOAL,
    })


@require_GET
def detail(request, pk):
    entry = get_object_or_404(DailyKanji, pk=pk)
    return render(request, "study/daily_kanji/detail.html", {"entry": entry})


def mark_existing_characters(filled_forms):
    characters = [form.cleaned_data["character"] for form in filled_forms]
    existing = set(DailyKanji.objects.filter(character__in=characters).values_list("character", flat=True))
    for form in filled_forms:
        if form.cleaned_data["character"] in existing:
            form.add_error("character", DUPLICATE_CHARACTER_MESSAGE)
    return bool(existing)


@require_http_methods(["GET", "POST"])
def create(request):
    data = request.POST if request.method == "POST" else None
    date_form = StudyDateForm(data, initial={"date": request.GET.get("date") or timezone.localdate()})
    formset = DailyKanjiFormSet(data)
    date_valid = date_form.is_valid()
    entries_valid = formset.is_valid()
    if request.method == "POST" and date_valid and entries_valid:
        date = date_form.cleaned_data["date"]
        filled_forms = [form for form in formset if form.cleaned_data]
        if not mark_existing_characters(filled_forms):
            records = [DailyKanji(date=date, **form.cleaned_data) for form in filled_forms]
            try:
                DailyKanji.objects.bulk_create(records)
            except IntegrityError:
                if not mark_existing_characters(filled_forms):
                    raise
            else:
                messages.success(request, f"한자 {len(records)}개를 저장했어요.")
                return redirect(f"{reverse('study:daily_kanji:list')}?date={date.isoformat()}")
    return render(request, "study/daily_kanji/create.html", {
        "date_form": date_form, "formset": formset,
    })


def add_example_words_to_wordbook(examples, date):
    by_word_and_reading = {}
    for example in examples:
        by_word_and_reading.setdefault((example.word, word_reading_key(example.reading)), example)
    if not by_word_and_reading:
        return
    spellings = {word for word, _ in by_word_and_reading}
    existing = {
        (word, word_reading_key(reading))
        for word, reading in KanjiWord.objects.filter(word__in=spellings).values_list("word", "reading")
    }
    KanjiWord.objects.bulk_create([
        KanjiWord(word=word, reading=example.reading, meaning=example.meaning, date=date)
        for (word, reading), example in by_word_and_reading.items() if (word, reading) not in existing
    ])


@require_http_methods(["GET", "POST"])
def create_one(request):
    data = request.POST if request.method == "POST" else None
    form = DailyKanjiSingleForm(data, initial={"date": request.GET.get("date") or timezone.localdate()})
    examples = DailyKanjiExampleFormSet(data, prefix="examples")
    if request.method == "POST":
        entry_valid = form.is_valid()
        examples_valid = examples.is_valid()
        if entry_valid and examples_valid:
            try:
                with transaction.atomic():
                    entry = form.save()
                    saved_examples = DailyKanjiExample.objects.bulk_create([
                        DailyKanjiExample(kanji=entry, **example.cleaned_data)
                        for example in examples if example.cleaned_data
                    ])
                    add_example_words_to_wordbook(saved_examples, entry.date)
            except IntegrityError:
                if not form.character_exists():
                    raise
                form.add_error("character", DUPLICATE_CHARACTER_MESSAGE)
            else:
                messages.success(request, "한자 기록을 저장했어요.")
                return redirect("study:daily_kanji:detail", pk=entry.pk)
    return render(request, "study/daily_kanji/create_one.html", {"form": form, "example_forms": examples})


@require_http_methods(["GET", "POST"])
def edit(request, pk):
    entry = get_object_or_404(DailyKanji, pk=pk)
    form = DailyKanjiSingleForm(request.POST if request.method == "POST" else None, instance=entry)
    if request.method == "POST" and form.is_valid():
        try:
            form.save()
        except IntegrityError:
            duplicate = DailyKanji.objects.filter(date=entry.date, character=entry.character).exclude(pk=pk)
            if not form.character_exists() and not duplicate.exists():
                raise
            form.add_error("character", DUPLICATE_CHARACTER_MESSAGE)
        else:
            messages.success(request, "한자 기록을 수정했어요.")
            return redirect("study:daily_kanji:detail", pk=entry.pk)
    return render(request, "study/daily_kanji/edit.html", {"entry": entry, "form": form})


@require_http_methods(["GET", "POST"])
def delete(request, pk):
    entry = get_object_or_404(DailyKanji, pk=pk)
    if request.method == "POST":
        entry.delete()
        messages.success(request, "한자 기록을 삭제했어요.")
        return redirect(f"{reverse('study:daily_kanji:list')}?date={entry.date.isoformat()}")
    return render(request, "study/daily_kanji/delete.html", {"entry": entry})


@require_http_methods(["GET", "POST"])
def example_form(request, pk, example_pk=None):
    entry = get_object_or_404(DailyKanji, pk=pk)
    example = get_object_or_404(entry.examples, pk=example_pk) if example_pk is not None else None
    form = DailyKanjiExampleForm(request.POST if request.method == "POST" else None, instance=example)
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        saved.kanji = entry
        with transaction.atomic():
            saved.save()
            add_example_words_to_wordbook([saved], entry.date)
        messages.success(request, "예제 단어를 저장했어요.")
        if example is None and request.POST.get("action") == "add_another":
            return redirect("study:daily_kanji:example_create", pk=entry.pk)
        return redirect(f"{reverse('study:daily_kanji:detail', kwargs={'pk': entry.pk})}#examples")
    return render(request, "study/daily_kanji/example_form.html", {
        "entry": entry, "example": example, "form": form,
    })


@require_http_methods(["GET", "POST"])
def example_delete(request, pk, example_pk):
    entry = get_object_or_404(DailyKanji, pk=pk)
    example = get_object_or_404(entry.examples, pk=example_pk)
    if request.method == "POST":
        example.delete()
        messages.success(request, "예제 단어를 삭제했어요.")
        return redirect(f"{reverse('study:daily_kanji:detail', kwargs={'pk': entry.pk})}#examples")
    return render(request, "study/daily_kanji/example_delete.html", {"entry": entry, "example": example})


@require_http_methods(["GET", "POST"])
def test(request):
    scope = quiz_scope(request.GET.get("scope", "all"))
    requested_count = question_count(request.GET.get("count", ""))
    is_submission = request.method == "POST"
    round_token = (request.POST if is_submission else request.GET).get("round", "")
    quiz_round = restore_round(round_token) if round_token else None
    test_url = reverse("study:daily_kanji:test")
    if quiz_round is not None:
        scope = quiz_round.scope
    elif is_submission or round_token:
        messages.info(request, "테스트를 새로 시작했어요.")
        restart_query = urlencode({"scope": scope, "count": min(requested_count or DEFAULT_QUESTION_COUNT, MAX_QUESTION_COUNT)})
        return redirect(f"{test_url}?{restart_query}")
    else:
        quiz_round = start_round(scope, requested_count or DEFAULT_QUESTION_COUNT)

    count = quiz_round.total if quiz_round else None
    count_notice = ""
    if not round_token and requested_count is not None and count is not None and requested_count > count:
        if count < MAX_QUESTION_COUNT:
            count_notice = f"현재 최대 {count}문제까지 출제할 수 있어요."
        else:
            count_notice = f"한 회차에 최대 {count}문제까지 출제할 수 있어요."
    restart_query = urlencode({"scope": scope, "count": count or DEFAULT_QUESTION_COUNT})
    restart_url = f"{test_url}?{restart_query}"
    card = get_card(quiz_round.current, scope) if quiz_round else None
    if quiz_round and card is None:
        messages.info(request, "출제 범위의 기록이 바뀌어 테스트를 새로 시작했어요.")
        return redirect(restart_url)

    if is_submission:
        option_token = request.POST.get("options", "")
        options = load_options(card, option_token)
        if options is None:
            messages.info(request, "문제나 보기를 다시 불러왔어요.")
            return redirect(f"{test_url}?{urlencode({'round': round_token})}")
    else:
        options = question_options(card) if card else {}
        option_token = sign_options(card, options) if card else ""
        round_token = quiz_round.token() if quiz_round else ""
    form = QuizAnswerForm(request.POST if is_submission else None, card=card, options=options)
    results = None
    if is_submission:
        if request.POST.get("action") == "reveal":
            results = grade(card, {})
        elif form.is_valid():
            results = grade(card, form.cleaned_data)
    next_query = ""
    finished = bool(results and quiz_round.number == quiz_round.total)
    if results and not finished:
        next_query = urlencode({"round": quiz_round.token(advance=True)})
    examples = DailyKanjiExample.objects.filter(kanji_id=card.key.split(":")[1]) if results and card.source == "daily" else ()
    return render(request, "study/daily_kanji/test.html", {
        "card": card, "form": form, "results": results, "examples": examples,
        "scopes": SCOPES, "scope": scope, "next_query": next_query,
        "count": count, "default_count": DEFAULT_QUESTION_COUNT, "count_notice": count_notice, "quiz_round": quiz_round,
        "round_token": round_token, "finished": finished, "restart_url": restart_url,
        "source_label": dict(SCOPES)[card.source] if card else "", "option_token": option_token,
    })
