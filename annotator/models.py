import os

from django.core.exceptions import ValidationError
from django.db import models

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
    original_name = models.CharField(max_length=255, blank=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.original_name:
            self.original_name = os.path.basename(self.file.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.original_name
