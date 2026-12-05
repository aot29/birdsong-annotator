## Upload feature

__Model — Recording (annotator/models.py)__: 
FileField(upload_to="recordings/") with a validator that rejects anything but .wav, .flac, .mp3, .ogg (case-insensitive), plus original_name and uploaded_at. Migration 0001_initial.py generated.

Also stores audio metadata read with mutagen (requirements.txt): duration, sample_rate, channels, bitrate and a tags JSONField (migration 0002). Extraction lives in annotator/audio_metadata.py (`read_audio_metadata(path)`), called from save() after the file is on disk; results are written via QuerySet.update(). Notes: `mutagen.File(path)` auto-detects wav/flac/mp3/ogg, returns None if unrecognized and raises on malformed files (wrap in try/except); `audio.info` gives length/sample_rate/channels/bitrate; `audio.tags` is a format-specific dict whose values are usually lists or contain `\x00` separators — flattened to strings before storing. Unparseable files (e.g. the fake test bytes) simply leave the fields null/empty.

__Form — RecordingForm (ModelForm on file)__: 
Model validation runs on upload.

__Views/URLs__:
 — GET/POST /upload/ (saves and redirects to the recording) and 
 - GET /recordings/<pk>/ which renders a page with a wavesurfer.js waveform/spectrogram player and download link. 

__Detail page layout (recording_detail.html)__:
Two Bootstrap columns. Left: a "File info" card (duration, sample rate, channels, bitrate; `—` when null) and a "Tags" card. Right: the player card and download/upload links. 

__Displaying tags__:
Raw tag keys stay in the `tags` JSONField; labels are derived at display time. `annotator/audio_metadata.py` builds `ID3_TAG_LABELS` (176 codes) from mutagen's own frame docstrings (`mutagen.id3.Frames` / `Frames_2_2`), and `tag_label(key)` maps a key (suffixes like `::eng` stripped) to its label, falling back to the raw key for non-ID3/unknown tags. `Recording.tag_rows` returns (label, value) pairs; the template iterates `recording.tag_rows`. Tag values are flattened (lists / `\x00` separators joined with `", "`) and repaired for latin-1/UTF-8 mojibake via `_fix_mojibake()` at extraction time.

__Media__: 
dev media serving wired in birdsong/urls.py (static() under DEBUG); files land in media/recordings/, which your .gitignore already excludes.

__Admin__:
Recording registered with a simple list display.

__Tests__:
Tests in annotator/tests.py using a temp MEDIA_ROOT: upload page renders, all four extensions accepted, .txt rejected with an error message and nothing saved, empty POST rejected, detail page shows the wavesurfer player and file URL.

## Users and groups

__Default group — Annotators (annotator/apps.py)__:
A group named "Annotators" (`GROUP_NAME`) is created automatically: `create_default_group()` is connected to the `post_migrate` signal in `AnnotatorConfig.ready()`, so it runs on every `migrate` via `Group.objects.get_or_create(name=GROUP_NAME)` (idempotent — safe to run repeatedly).

__Creating users__:
Users are not created by the app itself. An admin creates them through the Django admin interface at /admin/ (Users → Add user) and assigns them to the "Annotators" group there. Regular login happens at /accounts/login/; the upload, recording detail and recording list views are protected with `@login_required`.