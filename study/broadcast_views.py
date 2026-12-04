from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .forms import BroadcastForm, BroadcastNoteForm
from .models import Broadcast


@require_GET
def broadcast_list(request):
    query = request.GET.get("q", "").strip()[:120]
    platform = request.GET.get("platform", "")
    broadcasts = Broadcast.objects.defer("transcript", "chat_log")
    if query:
        broadcasts = broadcasts.filter(Q(streamer__icontains=query) | Q(title__icontains=query))
    if platform in Broadcast.Platform.values:
        broadcasts = broadcasts.filter(platform=platform)
    return render(request, "study/broadcast/list.html", {
        "page": Paginator(broadcasts, 15).get_page(request.GET.get("page")),
        "query": query, "platform": platform, "platforms": Broadcast.Platform.choices,
    })


@require_GET
def broadcast_detail(request, pk):
    broadcast = get_object_or_404(Broadcast, pk=pk)
    return render(request, "study/broadcast/detail.html", {"broadcast": broadcast})


@require_http_methods(["GET", "POST"])
def broadcast_form(request, pk=None):
    broadcast = get_object_or_404(Broadcast, pk=pk) if pk is not None else None
    form = BroadcastForm(request.POST if request.method == "POST" else None, instance=broadcast)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        messages.success(request, "방송 기록을 저장했어요.")
        return redirect(saved)
    return render(request, "study/broadcast/form.html", {"broadcast": broadcast, "form": form})


@require_http_methods(["GET", "POST"])
def broadcast_delete(request, pk):
    broadcast = get_object_or_404(Broadcast.objects.defer("transcript", "chat_log"), pk=pk)
    if request.method == "POST":
        broadcast.delete()
        messages.success(request, "방송 기록을 삭제했어요.")
        return redirect("study:broadcasts:list")
    return render(request, "study/broadcast/delete.html", {"broadcast": broadcast})


@require_http_methods(["GET", "POST"])
def note_form(request, pk, note_pk=None):
    broadcast = get_object_or_404(Broadcast.objects.defer("transcript", "chat_log"), pk=pk)
    note = get_object_or_404(broadcast.study_notes, pk=note_pk) if note_pk is not None else None
    form = BroadcastNoteForm(request.POST if request.method == "POST" else None, instance=note)
    if request.method == "POST" and form.is_valid():
        saved = form.save(commit=False)
        saved.broadcast = broadcast
        saved.save()
        messages.success(request, "방송 학습 메모를 저장했어요.")
        return redirect(f"{broadcast.get_absolute_url()}#note-{saved.pk}")
    return render(request, "study/broadcast/note_form.html", {"broadcast": broadcast, "note": note, "form": form})


@require_http_methods(["GET", "POST"])
def note_delete(request, pk, note_pk):
    broadcast = get_object_or_404(Broadcast.objects.defer("transcript", "chat_log"), pk=pk)
    note = get_object_or_404(broadcast.study_notes, pk=note_pk)
    if request.method == "POST":
        note.delete()
        messages.success(request, "방송 학습 메모를 삭제했어요.")
        return redirect(f"{broadcast.get_absolute_url()}#study-notes")
    return render(request, "study/broadcast/delete.html", {"broadcast": broadcast, "note": note})
