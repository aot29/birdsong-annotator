# birdsong-annotator

![Tests](https://github.com/aot29/birdsong-annotator/actions/workflows/tests.yml/badge.svg)

A web app that detects bird species in uploaded audio recordings using BirdNET and annotates them directly on an interactive spectrogram.

## Installing locally

Create a conda environment and install the dependencies:

```bash
conda create -n birdsong python=3.12 -y
conda activate birdsong
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and set a real `DJANGO_SECRET_KEY` (`.env` is gitignored).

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

