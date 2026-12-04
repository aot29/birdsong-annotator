from django.apps import AppConfig
from django.db.models.signals import post_migrate


GROUP_NAME = "Annotators"


def create_default_group(sender, **kwargs):
    """Ensure the authenticated user group exists after every migrate."""
    from django.contrib.auth.models import Group

    Group.objects.get_or_create(name=GROUP_NAME)


class AnnotatorConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "annotator"

    def ready(self):
        post_migrate.connect(create_default_group, sender=self)
