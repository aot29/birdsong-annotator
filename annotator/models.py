import os

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from .audio_metadata import read_audio_metadata, tag_label

ALLOWED_AUDIO_EXTENSIONS = {".wav", ".flac", ".mp3", ".ogg"}


def validate_audio_extension(value):
    ext = os.path.splitext(value.name)[1].lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_AUDIO_EXTENSIONS))
        raise ValidationError(f"Unsupported file type '{ext}'. Allowed: {allowed}.")


class Recording(models.Model):
    file = models.FileField(
        upload_to="recordings/", validators=[validate_audio_extension]
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="recordings"
    )
    original_name = models.CharField(max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    duration = models.FloatField(null=True, blank=True)
    sample_rate = models.IntegerField(null=True, blank=True)
    channels = models.IntegerField(null=True, blank=True)
    bitrate = models.IntegerField(null=True, blank=True)
    tags = models.JSONField(default=dict, blank=True)

    class Meta:
        permissions = [
            ("view_own_recordings", "Can only view own recordings"),
        ]

    def save(self, *args, **kwargs):
        if not self.original_name:
            self.original_name = os.path.basename(self.file.name)
        super().save(*args, **kwargs)
        if self.file and not getattr(self, "_metadata_read", False):
            metadata = read_audio_metadata(self.file.path)
            type(self).objects.filter(pk=self.pk).update(**metadata)
            self._metadata_read = True

    def delete(self, *args, **kwargs):
        if self.file:
            self.file.delete(save=False)
        super().delete(*args, **kwargs)

    @property
    def tag_rows(self):
        """Tags as (label, value) pairs with human-readable ID3 names."""
        return [
            (tag_label(key), value) for key, value in (self.tags or {}).items()
        ]

    def __str__(self):
        return self.original_name
