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
Raw tag keys stay in the `tags` JSONField; labels are derived at display time. `annotator/audio_metadata.py` builds `ID3_TAG_LABELS` (176 codes) from mutagen's own frame docstrings (`mutagen.id3.Frames` / `Frames_2_2`), and `tag_label(key)` maps a key (suffixes like `::eng` stripped) to its label, checking `DARWIN_CORE_TAGS` first and falling back to the raw key for unknown tags. The `recording_tags` inclusion tag returns `(label, value)` rows (`tag_rows`) plus the raw items; the templates iterate those. Tag values are flattened (lists / `\x00` separators joined with `", "`) and repaired for latin-1/UTF-8 mojibake via `_fix_mojibake()` at extraction time.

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

## Tag editing

__Detail page cards__: `recording_detail.html` renders `{% recording_tags recording %}` (annotator/templatetags/recording_tags.py), an inclusion tag rendering `_tags.html`: a "File info" card (`_file_info.html`), a "File Tags" card (`_tags_card.html`, ID3 tags only) and a "Darwin Core" card (`_dwc_card.html`, `dwc:` tags only). `_tags_section.html` wraps both tag cards and is also what the save endpoint re-renders.

__Editing__: each card has a pencil button toggling between a read-only table and a form (existing keys shown as `CODE - label` text with a hidden input; "Add ID3 tag" / "Add Darwin Core tag" appends a row whose key is a pulldown of `ID3_TAG_LABELS` / `DARWIN_CORE_TAGS`). Saving POSTs JSON `{tags, scope}` via fetch to POST /recordings/<pk>/tags/edit/ (`recording_tags_edit` in views.py); `scope="dwc:"` replaces only dwc: keys, `scope=""` everything except dwc:, so the two cards never clobber each other. On success the response is the re-rendered `_tags_section.html`, swapped into `#tagCards` by the delegated JS in `_tags.html` (no page reload); errors return JSON 400 shown inline.

__Labels & Darwin Core__: `DARWIN_CORE_TAGS` in audio_metadata.py maps 13 dwc: terms to labels. DwC terms have no standard ID3 frame, so they are written as TXXX frames (`desc` = the dwc: term; eyeD3 shows them as `UserTextFrame: [Description: dwc:...]`); `read_audio_metadata` strips the `TXXX:` prefix on read. FLAC/OGG Vorbis comments take the key directly.

__Writing to the file__: `save_audio_metadata(path, tags)` in audio_metadata.py writes the full tag dict with mutagen (ID3v2.4, plus ID3v1 fallback): known codes become proper frame objects, unknown codes fall back to TXXX. Called best-effort from the endpoint after the DB update; result reported in the `X-File-Saved` response header. DB `tags` stays the source of truth for the UI.

## LLM-assisted Darwin Core tagging

__Task__: `autofill_dwc_tags(recording_id)` in `annotator/tasks.py` (a Celery `@shared_task`). It reads `Recording.tags`, sends the JSON to a Mistral chat model, parses the reply, merges the returned `dwc:` keys into the tags, updates the DB via `QuerySet.update()` and writes the file with `save_audio_metadata()`. The prompt template lives in `TEMPLATE` in the same file; `_extract_json()` strips markdown fences/prose around the model's JSON.

__Model chain__: `langchain_core.prompts` (`SystemMessagePromptTemplate` + `ChatPromptTemplate`) piped into `langchain_mistralai.ChatMistralAI(temperature=0.5)`; both in requirements.txt. The API key comes from `MISTRAL_API_KEY` in settings (loaded from `.env`); if empty the task returns `{"updated": 0, "error": ...}` and the UI disables the button (`magic_enabled` in the `recording_tags` inclusion tag context; the button in `_dwc_card.html` renders `disabled`).

__Celery__: app in `birdsong/celery.py` (`config_from_object("django.conf:settings", namespace="CELERY")`, `autodiscover_tasks()`), imported in `birdsong/__init__.py`. Settings: `CELERY_BROKER_URL`/`CELERY_RESULT_BACKEND` (default `redis://localhost:6379/0`, env-overridable) and `CELERY_TASK_ALWAYS_EAGER` (default true for local dev — tasks run synchronously in the Django process, no broker/worker needed; set it to false and run `celery -A birdsong worker` to go async).

__Endpoint__: POST `/recordings/<pk>/tags/magic/` (`recording_tags_magic` in views.py, login-required + visibility-checked) calls `.delay()` and returns `{"task_id", "status"}`. The button carries `data-magic-url`; the delegated click handler in `_tags.html` POSTs with the CSRF token, reloads on success, alerts on error.

## Icons
__Icons__: `annotator/templatetags/icons.py` provides `{% icon "name" %}` (Bootstrap Icons path data) used by `_tags_card.html`, `_dwc_card.html`, `_menu.html`, `_player.html`.
