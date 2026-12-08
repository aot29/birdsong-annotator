from django import template
from django.conf import settings

from ..audio_metadata import DARWIN_CORE_TAGS, ID3_TAG_LABELS, tag_label

register = template.Library()


@register.inclusion_tag("annotator/_tags.html")
def recording_tags(recording):
    tags = recording.tags or {}
    # dwc: tags live in their own card, so the File Tags card shows the rest
    items = [
        (key, tag_label(key), value)
        for key, value in tags.items()
        if not key.startswith("dwc:")
    ]
    dwc_items = [
        (key, tag_label(key), value)
        for key, value in tags.items()
        if key.startswith("dwc:")
    ]
    choices = dict(sorted(ID3_TAG_LABELS.items()))
    for key, _, _ in items:
        choices.setdefault(key, tag_label(key))
    return {
        "recording": recording,
        "tag_rows": [(label, value) for _, label, value in items],
        "tags_items": items,
        "tag_choices": list(choices.items()),
        "dwc_items": dwc_items,
        # pulldown for the DwC card shows only Darwin Core terms
        "dwc_choices": list(DARWIN_CORE_TAGS.items()),
        # magic wand runs only when a Mistral key is configured
        "magic_enabled": bool(settings.MISTRAL_API_KEY),
    }
