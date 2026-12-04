from dataclasses import dataclass

from django.contrib import messages
from django.core.paginator import Paginator
from django.db import IntegrityError, models, transaction
from django.db.models import Count, Q
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .forms import JLPTForm, KanjiForm, SpeakingForm
from .models import Broadcast, DailyKanji, JLPTQuestion, KanjiWord, SpeakingQuestion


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
        Section("kanji", "방송 한자", "字", "방송에서 익힌 단어와 짧은 예문", KanjiWord, KanjiForm,
                ("word", "reading", "meaning", "example", "broadcast", "notes")),
    )
}


def get_section(key):
    if key not in SECTIONS:
        raise Http404
    return SECTIONS[key]


@require_GET
def dashboard(request):
    summaries = []
    recent = []
    for section in SECTIONS.values():
        entries = section.model.objects.all()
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
    queryset = section.model.objects.all()
    if query:
        matches = Q()
        for field in section.search_fields:
            matches |= Q(**{f"{field}__icontains": query})
        queryset = queryset.filter(matches)
    if status in {"pending", "reviewed"}:
        queryset = queryset.filter(reviewed_at__isnull=(status == "pending"))
    return render(request, "study/list.html", {
        "section": section, "query": query, "status": status,
        "page": Paginator(queryset, 15).get_page(request.GET.get("page")),
    })


@require_GET
def detail(request, section_key, pk):
    section = get_section(section_key)
    entry = get_object_or_404(section.model, pk=pk)
    context = {"section": section, "entry": entry}
    if isinstance(entry, KanjiWord):
        context["linked_broadcasts"] = entry.broadcast_records.defer("transcript", "chat_log")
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
            form.add_error("word", "같은 단어, 발음, 뜻이 이미 단어장에 있어요.")
        else:
            messages.success(request, "학습 기록을 저장했어요.")
            return redirect(saved)
    return render(request, "study/form.html", {"section": section, "form": form, "entry": entry})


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
