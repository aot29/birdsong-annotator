import json

from django import template

from ..audio_metadata import ID3_TAG_LABELS, tag_label

register = template.Library()


@register.inclusion_tag("annotator/_tags.html")
def recording_tags(recording):
    tags = recording.tags or {}
    rows = [(tag_label(key), value) for key, value in tags.items()]
    choices = dict(sorted(ID3_TAG_LABELS.items()))
    for key in tags:
        choices.setdefault(key, tag_label(key))
    return {
        "recording": recording,
        "tag_rows": rows,
        "tags_json": json.dumps(tags, indent=2, ensure_ascii=False),
        "tags_items": [(key, tag_label(key), value) for key, value in tags.items()],
        "tag_choices": list(choices.items()),
    }
