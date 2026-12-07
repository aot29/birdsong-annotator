from django import template
from ..audio_metadata import tag_label

register = template.Library()

@register.inclusion_tag('annotator/_tags.html')
def recording_tags(recording):
    rows = [(tag_label(key), value) for 
    key, value in (recording.tags or 
    {}).items()]
    return {'recording': recording, 'tag_rows': rows}

