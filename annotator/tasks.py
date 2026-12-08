import json
import re

from celery import shared_task
from django.conf import settings
from langchain_core.prompts import ChatPromptTemplate, SystemMessagePromptTemplate
from langchain_mistralai import ChatMistralAI

from .audio_metadata import save_audio_metadata
from .models import Recording

TEMPLATE = """
use your expertise in data management for natural history collections.

The input is a JSON containing common ID3 tags from an audio file.
The output should be the same JSON, plus as many Darwin Core tags as you can guess from the input.

So for example if the input contains: "TIT2": "Tawny Owl (Strix aluco)"
then the output should contain: "dwc:scientificName": "Strix aluco"

input: {input}
"""


def _extract_json(text):
    """Pull the JSON object out of the model's reply (strips ``` fences)."""
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("no JSON object found in model output")
    return json.loads(text[start : end + 1])


@shared_task
def autofill_dwc_tags(recording_id):
    """Guess Darwin Core tags from a recording's JSON tags using an LLM.

    Sends the recording's tags JSON through a Mistral chat chain and merges
    any "dwc:" keys it returns into the recording's tags (DB and audio
    file). Returns the number of dwc: tags written.
    """
    try:
        recording = Recording.objects.get(pk=recording_id)
    except Recording.DoesNotExist:
        return {"updated": 0, "error": "recording not found"}
    if not settings.MISTRAL_API_KEY:
        return {"updated": 0, "error": "MISTRAL_API_KEY not set"}

    tag_json = json.dumps(recording.tags or {}, ensure_ascii=False, indent=2)
    model = ChatMistralAI(temperature=0.5)
    system_prompt = SystemMessagePromptTemplate.from_template(TEMPLATE)
    chat_prompt = ChatPromptTemplate.from_messages([system_prompt])
    chain = chat_prompt | model
    result = chain.invoke({"input": tag_json})

    guessed = _extract_json(result.content)
    dwc = {k: str(v) for k, v in guessed.items() if k.startswith("dwc:")}
    if not dwc:
        return {"updated": 0}
    tags = dict(recording.tags or {})
    tags.update(dwc)
    Recording.objects.filter(pk=recording.pk).update(tags=tags)
    if recording.file:
        save_audio_metadata(recording.file.path, tags)
    return {"updated": len(dwc)}
