# birdsong-annotator

![Tests](https://github.com/aot29/birdsong-annotator/actions/workflows/tests.yml/badge.svg)

A web app for managing bird song recordings: upload audio files (WAV, FLAC, MP3, OGG), play them on an interactive waveform/spectrogram, and view and edit their metadata tags (ID3 and Darwin Core) in place — changes are saved to the database and written back into the audio file. Recordings are listed in a sortable table (by name, date, and uploader for admins).

## LLM-assisted Darwin Core tags

Darwin Core terms can be inferred automatically from a recording's ID3 tags by a Mistral LLM: the tags are sent to the model, which returns them plus as many Darwin Core terms as it can guess. Given a xeno-canto recording, for example, it extracts `dwc:scientificName`, `dwc:eventDate`, `dwc:decimalLatitude`/`dwc:decimalLongitude`, `dwc:locality`, `dwc:country`, and more from the title, comment, and other frames. The inferred terms are stored in the database and written back into the audio file, where they can be reviewed and edited like any other tag.

This feature requires a `MISTRAL_API_KEY` in `.env` (get one free from [Mistral AI](https://console.mistral.ai/)). Without a key, auto-tagging is disabled.

## Installing locally

Create a conda environment and install the dependencies:

```bash
conda create -n birdsong python=3.12 -y
conda activate birdsong
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set a real `DJANGO_SECRET_KEY` (`.env` is gitignored). To enable LLM-assisted tagging (see below), also set `MISTRAL_API_KEY` to a key from [Mistral AI](https://console.mistral.ai/); without it, auto-tagging is disabled.

Apply the database migrations and start the development server:

```bash
python manage.py migrate
python manage.py runserver
```

The app is then available at http://127.0.0.1:8000/ and the Django admin at http://127.0.0.1:8000/admin/ (create a superuser first with `python manage.py createsuperuser`).

Run the tests with:

```bash
conda activate birdsong
python manage.py test
```

## Running locally
After installation, the web app can be started on a local server by doing:

```bash
conda activate birdsong
python manage.py runserver
```

