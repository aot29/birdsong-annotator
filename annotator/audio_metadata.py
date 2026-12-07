from mutagen import File as MutagenFile
from mutagen.id3 import ID3, TXXX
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

# Darwin Core terms (https://dwc.tdwg.org/terms/) have no standard ID3 frame,
# so they are stored as TXXX "user defined text" frames whose description is
# the dwc: term itself (Vorbis comments in FLAC/OGG take the key directly).
DARWIN_CORE_TAGS = {
    "dwc:scientificName": "Scientific name",
    "dwc:vernacularName": "Common name",
    "dwc:genus": "Genus",
    "dwc:specificEpithet": "Specific epithet",
    "dwc:recordedBy": "Recorded by",
    "dwc:eventDate": "Recording date",
    "dwc:decimalLatitude": "Latitude",
    "dwc:decimalLongitude": "Longitude",
    "dwc:locality": "Locality",
    "dwc:country": "Country",
    "dwc:habitat": "Habitat",
    "dwc:basisOfRecord": "Basis of record",
    "dwc:occurrenceID": "Occurrence ID",
}


def tag_label(key):
    """Return a human-readable label for a tag key, falling back to the key."""
    base = key.split("::", 1)[0]
    if base in DARWIN_CORE_TAGS:
        return DARWIN_CORE_TAGS[base]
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
        key = str(key)
        if key.startswith("TXXX:"):
            # mutagen reports user-defined frames as "TXXX:<desc>"; store
            # the description (e.g. "dwc:scientificName") as the plain key
            key = key[len("TXXX:"):]
        if isinstance(value, (list, tuple)):
            value = ", ".join(str(v) for v in value)
        tags[key] = _fix_mojibake(str(value).replace("\x00", ", "))
    metadata["tags"] = tags
    return metadata


def save_audio_metadata(path, tags):
    """Write tags (a dict of frame codes to values) into the audio file.

    Replaces the file's existing tags with the given dict. Returns True
    on success, False if the file cannot be parsed or saved.
    """
    try:
        audio = MutagenFile(path)
        if audio is None:
            return False
        if audio.tags is None:
            try:
                audio.add_tags()
            except Exception:
                return False
        if isinstance(audio.tags, ID3):
            # ID3 (e.g. MP3, ID3-in-WAVE): remove frames not in the new
            # tags, then write each entry as a proper frame object
            for key in list(audio.tags.keys()):
                if key not in tags:
                    del audio.tags[key]
            for key, value in tags.items():
                frame_cls = ID3_FRAMES.get(key) or ID3_FRAMES_2_2.get(key)
                try:
                    frame = (
                        frame_cls(encoding=3, text=[str(value)])
                        if frame_cls is not None
                        else TXXX(encoding=3, desc=key, text=[str(value)])
                    )
                except TypeError:
                    frame = TXXX(encoding=3, desc=key, text=[str(value)])
                audio.tags[key] = frame
        else:
            # Vorbis comments (FLAC/OGG) and similar dict-style tags
            audio.tags.clear()
            for key, value in tags.items():
                audio.tags[key] = str(value)
        audio.save()
        return True
    except Exception:
        return False
