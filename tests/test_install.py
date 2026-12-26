"""install(): the free library first, Suprsonic for what YouTube refused, with the free library's own classes and errors."""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import urllib.error
from io import BytesIO
from pathlib import Path
from typing import Any, Iterator

import pytest
import requests

free = pytest.importorskip("youtube_transcript_api")
from youtube_transcript_api import _errors, _transcripts  # noqa: E402

import youtube_transcript_api_suprsonic as suprsonic  # noqa: E402

VIDEO = "aircAruvnKk"
#: What the pretended video has: English spoken (automatic) and a German track somebody wrote.
TRACKS = {"en": True, "de": False}


class Wire:
    """Stands in for suprsonic.ai: answers from TRACKS and remembers what it was asked."""

    def __init__(self) -> None:
        self.asked: list[str] = []
        self.agents: list[str] = []
        self.tracks = dict(TRACKS)
        self.status = 200

    def __call__(self, request: Any, timeout: float = 0) -> Any:
        body = json.loads(request.data)
        assert body["url"] == f"https://www.youtube.com/watch?v={VIDEO}"
        self.asked.append(body["captions"])
        self.agents.append(request.get_header("User-agent"))
        if self.status != 200:
            raise urllib.error.HTTPError(request.full_url, self.status, "no", None, BytesIO(b'{"detail": "Out of credits."}'))  # type: ignore[arg-type]
        code = next(iter(self.tracks), None) if body["captions"] == "original" else body["captions"]
        if code in self.tracks:
            data: dict[str, Any] = {"captions": {"language": code, "automatic": self.tracks[code],
                                                 "lines": [{"start": 1.0, "end": 2.5, "text": f"words in {code}"}]}}
        else:
            data = {"captions": None, "captions_languages": list(self.tracks)}
        return BytesIO(json.dumps({"success": True, "data": data}).encode())


@pytest.fixture
def wire(monkeypatch: pytest.MonkeyPatch) -> Iterator[Wire]:
    wire = Wire()
    monkeypatch.setenv("SUPRSONIC_API_KEY", "omk_test")
    monkeypatch.setattr("urllib.request.urlopen", wire)
    suprsonic.install()
    yield wire
    suprsonic.uninstall()


