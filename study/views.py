import re
from dataclasses import dataclass
from unicodedata import normalize

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, models, transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import DUPLICATE_WORD_MESSAGE, JLPTForm, KanjiForm, SpeakingForm, WSELessonForm
from .models import Broadcast, DailyKanji, DailyKanjiExample, JLPTQuestion, KanjiWord, SpeakingQuestion, WSELesson


@dataclass(frozen=True)
class Section:
    key: str
    label: str
    short_label: str
    description: str
    model: type[models.Model]
    form: type
    search_fields: tuple[str, ...]


SECTIONS = {
    section.key: section
    for section in (
        Section("jlpt", "JLPT", "JP", "청해·독해 문제와 오답 해설", JLPTQuestion, JLPTForm,
                ("title", "prompt", "level", "choices_text", "my_answer", "correct_answer", "explanation", "script", "notes")),
        Section("speaking", "토익스피킹", "EN", "IH 연습 문제와 내 답변, 교정 내용", SpeakingQuestion, SpeakingForm,
                ("title", "prompt", "my_answer", "feedback", "sample_answer", "improvements", "notes")),
        Section("wse", "WSE 수업", "WSE", "스픽+·EC 수업 대본과 표현, 내 발화 교정", WSELesson, WSELessonForm,
                ("topic", "transcript", "study_points", "expressions", "corrections")),
        Section("kanji", "단어장", "字", "직접 등록한 단어와 방송에서 익힌 단어", KanjiWord, KanjiForm,
                ("word", "reading", "meaning", "example", "broadcast", "notes")),
    )
}


def get_section(key):
    if key not in SECTIONS:
        raise Http404
    return SECTIONS[key]


def summary_entries(section):
    entries = section.model.objects.all()
    if section.model is WSELesson:
        return entries.only("date", "updated_at", "reviewed_at", "topic", "lesson_type")
    return entries


@require_GET
def dashboard(request):
    summaries = []
    recent = []
    for section in SECTIONS.values():
        entries = summary_entries(section)
        counts = entries.aggregate(total=Count("pk"), pending=Count("pk", filter=Q(reviewed_at__isnull=True)))
        summaries.append({"section": section, **counts})
        recent.extend((section, entry) for entry in entries[:5])
    recent.sort(key=lambda pair: (pair[1].date, pair[1].updated_at), reverse=True)
    return render(request, "study/dashboard.html", {
        "summaries": summaries, "recent": recent[:5], "broadcast_count": Broadcast.objects.count(),
        "daily_kanji_count": DailyKanji.objects.filter(date=timezone.localdate()).count(),
        "daily_kanji_goal": DailyKanji.DAILY_GOAL,
    })


@require_GET
def entries(request, section_key):
    section = get_section(section_key)
    query = request.GET.get("q", "").strip()[:120]
    status = request.GET.get("status", "")
    queryset = summary_entries(section)
    context = {"section": section, "query": query, "status": status}
    if section.model is WSELesson:
        lesson_type = request.GET.get("lesson_type", "")
        if lesson_type in WSELesson.LessonType.values:
            queryset = queryset.filter(lesson_type=lesson_type)
        else:
            lesson_type = ""
        context.update(lesson_types=WSELesson.LessonType.choices, lesson_type=lesson_type)
    if query:
        matches = Q()
        for field in section.search_fields:
            matches |= Q(**{f"{field}__icontains": query})
        queryset = queryset.filter(matches)
    if status in {"pending", "reviewed"}:
        queryset = queryset.filter(reviewed_at__isnull=(status == "pending"))
    context["page"] = Paginator(queryset, 15).get_page(request.GET.get("page"))
    return render(request, "study/list.html", context)


@require_GET
def kanji_lookup(request):
    query = request.GET.get("q", "").strip()
    context = {"query": query}
    if query:
        context.update(
            characters=DailyKanji.objects.filter(character=normalize("NFKC", query)).prefetch_related("examples"),
            words=KanjiWord.objects.filter(word=query),
            examples=DailyKanjiExample.objects.filter(word=query).select_related("kanji"),
        )
    return render(request, "study/kanji_lookup.html", context)


def word_character_links(word):
    # Keep an ideograph and its optional variation selector together on screen.
    glyphs = re.findall(r".[\ufe00-\ufe0f\U000e0100-\U000e01ef]*", word, flags=re.DOTALL)
    characters = [normalize("NFKC", glyph[0]) for glyph in glyphs]
    records = (
        DailyKanji.objects.filter(character__in=set(characters))
        .order_by("character", "-date", "-pk")
        .values_list("character", "pk")
    )
    latest = {}
    for character, pk in records:
        latest.setdefault(character, pk)
    return [(glyph, latest.get(character)) for glyph, character in zip(glyphs, characters)]


@require_GET
def detail(request, section_key, pk):
    section = get_section(section_key)
    entry = get_object_or_404(section.model, pk=pk)
    context = {"section": section, "entry": entry}
    if isinstance(entry, KanjiWord):
        context["linked_broadcasts"] = entry.broadcast_records.defer("transcript", "chat_log")
        context["word_characters"] = word_character_links(entry.word)
    return render(request, "study/detail.html", context)


@require_http_methods(["GET", "POST"])
def edit_entry(request, section_key, pk=None):
    section = get_section(section_key)
    entry = get_object_or_404(section.model, pk=pk) if pk is not None else None
    initial = {}
    if section_key == "kanji" and entry is None and request.GET.get("broadcast"):
        initial["broadcast_records"] = [request.GET["broadcast"]]
    form = section.form(request.POST if request.method == "POST" else None, instance=entry, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                saved = form.save()
        except IntegrityError:
            if not isinstance(form, KanjiForm) or not form.duplicates().exists():
                raise
            form.add_error("word", DUPLICATE_WORD_MESSAGE)
        else:
            messages.success(request, "학습 기록을 저장했어요.")
            return redirect(saved)
    context = {"section": section, "form": form, "entry": entry}
    if isinstance(form, KanjiForm):
        core = [form[name] for name in form.core_fields]
        extra = [field for field in form if field.name not in form.core_fields]
        context.update(
            core_fields=core, extra_fields=extra,
            extra_open=bool(request.GET.get("broadcast")) or any(field.errors for field in extra),
        )
        return render(request, "study/word_form.html", context)
    return render(request, "study/form.html", context)


@require_POST
def review(request, section_key, pk):
    section = get_section(section_key)
    entry = get_object_or_404(section.model, pk=pk)
    action = request.POST.get("action")
    if action not in {"complete", "reopen"}:
        return HttpResponseBadRequest("복습 상태를 확인해 주세요.")
    complete = action == "complete"
    section.model.objects.filter(pk=entry.pk, reviewed_at__isnull=complete).update(
        reviewed_at=timezone.now() if complete else None,
    )
    messages.success(request, "복습을 완료했어요." if complete else "복습할 기록으로 돌렸어요.")
    return redirect(entry)


@require_http_methods(["GET", "POST"])
def delete_entry(request, section_key, pk):
    section = get_section(section_key)
    entry = get_object_or_404(section.model, pk=pk)
    if request.method == "POST":
        entry.delete()
        messages.success(request, "학습 기록을 삭제했어요.")
        return redirect("study:list", section_key=section_key)
    return render(request, "study/delete.html", {"section": section, "entry": entry})
