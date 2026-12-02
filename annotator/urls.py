from django.urls import path

from . import views

app_name = "annotator"

urlpatterns = [
    path("", views.index, name="index"),
    path("upload/", views.upload, name="upload"),
    path("recordings/<int:pk>/", views.recording_detail, name="recording_detail"),
    path("recordings/", views.recording_list, name="recording_list"),
]
