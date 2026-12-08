from django.urls import path

from . import views

app_name = "annotator"

urlpatterns = [
    path("", views.index, name="index"),
    path("upload/", views.upload, name="upload"),
    path("recordings/<int:pk>/", views.recording_detail, name="recording_detail"),
    path("recordings/<int:pk>/tags/edit/", views.recording_tags_edit, name="recording_tags_edit"),
    path("recordings/<int:pk>/tags/magic/", views.recording_tags_magic, name="recording_tags_magic"),
    path("recordings/", views.recording_list, name="recording_list"),
]