def youtube_answers(monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    def refuse(self: Any, video_id: str) -> str:
        raise error

    monkeypatch.setattr(_transcripts.TranscriptListFetcher, "_fetch_video_html", refuse)


@pytest.fixture
def refused(monkeypatch: pytest.MonkeyPatch) -> Exception:
    error = _errors.IpBlocked(VIDEO)
    youtube_answers(monkeypatch, error)
    return error


def test_fetch_costs_one_call_and_returns_the_librarys_own_transcript(wire: Wire, refused: Exception) -> None:
    transcript = free.YouTubeTranscriptApi().fetch(VIDEO)
    assert isinstance(transcript, _transcripts.FetchedTranscript)
    assert transcript.to_raw_data() == [{"text": "words in en", "start": 1.0, "duration": 1.5}]
    assert (transcript.language_code, transcript.is_generated, wire.asked) == ("en", True, ["en"])
    assert wire.agents[0].endswith(" (install)")


def test_fetch_asks_for_the_language_that_is_wanted(wire: Wire, refused: Exception) -> None:
    assert free.YouTubeTranscriptApi().fetch(VIDEO, languages=["de", "en"]).language_code == "de"
    assert wire.asked == ["de"]


def test_fetch_takes_the_next_language_that_is_there(wire: Wire, refused: Exception) -> None:
    assert free.YouTubeTranscriptApi().fetch(VIDEO, languages=(c for c in ("nl", "fr", "de-AT"))).language_code == "de"
    assert wire.asked == ["nl", "de"]  # "fr" is not asked for: the first answer said what there is


def test_list_then_find_as_langchain_does(wire: Wire, refused: Exception) -> None:
    tracks = free.YouTubeTranscriptApi().list(VIDEO)
    assert isinstance(tracks, _transcripts.TranscriptList)
    assert tracks.find_transcript(["en"]).fetch()[0].text == "words in en"
    assert wire.asked == ["original"]
    german = tracks.find_transcript(["de"])
    assert isinstance(german, _transcripts.Transcript)
    assert german.fetch()[0].text == "words in de"
    assert wire.asked == ["original", "de"]
    assert [track.language_code for track in tracks] == ["de", "en"]
    assert "words" not in str(tracks)


def test_only_written_or_only_automatic_captions(wire: Wire, refused: Exception) -> None:
    tracks = free.YouTubeTranscriptApi().list(VIDEO)
    with pytest.raises(_errors.NoTranscriptFound):
        tracks.find_manually_created_transcript(["en"])
    assert tracks.find_manually_created_transcript(["en", "de"]).language_code == "de"
    assert tracks.find_generated_transcript(["en"]).language_code == "en"


def test_the_librarys_own_errors(wire: Wire, refused: Exception) -> None:
    with pytest.raises(_errors.NoTranscriptFound):
        free.YouTubeTranscriptApi().fetch(VIDEO, languages=["nl"])
    with pytest.raises(_errors.NotTranslatable):
        free.YouTubeTranscriptApi().list(VIDEO).find_transcript(["en"]).translate("fr")
    wire.tracks = {}
    with pytest.raises(_errors.TranscriptsDisabled):
        free.YouTubeTranscriptApi().list(VIDEO)


@pytest.mark.parametrize("error", [_errors.TranscriptsDisabled(VIDEO), _errors.VideoUnavailable(VIDEO), _errors.AgeRestricted(VIDEO)])
def test_a_real_answer_of_youtube_stands(wire: Wire, monkeypatch: pytest.MonkeyPatch, error: Exception) -> None:
    youtube_answers(monkeypatch, error)
    with pytest.raises(type(error)):
        free.YouTubeTranscriptApi().fetch(VIDEO)
    assert wire.asked == []


@pytest.mark.parametrize("status", [401, 402, 500])
def test_the_refusal_comes_back_when_suprsonic_cannot_help(wire: Wire, refused: Exception, status: int, caplog: pytest.LogCaptureFixture) -> None:
    wire.status = status
    with caplog.at_level(logging.WARNING), pytest.raises(_errors.IpBlocked) as caught:
        free.YouTubeTranscriptApi().fetch(VIDEO)
    assert caught.value is refused
    assert "Out of credits." in caplog.text


def test_without_a_key_the_refusal_comes_back_and_the_log_says_where_to_get_one(
    wire: Wire, refused: Exception, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.delenv("SUPRSONIC_API_KEY")
    with pytest.raises(_errors.IpBlocked):
        free.YouTubeTranscriptApi().fetch(VIDEO)
    assert wire.asked == []
    assert "https://suprsonic.ai/get-api-key" in caplog.text


class Answer:
    def __init__(self, text: str, status_code: int = 200) -> None:
        self.text, self.status_code = text, status_code

    def raise_for_status(self) -> None:
        pass


class Session(requests.Session):
    def __init__(self, answer: Answer) -> None:
        super().__init__()
        self.answer = answer

    def get(self, url: Any, **kwargs: Any) -> Any:
        return self.answer


def track(answer: Answer, url: str = "https://www.youtube.com/api/timedtext?v=x") -> Any:
    return _transcripts.Transcript(Session(answer), VIDEO, url, "English", "en", False, [])


def test_words_youtube_gives_are_free(wire: Wire) -> None:
    read = track(Answer('<transcript><text start="0" dur="1">hello</text></transcript>')).fetch()
    assert [snippet.text for snippet in read] == ["hello"]
    assert wire.asked == []


@pytest.mark.parametrize("answer", [Answer(""), Answer("", 429)])
def test_a_language_youtube_lists_but_does_not_hand_over(wire: Wire, answer: Answer) -> None:
    assert track(answer).fetch()[0].text == "words in en"
    assert wire.asked == ["en"]


def test_a_translation_is_youtubes_own(wire: Wire) -> None:
    with pytest.raises(Exception):
        track(Answer(""), "https://www.youtube.com/api/timedtext?v=x&tlang=fr").fetch()
    assert wire.asked == []


def test_uninstall(monkeypatch: pytest.MonkeyPatch, wire: Wire, refused: Exception) -> None:
    suprsonic.install()
    suprsonic.uninstall()
    with pytest.raises(_errors.IpBlocked):
        free.YouTubeTranscriptApi().fetch(VIDEO)
    assert wire.asked == []


PROGRAM = """
import sys
from youtube_transcript_api import _transcripts
print(_transcripts.TranscriptListFetcher.fetch.__module__, __name__, sys.argv[1:])
"""


@pytest.mark.parametrize("how", ["file", "module"])
def test_run_a_program_that_is_not_yours(tmp_path: Path, how: str) -> None:
    (tmp_path / "theirs.py").write_text(PROGRAM)
    run = [sys.executable, "-m", "youtube_transcript_api_suprsonic", *(["theirs.py"] if how == "file" else ["-m", "theirs"]), "a", "b"]
    out = subprocess.run(run, cwd=tmp_path, capture_output=True, text=True, timeout=60)
    assert out.stdout.strip() == "youtube_transcript_api_suprsonic._fallback __main__ ['a', 'b']", out.stderr


def test_run_an_installed_command() -> None:
    run = [sys.executable, "-m", "youtube_transcript_api_suprsonic"]
    assert "usage" in subprocess.run([*run, "youtube_transcript_api", "--help"], capture_output=True, text=True, timeout=60).stdout
    missing = subprocess.run([*run, "no-such-command"], capture_output=True, text=True, timeout=60)
    assert missing.returncode == 2 and "no-such-command" in missing.stderr
