from django.apps import AppConfig
from django.db.models.signals import post_migrate


GROUP_NAME = "Annotators"


def create_default_group(sender, **kwargs):
    """Ensure the authenticated user group exists after every migrate.

    The group gets the custom permission that restricts members to their
    own uploaded recordings.
    """
    from django.contrib.auth.models import Group, Permission

    group, _ = Group.objects.get_or_create(name=GROUP_NAME)
    permission = Permission.objects.get(
        content_type__app_label="annotator", codename="view_own_recordings"
    )
    group.permissions.add(permission)


class AnnotatorConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "annotator"

    def ready(self):
        post_migrate.connect(create_default_group, sender=self)
