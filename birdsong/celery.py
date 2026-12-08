import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "birdsong.settings")

app = Celery("birdsong")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
