import json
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


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class RecordingListSortTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("tester", password="test-pass-123")
        cls.user.groups.add(Group.objects.get(name=GROUP_NAME))
        cls.superuser = User.objects.create_superuser(
            "admin", email="admin@example.com", password="test-pass-123"
        )
        cls.other = User.objects.create_user("other", password="test-pass-123")
        cls.other.groups.add(Group.objects.get(name=GROUP_NAME))

    def setUp(self):
        from django.utils import timezone

        base = timezone.now()
        Recording.objects.bulk_create(
            [
                Recording(
                    file="recordings/zeta.wav",
                    owner=self.other,
                    original_name="zeta.wav",
                    uploaded_at=base - timezone.timedelta(days=2),
                ),
                Recording(
                    file="recordings/Alpha.wav",
                    owner=self.user,
                    original_name="Alpha.wav",
                    uploaded_at=base - timezone.timedelta(days=1),
                ),
                Recording(
                    file="recordings/mike.wav",
                    owner=self.user,
                    original_name="mike.wav",
                    uploaded_at=base,
                ),
            ]
        )

    def _names(self, response):
        return [r.original_name for r in response.context["recordings"]]

    def test_default_sort_is_date_descending(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("annotator:recording_list"))
        self.assertEqual(
            self._names(response), ["mike.wav", "Alpha.wav", "zeta.wav"]
        )

    def test_sort_by_name_case_insensitive(self):
        self.client.force_login(self.superuser)
        response = self.client.get(
            reverse("annotator:recording_list"), {"sort": "name", "order": "asc"}
        )
        self.assertEqual(
            self._names(response), ["Alpha.wav", "mike.wav", "zeta.wav"]
        )
        response = self.client.get(
            reverse("annotator:recording_list"), {"sort": "name", "order": "desc"}
        )
        self.assertEqual(
            self._names(response), ["zeta.wav", "mike.wav", "Alpha.wav"]
        )

    def test_sort_by_date_ascending(self):
        self.client.force_login(self.superuser)
        response = self.client.get(
            reverse("annotator:recording_list"), {"sort": "date", "order": "asc"}
        )
        self.assertEqual(
            self._names(response), ["zeta.wav", "Alpha.wav", "mike.wav"]
        )

    def test_sort_by_user_superuser_only(self):
        self.client.force_login(self.superuser)
        response = self.client.get(
            reverse("annotator:recording_list"), {"sort": "user", "order": "asc"}
        )
        names = self._names(response)
        # "other" sorts before "tester"; the two "tester" rows tie
        self.assertEqual(names[0], "zeta.wav")
        self.assertEqual(sorted(names[1:]), ["Alpha.wav", "mike.wav"])
        self.assertContains(response, "sort=user")

        self.client.force_login(self.user)
        response = self.client.get(
            reverse("annotator:recording_list"), {"sort": "user", "order": "asc"}
        )
        # falls back to the default date-descending sort
        self.assertEqual(
            self._names(response), ["mike.wav", "Alpha.wav"]
        )
        self.assertNotIn("user", response.context["sort_links"])

    def test_invalid_sort_falls_back_to_default(self):
        self.client.force_login(self.superuser)
        response = self.client.get(
            reverse("annotator:recording_list"),
            {"sort": "file__path;DROP", "order": "sideways"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self._names(response), ["mike.wav", "Alpha.wav", "zeta.wav"]
        )

    def test_sort_preserved_after_delete(self):
        self.client.force_login(self.superuser)
        drop = Recording.objects.get(original_name="mike.wav")
        response = self.client.post(
            reverse("annotator:recording_list") + "?sort=name&order=asc",
            {"delete_selected": "", "selected": [str(drop.pk)]},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"], "/recordings/?sort=name&order=asc"
        )


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class FileNameXssTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("tester", password="test-pass-123")
        cls.user.groups.add(Group.objects.get(name=GROUP_NAME))

    def setUp(self):
        self.client.force_login(self.user)

    def test_malicious_file_name_is_escaped(self):
        payload = "<img src=x onerror=alert(1)>.wav"
        self.client.post(
            reverse("annotator:upload"),
            {
                "file": SimpleUploadedFile(
                    payload, b"RIFF fake audio data", content_type="audio/wav"
                )
            },
        )
        recording = Recording.objects.get()
        list_response = self.client.get(reverse("annotator:recording_list"))
        detail_response = self.client.get(
            reverse("annotator:recording_detail", args=[recording.pk])
        )
        for response in (list_response, detail_response):
            self.assertNotContains(response, payload)
        self.assertContains(
            list_response, "&lt;img src=x onerror=alert(1)&gt;.wav"
        )


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class RecordingTagsEditTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("tester", password="test-pass-123")
        cls.user.groups.add(Group.objects.get(name=GROUP_NAME))
        cls.other = User.objects.create_user("other", password="test-pass-123")
        cls.other.groups.add(Group.objects.get(name=GROUP_NAME))

    def setUp(self):
        self.client.force_login(self.user)
        self.recording = Recording.objects.create(
            file="recordings/song.wav", owner=self.user, original_name="song.wav"
        )
        Recording.objects.filter(pk=self.recording.pk).update(
            tags={"TIT2": "Old Title"}
        )
        self.url = reverse("annotator:recording_tags_edit", args=[self.recording.pk])

    def _post(self, payload, raw=None):
        body = raw if raw is not None else json.dumps(payload)
        return self.client.post(self.url, body, content_type="application/json")

    def test_post_updates_tags_and_returns_card_html(self):
        response = self._post({"tags": {"TIT2": "Dawn Chorus", "TPE1": "Blackbird"}})
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response["Content-Type"])
        self.assertContains(response, "Dawn Chorus")
        self.assertContains(response, "Blackbird")
        self.assertContains(response, 'id="tagsCard"')
        self.recording.refresh_from_db()
        self.assertEqual(
            self.recording.tags, {"TIT2": "Dawn Chorus", "TPE1": "Blackbird"}
        )

    def test_post_invalid_json_returns_400(self):
        response = self._post(None, raw="not json at all")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())

    def test_post_non_object_tags_returns_400(self):
        response = self._post({"tags": ["not", "a", "dict"]})
        self.assertEqual(response.status_code, 400)

    def test_get_not_allowed(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)

    def test_other_user_cannot_edit(self):
        self.client.force_login(self.other)
        response = self._post({"tags": {}})
        self.assertEqual(response.status_code, 404)
        self.recording.refresh_from_db()
        self.assertEqual(self.recording.tags, {"TIT2": "Old Title"})

    def test_detail_page_renders_inline_edit_form(self):
        response = self.client.get(
            reverse("annotator:recording_detail", args=[self.recording.pk])
        )
        self.assertContains(response, 'id="editTagsForm"')
        self.assertContains(response, 'id="tagsFormEdit"')
        self.assertNotContains(response, 'id="tagsEdit"')
        self.assertContains(response, '<input type="hidden" class="tag-key" value="TIT2">')
        self.assertContains(response, "TIT2 - Title")
        self.assertNotContains(response, "<option")
        self.assertContains(response, 'id="tag-choices"')
        self.assertContains(response, "Old Title")


