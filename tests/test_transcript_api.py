"""Unit tests for youtube-transcript-api-suprsonic (1.x, 0.6.x, TikTok URLs, free-first fallback, errors)."""

from __future__ import annotations

import io
import json
import urllib.error
from email.message import Message
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from youtube_transcript_api_suprsonic import (
    FetchedTranscript,
    FetchedTranscriptSnippet,
    InvalidVideoId,
    NoTranscriptFound,
    SuprsonicError,
    TranscriptsDisabled,
    VideoUnavailable,
    YouTubeTranscriptApi,
    __version__,
)


class _FakeResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._raw = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None


def _ok_captions(language: str = "en", automatic: bool = False) -> dict[str, Any]:
    return {
        "success": True,
        "data": {
            "title": "Me at the zoo",
            "captions_languages": [language, "es"],
            "captions": {
                "language": language,
                "automatic": automatic,
                "transcript": "All right, so here we are in front of the elephants.",
                "lines": [
                    {"start": 1.2, "end": 3.7, "text": "All right, so here we are"},
                    {"start": 3.7, "end": 6.1, "text": "in front of the elephants."},
                ],
            },
        },
        "credits_used": 1,
    }


def test_the_key_a_sign_in_left_on_this_machine_is_used(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("SUPRSONIC_API_KEY", raising=False)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    with pytest.raises(SuprsonicError, match="uvx suprsonic login"):
        YouTubeTranscriptApi().fetch("jNQXAC9IVRw")
    (tmp_path / "suprsonic").mkdir()
    (tmp_path / "suprsonic" / "key").write_text("omk_saved\n", encoding="utf-8")
    sent: list[str] = []

    def fake_urlopen(req: Any, timeout: float = 0) -> _FakeResponse:
        del timeout
        sent.append(req.get_header("Authorization"))
        return _FakeResponse(_ok_captions())

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        YouTubeTranscriptApi().fetch("jNQXAC9IVRw")
        monkeypatch.setenv("SUPRSONIC_API_KEY", "omk_set_by_hand")
        YouTubeTranscriptApi().fetch("jNQXAC9IVRw")
    assert sent == ["Bearer omk_saved", "Bearer omk_set_by_hand"]


def test_fetch_1x_and_get_transcript_06x(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPRSONIC_API_KEY", "omk_test_key")
    seen: list[tuple[str, dict[str, Any], str]] = []

    def fake_urlopen(req: Any, timeout: float = 0) -> _FakeResponse:
        del timeout
        seen.append((req.full_url, json.loads(req.data.decode("utf-8")), req.get_header("User-agent")))
        return _FakeResponse(_ok_captions("en", automatic=False))

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        fetched = YouTubeTranscriptApi().fetch("jNQXAC9IVRw", languages=("en",))
        assert isinstance(fetched, FetchedTranscript)
        assert len(fetched) == 2
        assert fetched[0] == FetchedTranscriptSnippet(text="All right, so here we are", start=1.2, duration=2.5)
        assert fetched.language_code == "en"
        assert fetched.is_generated is False
        assert fetched.to_raw_data()[1] == {"text": "in front of the elephants.", "start": 3.7, "duration": 2.4}

        legacy = YouTubeTranscriptApi.get_transcript("https://youtu.be/jNQXAC9IVRw", languages=("en",))
        assert legacy[0]["text"] == "All right, so here we are"

    assert seen[0][0] == "https://suprsonic.ai/v1/video/info"
    assert seen[0][1] == {
        "url": "https://www.youtube.com/watch?v=jNQXAC9IVRw",
        "captions": "en",
        "caption_times": True,
    }
    assert seen[0][2] == f"youtube-transcript-api-suprsonic/{__version__}"


def test_language_fallback_and_missing_captions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPRSONIC_API_KEY", "omk_test_key")
    asked: list[str] = []

    def fake_urlopen(req: Any, timeout: float = 0) -> _FakeResponse:
        del timeout
        body = json.loads(req.data.decode("utf-8"))
        asked.append(body["captions"])
        if body["captions"] == "fr":
            return _FakeResponse({"success": True, "data": {"captions": None, "captions_languages": ["es", "en-US"]}})
        return _FakeResponse(_ok_captions("en-US", automatic=True))

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        fetched = YouTubeTranscriptApi().fetch("jNQXAC9IVRw", languages=("fr", "de", "en"))
        assert fetched.language_code == "en-US"
        assert fetched.is_generated is True
    # Skipped "de" locally without an extra API call because captions_languages had ["es", "en-US"].
    assert asked == ["fr", "en-US"]

    with patch(
        "urllib.request.urlopen",
        return_value=_FakeResponse({"success": True, "data": {"captions": None, "captions_languages": []}}),
    ):
        with pytest.raises(TranscriptsDisabled):
            YouTubeTranscriptApi().fetch("jNQXAC9IVRw")

    with patch(
        "urllib.request.urlopen",
        return_value=_FakeResponse({"success": True, "data": {"captions": None, "captions_languages": ["ja"]}}),
    ):
        with pytest.raises(NoTranscriptFound):
            YouTubeTranscriptApi().fetch("jNQXAC9IVRw", languages=("fr", "de"))


def test_list_transcripts_and_tiktok_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPRSONIC_API_KEY", "omk_test_key")
    calls = 0

    def fake_urlopen(req: Any, timeout: float = 0) -> _FakeResponse:
        nonlocal calls
        del timeout
        calls += 1
        body = json.loads(req.data.decode("utf-8"))
        assert body["url"] == "https://www.tiktok.com/@nasa/video/7722259756647288077"
        return _FakeResponse(_ok_captions("en", automatic=True))

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        tl = YouTubeTranscriptApi().list("https://www.tiktok.com/@nasa/video/7722259756647288077")
        tr = tl.find_generated_transcript(["en"])
        fetched = tr.fetch()
        assert len(fetched) == 2
        # Original track was prefetched during list(), so fetch() made no second HTTP call.
        assert calls == 1


def test_free_first_fallback_on_ip_block(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPRSONIC_API_KEY", "omk_test_key")

    class _BlockedFree:
        def fetch(self, video_id: str, languages: Any = ("en",), preserve_formatting: bool = False) -> Any:
            del video_id, languages, preserve_formatting
            raise RuntimeError("IpBlocked")

    monkeypatch.setattr(YouTubeTranscriptApi, "first", _BlockedFree)
    with patch("urllib.request.urlopen", return_value=_FakeResponse(_ok_captions("en"))):
        fetched = YouTubeTranscriptApi().fetch("jNQXAC9IVRw")
        assert len(fetched) == 2


def test_errors_402_unavailable_and_invalid_id(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SUPRSONIC_API_KEY", "omk_test_key")

    with pytest.raises(InvalidVideoId):
        YouTubeTranscriptApi().fetch("not-a-valid-id")

    # The answer as the API gives it: the refusal is under "error", and its links stand past the first 400 characters.
    pay = "https://suprsonic.ai/api/subscription/pack-pay/signed"
    refusal = {
        "type": "https://api.o-mega.ai/errors/insufficient-credits", "title": "Insufficient Suprsonic API credits", "status": 402,
        "detail": "This call needs 1 credit, and your Suprsonic account has no credits left.",
        "alternative_action": f"Keep going now: $9 buys 500 credits once, with no subscription, at {pay}", "payment_url": pay,
    }
    err_body = json.dumps({"success": False, "data": None, "error": refusal}).encode("utf-8")
    http_402 = urllib.error.HTTPError("https://suprsonic.ai/v1/video/info", 402, "Payment Required", Message(), io.BytesIO(err_body))
    with patch("urllib.request.urlopen", side_effect=http_402):
        with pytest.raises(SuprsonicError) as exc_info:
            YouTubeTranscriptApi().fetch("jNQXAC9IVRw")
        assert exc_info.value.status == 402
        assert str(exc_info.value) == f"Suprsonic HTTP 402: {refusal['detail']} {refusal['alternative_action']}"

    with patch(
        "urllib.request.urlopen",
        return_value=_FakeResponse({"success": False, "error": {"detail": "Video unavailable", "error_category": "content_access"}}),
    ):
        with pytest.raises(VideoUnavailable):
            YouTubeTranscriptApi().fetch("jNQXAC9IVRw")
