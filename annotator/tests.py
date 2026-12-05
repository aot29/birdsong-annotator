import shutil
import tempfile

from django.contrib.auth.models import Group, User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .apps import GROUP_NAME
from .models import Recording

TEST_MEDIA_ROOT = tempfile.mkdtemp(prefix="birdsong-test-media-")


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class UploadViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("tester", password="test-pass-123")
        cls.user.groups.add(Group.objects.get(name=GROUP_NAME))

    def setUp(self):
        self.client.force_login(self.user)

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def _upload(self, name, content=b"RIFF fake audio data"):
        """POST a file to the upload view and return the response.

        The file is synthesized in memory as a SimpleUploadedFile (fake RIFF
        bytes, not real audio) and sent through the test client; on a valid
        upload Django stores it under TEST_MEDIA_ROOT/recordings/.
        """
        return self.client.post(
            reverse("annotator:upload"),
            {"file": SimpleUploadedFile(name, content, content_type="audio/wav")},
        )

    def test_get_upload_page(self):
        response = self.client.get(reverse("annotator:upload"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'enctype="multipart/form-data"')

    def test_upload_allowed_extensions(self):
        for name in ("a.wav", "b.flac", "c.mp3", "d.ogg"):
            with self.subTest(name=name):
                response = self._upload(name)
                self.assertEqual(response.status_code, 302)
                self.assertTrue(
                    Recording.objects.filter(original_name=name).exists()
                )

    def test_upload_rejects_disallowed_extension(self):
        response = self._upload("notes.txt", b"hello")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unsupported file type")
        self.assertFalse(Recording.objects.exists())

    def test_upload_without_file(self):
        response = self.client.post(reverse("annotator:upload"), {})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Recording.objects.exists())

    def test_recording_detail_page(self):
        self._upload("song.wav")
        recording = Recording.objects.get(original_name="song.wav")
        response = self.client.get(
            reverse("annotator:recording_detail", args=[recording.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "WaveSurfer.create")
        self.assertContains(response, recording.file.url)

    def test_recording_detail_shows_tags(self):
        self._upload("song.wav")
        recording = Recording.objects.get(original_name="song.wav")
        Recording.objects.filter(pk=recording.pk).update(
            tags={"TIT2": "Dawn Chorus", "TPE1": "Blackbird"}
        )
        response = self.client.get(
            reverse("annotator:recording_detail", args=[recording.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Title")
        self.assertContains(response, "Dawn Chorus")
        self.assertContains(response, "Lead Artist/Performer/Soloist/Group")
        self.assertContains(response, "Blackbird")

    def test_recording_detail_shows_file_info(self):
        self._upload("song.wav")
        recording = Recording.objects.get(original_name="song.wav")
        Recording.objects.filter(pk=recording.pk).update(
            duration=1.5, sample_rate=44100, channels=2, bitrate=1411200
        )
        response = self.client.get(
            reverse("annotator:recording_detail", args=[recording.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "1.50 s")
        self.assertContains(response, "44100 Hz")
        self.assertContains(response, "1411200 bps")

    def test_users_only_see_own_recordings(self):
        other = User.objects.create_user("other", password="test-pass-123")
        other.groups.add(Group.objects.get(name=GROUP_NAME))
        self._upload("mine.wav")
        other_client = Client()
        other_client.force_login(other)
        other_client.post(
            reverse("annotator:upload"),
            {"file": SimpleUploadedFile("theirs.wav", b"RIFF fake audio data", content_type="audio/wav")},
        )
        response = self.client.get(reverse("annotator:recording_list"))
        self.assertContains(response, "mine.wav")
        self.assertNotContains(response, "theirs.wav")
        theirs = Recording.objects.get(original_name="theirs.wav")
        response = self.client.get(reverse("annotator:recording_detail", args=[theirs.pk]))
        self.assertEqual(response.status_code, 404)

    def test_delete_selected(self):
        self._upload("a.wav")
        self._upload("b.wav")
        keep = Recording.objects.get(original_name="a.wav")
        drop = Recording.objects.get(original_name="b.wav")
        response = self.client.post(
            reverse("annotator:recording_list"),
            {"delete_selected": "", "selected": [str(drop.pk)]},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Recording.objects.filter(pk=keep.pk).exists())
        self.assertFalse(Recording.objects.filter(pk=drop.pk).exists())


class DefaultGroupTests(TestCase):
    def test_default_group_exists_after_migrate(self):
        self.assertTrue(Group.objects.filter(name=GROUP_NAME).exists())

    def test_default_group_is_idempotent(self):
        from .apps import create_default_group

        create_default_group(sender=None)
        self.assertEqual(Group.objects.filter(name=GROUP_NAME).count(), 1)
