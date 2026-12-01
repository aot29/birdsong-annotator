## Upload feature

__Model — Recording (annotator/models.py)__: 
FileField(upload_to="recordings/") with a validator that rejects anything but .wav, .flac, .mp3, .ogg (case-insensitive), plus original_name and uploaded_at. Migration 0001_initial.py generated.

__Form — RecordingForm (ModelForm on file)__: 
Model validation runs on upload.

__Views/URLs__:
 — GET/POST /upload/ (saves and redirects to the recording) and 
 - GET /recordings/<pk>/ which renders a page with an <audio controls> player and download link. 

__Media__: 
dev media serving wired in birdsong/urls.py (static() under DEBUG); files land in media/recordings/, which your .gitignore already excludes.

__Admin__:
Recording registered with a simple list display.

__Tests__:
Tests in annotator/tests.py using a temp MEDIA_ROOT: upload page renders, all four extensions accepted, .txt rejected with an error message and nothing saved, empty POST rejected, detail page shows the player.