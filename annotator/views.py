from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import RecordingForm
from .models import Recording


def _visible_recordings(user):
    """Recordings the user may see.

    Superusers (admin) see all recordings; any other logged-in user only
    sees the recordings they uploaded themselves.
    """
    if user.is_superuser:
        return Recording.objects.all()
    return Recording.objects.filter(owner=user)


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
def recording_list(request):
    if request.method == "POST" and "delete_selected" in request.POST:
        selected = _visible_recordings(request.user).filter(
            pk__in=request.POST.getlist("selected")
        )
        for recording in selected:
            recording.delete()
        return redirect("annotator:recording_list")
    recordings = _visible_recordings(request.user)
    return render(request, "annotator/recording_list.html", {"recordings": recordings})