class SaveAudioMetadataTests(TestCase):
    def test_returns_false_for_missing_file(self):
        from .audio_metadata import save_audio_metadata

        self.assertFalse(save_audio_metadata("/nonexistent/file.wav", {"TIT2": "x"}))

    def test_returns_false_for_unparseable_file(self):
        import os

        from .audio_metadata import save_audio_metadata

        path = os.path.join(TEST_MEDIA_ROOT, "fake.wav")
        with open(path, "wb") as fh:
            fh.write(b"RIFF fake audio data")
        self.assertFalse(save_audio_metadata(path, {"TIT2": "x"}))


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class RecordingTagsEditFileSyncTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("tester", password="test-pass-123")
        cls.user.groups.add(Group.objects.get(name=GROUP_NAME))

    def test_save_response_reports_file_write(self):
        self.client.force_login(self.user)
        recording = Recording.objects.create(
            file="recordings/song.wav", owner=self.user, original_name="song.wav"
        )
        url = reverse("annotator:recording_tags_edit", args=[recording.pk])
        response = self.client.post(
            url,
            json.dumps({"tags": {"TIT2": "Dawn Chorus"}}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        # fake wav cannot be parsed by mutagen, so the file write fails
        # gracefully while the DB update still succeeds
        self.assertEqual(response["X-File-Saved"], "0")
        recording.refresh_from_db()
        self.assertEqual(recording.tags, {"TIT2": "Dawn Chorus"})


class SaveAudioMetadataRoundTripTests(TestCase):
    def _make_wav(self, name="real.wav"):
        import os
        import wave

        path = os.path.join(TEST_MEDIA_ROOT, name)
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 800)
        return path

    def test_tags_written_to_and_read_from_file(self):
        from .audio_metadata import read_audio_metadata, save_audio_metadata

        path = self._make_wav()
        self.assertTrue(save_audio_metadata(path, {"TIT2": "Dawn Chorus", "TPE1": "Blackbird"}))
        self.assertEqual(
            read_audio_metadata(path)["tags"],
            {"TIT2": "Dawn Chorus", "TPE1": "Blackbird"},
        )

    def test_second_save_replaces_tags(self):
        from .audio_metadata import read_audio_metadata, save_audio_metadata

        path = self._make_wav("real2.wav")
        save_audio_metadata(path, {"TIT2": "Old", "TPE1": "A"})
        self.assertTrue(save_audio_metadata(path, {"TIT2": "New"}))
        self.assertEqual(read_audio_metadata(path)["tags"], {"TIT2": "New"})


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class DarwinCoreCardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("tester", password="test-pass-123")
        cls.user.groups.add(Group.objects.get(name=GROUP_NAME))

    def setUp(self):
        self.client.force_login(self.user)
        self.recording = Recording.objects.create(
            file="recordings/song.wav", owner=self.user, original_name="song.wav"
        )
        Recording.objects.filter(pk=self.recording.pk).update(
            tags={"TIT2": "Dawn Chorus", "dwc:scientificName": "Turdus merula"}
        )

    def test_detail_page_shows_dwc_card(self):
        response = self.client.get(
            reverse("annotator:recording_detail", args=[self.recording.pk])
        )
        self.assertContains(response, 'id="dwcCard"')
        self.assertContains(response, "Darwin Core")
        self.assertContains(response, "Scientific name")
        self.assertContains(response, "Turdus merula")
        # dwc tags must not leak into the File Tags card's rows
        from .templatetags.recording_tags import recording_tags

        self.recording.refresh_from_db()
        context = recording_tags(self.recording)
        self.assertEqual(context["tag_rows"], [("Title", "Dawn Chorus")])
        self.assertEqual(
            context["dwc_items"], [("dwc:scientificName", "Scientific name", "Turdus merula")]
        )

    def test_pulldown_includes_dwc_terms(self):
        response = self.client.get(
            reverse("annotator:recording_detail", args=[self.recording.pk])
        )
        self.assertContains(response, "dwc:scientificName")

    def test_dwc_tag_survives_file_roundtrip_as_txxx(self):
        import os
        import wave

        from .audio_metadata import read_audio_metadata, save_audio_metadata

        path = os.path.join(TEST_MEDIA_ROOT, "dwc.wav")
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(8000)
            w.writeframes(b"\x00\x00" * 800)
        self.assertTrue(
            save_audio_metadata(path, {"dwc:scientificName": "Turdus merula"})
        )
        # read back through the TXXX unwrap: plain dwc: key, not TXXX:...
        self.assertEqual(
            read_audio_metadata(path)["tags"],
            {"dwc:scientificName": "Turdus merula"},
        )


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class ScopedTagSaveTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("tester", password="test-pass-123")
        cls.user.groups.add(Group.objects.get(name=GROUP_NAME))

    def test_dwc_scoped_save_preserves_id3_tags(self):
        self.client.force_login(self.user)
        recording = Recording.objects.create(
            file="recordings/song.wav", owner=self.user, original_name="song.wav"
        )
        Recording.objects.filter(pk=recording.pk).update(
            tags={"TIT2": "Dawn Chorus", "dwc:scientificName": "Turdus merula"}
        )
        url = reverse("annotator:recording_tags_edit", args=[recording.pk])
        response = self.client.post(
            url,
            json.dumps({"tags": {"dwc:scientificName": "Turdus philomelos"}, "scope": "dwc:"}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="tagsCard"')
        self.assertContains(response, 'id="dwcCard"')
        recording.refresh_from_db()
        self.assertEqual(
            recording.tags,
            {"TIT2": "Dawn Chorus", "dwc:scientificName": "Turdus philomelos"},
        )

    def test_file_tags_card_save_preserves_dwc_tags(self):
        self.client.force_login(self.user)
        recording = Recording.objects.create(
            file="recordings/song.wav", owner=self.user, original_name="song.wav"
        )
        Recording.objects.filter(pk=recording.pk).update(
            tags={"TIT2": "Dawn Chorus", "dwc:scientificName": "Turdus merula"}
        )
        url = reverse("annotator:recording_tags_edit", args=[recording.pk])
        # File Tags card submits scope="" with only non-dwc rows
        response = self.client.post(
            url,
            json.dumps({"tags": {"TIT2": "New Title"}, "scope": ""}),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        recording.refresh_from_db()
        self.assertEqual(
            recording.tags,
            {"TIT2": "New Title", "dwc:scientificName": "Turdus merula"},
        )
