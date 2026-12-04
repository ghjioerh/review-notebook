from urllib.parse import urlencode

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods

from .daily_kanji_forms import DailyKanjiEditForm, DailyKanjiFormSet, QuizAnswerForm, StudyDateForm
from .kanji_quiz import SCOPES, choose_card, get_card, grade, quiz_scope
from .models import DailyKanji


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
            | Q(example__icontains=query),
        )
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


def mark_existing_characters(date, filled_forms):
    characters = [form.cleaned_data["character"] for form in filled_forms]
    existing = set(DailyKanji.objects.filter(date=date, character__in=characters).values_list("character", flat=True))
    for form in filled_forms:
        if form.cleaned_data["character"] in existing:
            form.add_error("character", "이 날짜에 이미 기록한 한자예요.")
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
        if not mark_existing_characters(date, filled_forms):
            records = [DailyKanji(date=date, **form.cleaned_data) for form in filled_forms]
            try:
                DailyKanji.objects.bulk_create(records)
            except IntegrityError:
                if not mark_existing_characters(date, filled_forms):
                    raise
            else:
                messages.success(request, f"한자 {len(records)}개를 저장했어요.")
                return redirect(f"{reverse('study:daily_kanji:list')}?date={date.isoformat()}")
    return render(request, "study/daily_kanji/create.html", {
        "date_form": date_form, "formset": formset, "goal": DailyKanji.DAILY_GOAL,
    })


@require_http_methods(["GET", "POST"])
def edit(request, pk):
    entry = get_object_or_404(DailyKanji, pk=pk)
    form = DailyKanjiEditForm(request.POST if request.method == "POST" else None, instance=entry)
    if request.method == "POST" and form.is_valid():
        try:
            form.save()
        except IntegrityError:
            duplicate = DailyKanji.objects.filter(date=entry.date, character=entry.character).exclude(pk=pk)
            if not duplicate.exists():
                raise
            form.add_error("character", "이 날짜에 이미 기록한 한자예요.")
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
def test(request):
    scope = quiz_scope(request.GET.get("scope", "all"))
    is_submission = request.method == "POST"
    if is_submission:
        card = get_card(request.POST.get("question", ""), scope)
        if card is None:
            messages.info(request, "해당 문제를 찾을 수 없어 새 문제를 불러왔어요.")
            return redirect(f"{reverse('study:daily_kanji:test')}?scope={scope}")
    else:
        card = choose_card(scope, request.GET.get("previous", ""))
    form = QuizAnswerForm(request.POST if is_submission else None, card=card)
    results = None
    if is_submission:
        if request.POST.get("action") == "reveal":
            results = grade(card, {})
        elif form.is_valid():
            results = grade(card, form.cleaned_data)
    next_query = urlencode({"scope": scope, "previous": card.key}) if card else ""
    return render(request, "study/daily_kanji/test.html", {
        "card": card, "form": form, "results": results,
        "scopes": SCOPES, "scope": scope, "next_query": next_query,
    })
