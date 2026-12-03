from mutagen import File as MutagenFile
from mutagen.id3 import Frames as ID3_FRAMES
from mutagen.id3 import Frames_2_2 as ID3_FRAMES_2_2


def _build_id3_labels():
    """Map every ID3 frame code to its human-readable name from mutagen."""
    labels = {}
    for registry in (ID3_FRAMES, ID3_FRAMES_2_2):
        for code, cls in registry.items():
            doc = (cls.__doc__ or "").strip()
            if doc:
                labels[code] = doc.splitlines()[0].strip()
    return labels


ID3_TAG_LABELS = _build_id3_labels()


def tag_label(key):
    """Return a human-readable label for a tag key, falling back to the key."""
    base = key.split("::", 1)[0]
    return ID3_TAG_LABELS.get(base, key)


def _fix_mojibake(text):
    """Repair text that was UTF-8 encoded but decoded as latin-1.

    If the string round-trips through latin-1 -> UTF-8 cleanly, it was
    double-encoded; otherwise return it unchanged.
    """
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def read_audio_metadata(path):
    """Return technical metadata and tags for an audio file.

    Returns empty values if the file cannot be parsed.
    """
    metadata = {
        "duration": None,
        "sample_rate": None,
        "channels": None,
        "bitrate": None,
        "tags": {},
    }
    try:
        audio = MutagenFile(path)
    except Exception:
        return metadata
    if audio is None:
        return metadata

    info = getattr(audio, "info", None)
    if info is not None:
        metadata["duration"] = getattr(info, "length", None)
        metadata["sample_rate"] = getattr(info, "sample_rate", None)
        metadata["channels"] = getattr(info, "channels", None)
        metadata["bitrate"] = getattr(info, "bitrate", None) or None

    tags = {}
    raw_tags = getattr(audio, "tags", None) or {}
    for key, value in raw_tags.items():
        if isinstance(value, (list, tuple)):
            value = ", ".join(str(v) for v in value)
        tags[str(key)] = _fix_mojibake(str(value).replace("\x00", ", "))
    metadata["tags"] = tags
    return metadata
