import json

from django.contrib.auth.decorators import login_required
from django.db.models import F
from django.db.models.functions import Lower
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .audio_metadata import save_audio_metadata
from .forms import RecordingForm
from .models import Recording

SORT_FIELDS = {
    "name": "Name",
    "date": "Date",
    "user": "User",
}
DEFAULT_SORT = "date"
DEFAULT_ORDER = "desc"


def _visible_recordings(user):
    """Recordings the user may see.

    Superusers (admin) see all recordings; any other logged-in user only
    sees the recordings they uploaded themselves.
    """
    if user.is_superuser:
        return Recording.objects.all()
    return Recording.objects.filter(owner=user)


def _sorted_recordings(user, sort_key, order):
    """Visible recordings ordered by a whitelisted sort key.

    Only superusers may sort by owner username; anyone else asking for
    the "user" sort gets the default instead.
    """
    if sort_key not in SORT_FIELDS or (sort_key == "user" and not user.is_superuser):
        sort_key, order = DEFAULT_SORT, DEFAULT_ORDER
    if order not in ("asc", "desc"):
        order = DEFAULT_ORDER
    if sort_key == "name":
        ordering = Lower("original_name")
    elif sort_key == "date":
        ordering = F("uploaded_at")
    else:
        ordering = F("owner__username")
    if order == "desc":
        ordering = ordering.desc()
    return _visible_recordings(user).order_by(ordering), sort_key, order


def _sort_links(sort_key, order, is_superuser):
    """Table header links keyed by column; clicking the active column
    toggles direction, clicking another column sorts ascending."""
    base = reverse("annotator:recording_list")
    links = {}
    for key, label in SORT_FIELDS.items():
        if key == "user" and not is_superuser:
            continue
        next_order = "desc" if (key == sort_key and order == "asc") else "asc"
        links[key] = {
            "label": label,
            "url": f"{base}?sort={key}&order={next_order}",
            "active": key == sort_key,
        }
    return links


def index(request):
    return render(request, "annotator/index.html")


@login_required
def upload(request):
    if request.method == "POST":
        form = RecordingForm(request.POST, request.FILES)
        if form.is_valid():
            recording = form.save(commit=False)
            recording.owner = request.user
            recording.save()
            return redirect("annotator:recording_detail", pk=recording.pk)
    else:
        form = RecordingForm()
    return render(request, "annotator/upload.html", {"form": form})


@login_required
def recording_detail(request, pk):
    recording = get_object_or_404(_visible_recordings(request.user), pk=pk)
    return render(request, "annotator/recording_detail.html", {"recording": recording})


@login_required
def recording_tags_edit(request, pk):
    """AJAX endpoint for editing a recording's tags in place.

    Expects a JSON body {"tags": {...}}; responds with the updated
    (label, value) rows so the page can re-render without reloading.
    """
    recording = get_object_or_404(_visible_recordings(request.user), pk=pk)
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    try:
        payload = json.loads(request.body.decode("utf-8") or "{}")
        tags = payload.get("tags")
        scope = payload.get("scope") or ""
    except (json.JSONDecodeError, AttributeError):
        return JsonResponse({"error": "Invalid JSON body"}, status=400)
    if not isinstance(tags, dict):
        return JsonResponse({"error": "'tags' must be a JSON object"}, status=400)
    if scope == "dwc:":
        # Darwin Core card: replace only dwc: keys, keep the rest
        merged = {k: v for k, v in (recording.tags or {}).items() if not k.startswith("dwc:")}
        merged.update(tags)
        tags = merged
    elif scope == "":
        # File Tags card: replace everything except dwc: keys (those are
        # managed by the Darwin Core card and are not in this form)
        merged = {k: v for k, v in (recording.tags or {}).items() if k.startswith("dwc:")}
        merged.update(tags)
        tags = merged
    Recording.objects.filter(pk=recording.pk).update(tags=tags)
    file_saved = bool(recording.file) and save_audio_metadata(recording.file.path, tags)
    recording.refresh_from_db()
    from .templatetags.recording_tags import recording_tags

    response = render(request, "annotator/_tags_section.html", recording_tags(recording))
    response["X-File-Saved"] = "1" if file_saved else "0"
    return response


@login_required
def recording_tags_magic(request, pk):
    """AJAX endpoint behind the magic-wand button: start the auto-fill task.

    POST only; responds with the Celery task id. In local dev the task runs
    eagerly (CELERY_TASK_ALWAYS_EAGER), so it has already finished by the
    time this returns.
    """
    recording = get_object_or_404(_visible_recordings(request.user), pk=pk)
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=405)
    from .tasks import autofill_dwc_tags

    result = autofill_dwc_tags.delay(recording.pk)
    return JsonResponse({"task_id": result.id, "status": "started"})


@login_required
def recording_list(request):
    if request.method == "POST" and "delete_selected" in request.POST:
        selected = _visible_recordings(request.user).filter(
            pk__in=request.POST.getlist("selected")
        )
        for recording in selected:
            recording.delete()
        query = request.GET.urlencode()
        url = reverse("annotator:recording_list")
        return redirect(f"{url}?{query}" if query else url)
    recordings, sort_key, order = _sorted_recordings(
        request.user,
        request.GET.get("sort", DEFAULT_SORT),
        request.GET.get("order", DEFAULT_ORDER),
    )
    return render(
        request,
        "annotator/recording_list.html",
        {
            "recordings": recordings,
            "sort_links": _sort_links(sort_key, order, request.user.is_superuser),
            "sort_order": order,
        },
    )
