"""Suprsonic behind the free library, for programs that call ``youtube_transcript_api`` themselves.

LangChain's ``YoutubeLoader``, LlamaIndex's reader, Agno's ``YouTubeTools`` and many others import the free library on
their own, so there is no import of yours to swap. ``install()`` lets the free library try first, in this whole process,
and reads only what YouTube refused through Suprsonic. What comes back is made of the free library's own classes, and
what fails raises its own exceptions, so a program's own handling of both keeps working.
"""

from __future__ import annotations

import logging
from contextvars import ContextVar
from typing import Any, Callable, Iterable, Iterator
from xml.etree.ElementTree import ParseError

from . import YouTubeTranscriptApi, _base_lang, _is_non_block_error, _to_fetched
from .exceptions import SuprsonicError, VideoUnavailable

log = logging.getLogger("youtube_transcript_api_suprsonic")

_wanted: ContextVar[str | None] = ContextVar("youtube_transcript_api_suprsonic_wanted", default=None)
_client: YouTubeTranscriptApi | None = None
_undo: list[Callable[[], None]] = []


class _Client(YouTubeTranscriptApi):
    agent_note = " (install)"


def install(api_key: str | None = None) -> None:
    """Let every program in this process that uses ``youtube_transcript_api`` fall back to Suprsonic when refused.

    Call it once, anywhere before the first transcript is read. It needs youtube-transcript-api 1.0 or newer. The key is ``SUPRSONIC_API_KEY`` unless you pass one.
    """
    global _client
    _client = _Client(api_key=api_key)
    if _undo:
        return

    import youtube_transcript_api as free
    from requests import RequestException, Session
    from youtube_transcript_api import _errors, _transcripts

    if not hasattr(free.YouTubeTranscriptApi, "fetch"):  # 0.6 calls a block "transcripts disabled": it cannot be told apart
        raise ImportError("install() needs youtube-transcript-api 1.0 or newer: pip install -U youtube-transcript-api")

    def refused(error: Exception) -> bool:
        if isinstance(error, _errors.CouldNotRetrieveTranscript):
            return not _is_non_block_error(error)
        # An answer without a transcript in it (an empty body), or a connection YouTube or a proxy cut off.
        return isinstance(error, (ParseError, RequestException))

    def ask(video_id: str, language: str, error: Exception) -> dict[str, Any]:
        """The video's captions from Suprsonic, or the free library's own error when there are none to be had."""
        assert _client is not None
        try:
            data = _client._call_video_info(f"https://www.youtube.com/watch?v={video_id}", language)
        except VideoUnavailable:
            raise _errors.VideoUnavailable(video_id) from error
        except Exception as why:
            text = str(why) if isinstance(why, SuprsonicError) else f"{type(why).__name__}: {why}"
            log.warning("%s was refused by YouTube (%s), and Suprsonic did not read it: %s", video_id, type(error).__name__, text)
            raise error from None
        log.info("%s was refused by YouTube (%s) and read through Suprsonic", video_id, type(error).__name__)
        return data

    class Track(_transcripts.Transcript):
        """One language of a video that YouTube refused. Its words are fetched when they are asked for."""

        def __init__(self, video_id: str, code: str, error: Exception, captions: dict[str, Any] | None = None) -> None:
            generated = bool(captions and captions.get("automatic"))
            super().__init__(Session(), video_id, f"https://www.youtube.com/watch?v={video_id}", code, code, generated, [])
            self._error, self._captions = error, captions

        def fetch(self, preserve_formatting: bool = False) -> Any:
            captions = self._captions or ask(self.video_id, self.language_code, self._error).get("captions")
            if not captions:
                raise self._error
            self._captions = captions
            read = _to_fetched(self.video_id, captions)
            return _transcripts.FetchedTranscript(
                snippets=[_transcripts.FetchedTranscriptSnippet(s.text, s.start, s.duration) for s in read],
                video_id=self.video_id,
                language=self.language,
                language_code=self.language_code,
                is_generated=self.is_generated,
            )

    class Tracks(_transcripts.TranscriptList):
        """The languages of a video that YouTube refused. One that is not known yet is asked for when it is looked for."""

        def __init__(self, video_id: str, language: str, error: Exception) -> None:
            super().__init__(video_id, {}, {}, [])
            self._error, self._all_known = error, False
            if self._ask(language) is None and not self._codes():
                raise _errors.TranscriptsDisabled(video_id) from error

        def _codes(self) -> list[str]:
            return [*self._manually_created_transcripts, *self._generated_transcripts]

        def _ask(self, language: str) -> Track | None:
            data = ask(self.video_id, language, self._error)
            captions = data.get("captions")
            if isinstance(captions, dict):
                track = Track(self.video_id, str(captions.get("language") or language), self._error, captions)
                pool = self._generated_transcripts if track.is_generated else self._manually_created_transcripts
                pool[track.language_code] = track
                return track
            self._all_known = True
            for code in data.get("captions_languages") or []:
                if code not in self._codes():
                    self._manually_created_transcripts[code] = Track(self.video_id, code, self._error)
            return None

        def _known(self, code: str) -> Track | None:
            tracks = {track.language_code.lower(): track for track in self}
            return tracks.get(code.lower()) or next((t for c, t in tracks.items() if _base_lang(c) == _base_lang(code)), None)

        def _look_for(self, codes: Iterable[str], fits: Callable[[Track], bool]) -> Track:
            codes = list(codes)
            for code in codes:
                track = self._known(code) or (None if self._all_known else self._ask(code))
                if track is not None and fits(track):
                    return track
            raise _errors.NoTranscriptFound(self.video_id, codes, self)

        def __iter__(self) -> Iterator[Any]:
            return iter([*self._manually_created_transcripts.values(), *self._generated_transcripts.values()])

        def find_transcript(self, language_codes: Iterable[str]) -> Any:
            return self._look_for(language_codes, lambda track: True)

        def find_manually_created_transcript(self, language_codes: Iterable[str]) -> Any:
            return self._look_for(language_codes, lambda track: not track.is_generated)

        def find_generated_transcript(self, language_codes: Iterable[str]) -> Any:
            return self._look_for(language_codes, lambda track: track.is_generated)

    def patch(owner: Any, name: str, make: Callable[[Any], Any]) -> None:
        own = getattr(owner, name)
        setattr(owner, name, make(own))
        _undo.append(lambda: setattr(owner, name, own))

    def listing(own: Any) -> Any:
        def fetch(self: Any, video_id: str, *args: Any, **kwargs: Any) -> Any:
            try:
                return own(self, video_id, *args, **kwargs)
            except Exception as error:
                if not refused(error):
                    raise
                return Tracks(video_id, _wanted.get() or "original", error)

        return fetch

    def words(own: Any) -> Any:
        def fetch(self: Any, preserve_formatting: bool = False) -> Any:
            try:
                return own(self, preserve_formatting=preserve_formatting)
            except Exception as error:
                if not refused(error) or "&tlang=" in self._url:  # Suprsonic does not have YouTube's translations
                    raise
                return Track(self.video_id, self.language_code, error).fetch()

        return fetch

    def with_language(own: Any) -> Any:
        def fetch(self: Any, video_id: str, languages: Iterable[str] = ("en",), *args: Any, **kwargs: Any) -> Any:
            languages = list(languages)
            token = _wanted.set(languages[0] if languages else None)
            try:
                return own(self, video_id, languages, *args, **kwargs)
            finally:
                _wanted.reset(token)

        return fetch

    patch(_transcripts.TranscriptListFetcher, "fetch", listing)
    patch(_transcripts.Transcript, "fetch", words)
    patch(free.YouTubeTranscriptApi, "fetch", with_language)


def uninstall() -> None:
    """Take ``install()`` back: the free library is as it was."""
    while _undo:
        _undo.pop()()
