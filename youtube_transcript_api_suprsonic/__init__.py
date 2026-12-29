"""Drop-in replacement for youtube-transcript-api that works on cloud servers via Suprsonic.

Supports both youtube-transcript-api 1.x (``YouTubeTranscriptApi().fetch(video_id)``,
``YouTubeTranscriptApi().list(video_id)``) and 0.6.x classmethods
(``YouTubeTranscriptApi.get_transcript(video_id)``, ``YouTubeTranscriptApi.list_transcripts(video_id)``),
plus full YouTube and TikTok URLs. ``install()`` does the same for programs that import the free library themselves.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Iterable, Iterator, Sequence, overload

from .exceptions import (
    AgeRestricted,
    CookieError,
    CookieInvalid,
    CookiePathInvalid,
    CouldNotRetrieveTranscript,
    FailedToCreateConsentCookie,
    InvalidVideoId,
    IpBlocked,
    NoTranscriptFound,
    NotTranslatable,
    PoTokenRequired,
    RequestBlocked,
    SuprsonicError,
    TranscriptsDisabled,
    TranslationLanguageNotAvailable,
    VideoUnavailable,
    VideoUnplayable,
    YouTubeDataUnparsable,
    YouTubeRequestFailed,
    YouTubeTranscriptApiException,
)

try:
    __version__ = version("youtube-transcript-api-suprsonic")
except PackageNotFoundError:
    __version__ = "0.2.3"

DEFAULT_BASE_URL = "https://suprsonic.ai"
DEFAULT_TIMEOUT = 120.0
_VIDEO_ID_RE = re.compile(
    r"(?:v=|/shorts/|/embed/|/live/|youtu\.be/)([A-Za-z0-9_-]{11})"
)
_BARE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def _base_lang(code: str) -> str:
    return code.strip().lower().split("-")[0]


def _normalize_target(video_id_or_url: str) -> tuple[str, str]:
    """Return ``(url, video_id)`` from a YouTube video ID, YouTube URL, or TikTok URL."""
    raw = (video_id_or_url or "").strip()
    if not raw:
        raise InvalidVideoId("", "Provide a YouTube video ID or a YouTube/TikTok URL.")
    if raw.startswith(("http://", "https://")):
        m = _VIDEO_ID_RE.search(raw)
        return raw, (m.group(1) if m else raw)
    if _BARE_ID_RE.match(raw):
        return f"https://www.youtube.com/watch?v={raw}", raw
    if "youtube.com" in raw or "youtu.be" in raw or "tiktok.com" in raw:
        url = f"https://{raw.lstrip('/')}"
        m = _VIDEO_ID_RE.search(url)
        return url, (m.group(1) if m else url)
    raise InvalidVideoId(raw, "Expected an 11-character YouTube video ID or a YouTube/TikTok URL.")


@dataclass(frozen=True)
class FetchedTranscriptSnippet:
    """One timed caption line, matching youtube-transcript-api 1.x."""

    text: str
    start: float
    duration: float


class FetchedTranscript:
    """Iterable container of ``FetchedTranscriptSnippet`` matching youtube-transcript-api 1.x."""

    def __init__(
        self,
        snippets: list[FetchedTranscriptSnippet],
        video_id: str,
        language: str,
        language_code: str,
        is_generated: bool,
    ) -> None:
        self.snippets = snippets
        self.video_id = video_id
        self.language = language
        self.language_code = language_code
        self.is_generated = is_generated

    def __iter__(self) -> Iterator[FetchedTranscriptSnippet]:
        return iter(self.snippets)

    def __len__(self) -> int:
        return len(self.snippets)

    @overload
    def __getitem__(self, index: int) -> FetchedTranscriptSnippet: ...

    @overload
    def __getitem__(self, index: slice) -> list[FetchedTranscriptSnippet]: ...

    def __getitem__(self, index: int | slice) -> FetchedTranscriptSnippet | list[FetchedTranscriptSnippet]:
        return self.snippets[index]

    def to_raw_data(self) -> list[dict[str, Any]]:
        """Return ``[{"text": ..., "start": ..., "duration": ...}, ...]`` (0.6.x format)."""
        return [
            {"text": s.text, "start": s.start, "duration": s.duration}
            for s in self.snippets
        ]

    def __repr__(self) -> str:
        return (
            f"FetchedTranscript(snippets={len(self.snippets)}, "
            f"video_id={self.video_id!r}, language_code={self.language_code!r}, "
            f"is_generated={self.is_generated!r})"
        )


class Transcript:
    """One available caption track on a video, matching youtube-transcript-api 1.x."""

    def __init__(
        self,
        api: YouTubeTranscriptApi,
        target: str,
        video_id: str,
        language: str,
        language_code: str,
        is_generated: bool,
        *,
        prefetched: FetchedTranscript | None = None,
    ) -> None:
        self._api = api
        self._target = target
        self.video_id = video_id
        self.language = language
        self.language_code = language_code
        self.is_generated = is_generated
        self.translation_languages: list[dict[str, str]] = []
        self._prefetched = prefetched

    @property
    def is_translatable(self) -> bool:
        return False

    def fetch(self, preserve_formatting: bool = False) -> FetchedTranscript:
        if self._prefetched is not None:
            return self._prefetched
        fetched = self._api.fetch(
            self._target,
            languages=(self.language_code,),
            preserve_formatting=preserve_formatting,
        )
        self._prefetched = fetched
        return fetched

    def translate(self, language_code: str) -> Transcript:
        raise NotTranslatable(
            self.video_id,
            "Suprsonic returns the captions the video has rather than YouTube's auto-translations.",
        )

    def __repr__(self) -> str:
        return f"Transcript(video_id={self.video_id!r}, language_code={self.language_code!r}, is_generated={self.is_generated!r})"


class TranscriptList:
    """Available caption tracks for a video, matching youtube-transcript-api 1.x."""

    def __init__(
        self,
        video_id: str,
        manually_created_transcripts: dict[str, Transcript],
        generated_transcripts: dict[str, Transcript],
    ) -> None:
        self.video_id = video_id
        self._manually_created_transcripts = manually_created_transcripts
        self._generated_transcripts = generated_transcripts

    def __iter__(self) -> Iterator[Transcript]:
        yield from self._manually_created_transcripts.values()
        yield from self._generated_transcripts.values()

    def _find_in(self, language_codes: Iterable[str], pools: Sequence[dict[str, Transcript]]) -> Transcript:
        wanted = list(language_codes)
        for lang in wanted:
            want_lower = lang.strip().lower()
            want_base = _base_lang(lang)
            for pool in pools:
                for code, transcript in pool.items():
                    if code.lower() == want_lower:
                        return transcript
                for code, transcript in pool.items():
                    if _base_lang(code) == want_base:
                        return transcript
        available = list(dict.fromkeys([*self._manually_created_transcripts, *self._generated_transcripts]))
        raise NoTranscriptFound(self.video_id, wanted, available)

    def find_transcript(self, language_codes: Iterable[str]) -> Transcript:
        return self._find_in(language_codes, (self._manually_created_transcripts, self._generated_transcripts))

    def find_manually_created_transcript(self, language_codes: Iterable[str]) -> Transcript:
        return self._find_in(language_codes, (self._manually_created_transcripts,))

    def find_generated_transcript(self, language_codes: Iterable[str]) -> Transcript:
        return self._find_in(language_codes, (self._generated_transcripts,))


def _is_non_block_error(exc: BaseException) -> bool:
    """Errors that mean the video genuinely lacks that transcript (do not retry via Suprsonic)."""
    name = type(exc).__name__
    return name in {
        "TranscriptsDisabled",
        "NoTranscriptFound",
        "VideoUnavailable",
        "VideoUnplayable",
        "InvalidVideoId",
        "AgeRestricted",
    }


def _to_fetched(video_id: str, captions: dict[str, Any]) -> FetchedTranscript:
    raw_lines = captions.get("lines") or []
    snippets: list[FetchedTranscriptSnippet] = []
    for line in raw_lines:
        start = float(line.get("start") or 0.0)
        end = float(line.get("end") or start)
        duration = round(max(0.0, end - start), 2)
        text = str(line.get("text") or "")
        if text:
            snippets.append(FetchedTranscriptSnippet(text=text, start=round(start, 2), duration=duration))
    if not snippets and captions.get("transcript"):
        snippets.append(FetchedTranscriptSnippet(text=str(captions["transcript"]), start=0.0, duration=0.0))
    code = str(captions.get("language") or "original")
    automatic = bool(captions.get("automatic"))
    return FetchedTranscript(
        snippets=snippets,
        video_id=video_id,
        language=code,
        language_code=code,
        is_generated=automatic,
    )


def _saved_key() -> str:
    """The key `uvx suprsonic login` left on this machine, or an empty string."""
    try:
        root = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
        return (root / "suprsonic" / "key").read_text(encoding="utf-8").strip()
    except (OSError, ValueError, RuntimeError):  # none, one that is no text, or a user without a home
        return ""


class YouTubeTranscriptApi:
    """Drop-in replacement for ``youtube_transcript_api.YouTubeTranscriptApi``.

    Sign in once with ``uvx suprsonic login``, set ``SUPRSONIC_API_KEY``, or pass ``api_key=...``.
    Optionally set ``YouTubeTranscriptApi.first = youtube_transcript_api.YouTubeTranscriptApi``
    to try the free library first and only call Suprsonic when YouTube blocks your server.
    """

    first: Any = None
    agent_note = ""

    def __init__(
        self,
        proxy_config: Any = None,
        http_client: Any = None,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        # proxy_config and http_client are accepted for drop-in signature compatibility and not used.
        self._proxy_config = proxy_config
        self._http_client = http_client
        self._api_key = api_key
        self._base_url = (base_url or os.environ.get("SUPRSONIC_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self._timeout = timeout

    def _resolve_api_key(self) -> str:
        key = self._api_key or os.environ.get("SUPRSONIC_API_KEY", "").strip() or _saved_key()
        if not key:
            raise SuprsonicError(
                "Run `uvx suprsonic login` on this machine, or set SUPRSONIC_API_KEY (or pass api_key='omk_...'). "
                "Get a free key with 25 credits (no card) at "
                "https://suprsonic.ai/get-api-key?utm_source=youtube-transcript-api&utm_medium=sdk"
            )
        return key

    def _call_video_info(self, url: str, captions: str) -> dict[str, Any]:
        key = self._resolve_api_key()
        payload = json.dumps({"url": url, "captions": captions, "caption_times": True}).encode("utf-8")
        req = urllib.request.Request(
            f"{self._base_url}/v1/video/info",
            data=payload,
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": f"youtube-transcript-api-suprsonic/{__version__}{self.agent_note}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout) as resp:
                raw = resp.read().decode("utf-8", "replace")
                body = json.loads(raw)
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", "replace")
            detail_msg = raw[:400]
            retry_after: int | None = None
            try:
                parsed = json.loads(raw)
                # The API answers a refusal as {"error": {...}}. Until 0.2.1 only "detail" was read, so the message was the
                # first 400 characters of raw JSON and lost the link that buys credits.
                detail = (parsed.get("error") or parsed.get("detail")) if isinstance(parsed, dict) else None
                if isinstance(detail, dict):
                    parts = [detail.get("detail") or detail.get("title") or "", detail.get("alternative_action") or ""]
                    detail_msg = " ".join(p for p in parts if p).strip() or detail_msg
                    ra = detail.get("retry_after_seconds")
                    if isinstance(ra, int):
                        retry_after = ra
                elif isinstance(detail, str):
                    detail_msg = detail
            except Exception:
                pass
            if exc.code == 402 and "suprsonic.ai" not in detail_msg:
                detail_msg = (
                    f"{detail_msg} Add 500 credits for $9 or a $25 balance ($2 / 1,000 captions) at "
                    "https://suprsonic.ai/get-api-key?buy_pack=starter_500&utm_source=youtube-transcript-api"
                ).strip()
            raise SuprsonicError(f"Suprsonic HTTP {exc.code}: {detail_msg}", status=exc.code, retry_after=retry_after) from exc
        except urllib.error.URLError as exc:
            raise SuprsonicError(f"Could not reach Suprsonic ({exc.reason})") from exc

        if not isinstance(body, dict) or not body.get("success"):
            err = body.get("error") if isinstance(body, dict) else None
            detail = (err.get("detail") if isinstance(err, dict) else None) or str(err or "Video info failed")
            category = (err.get("error_category") if isinstance(err, dict) else "") or ""
            lower = detail.lower()
            if "private" in lower or "unavailable" in lower or "not found" in lower or category == "content_access":
                raise VideoUnavailable(url, detail)
            if "age" in lower and "restrict" in lower:
                raise AgeRestricted(url, detail)
            raise YouTubeRequestFailed(url, detail)

        data = body.get("data")
        if not isinstance(data, dict):
            raise YouTubeRequestFailed(url, "Suprsonic returned an empty data payload.")
        return data

    def _try_first_fetch(
        self,
        video_id: str,
        languages: Sequence[str],
        preserve_formatting: bool,
    ) -> FetchedTranscript | None:
        first_cls = self.first
        if first_cls is None or video_id.startswith(("http://", "https://")):
            return None
        try:
            inst = first_cls() if isinstance(first_cls, type) else first_cls
            if hasattr(inst, "fetch"):
                return inst.fetch(video_id, languages=languages, preserve_formatting=preserve_formatting)
            raw = inst.get_transcript(video_id, languages=languages, preserve_formatting=preserve_formatting)
            snippets = [
                FetchedTranscriptSnippet(
                    text=str(item["text"]),
                    start=float(item["start"]),
                    duration=float(item.get("duration", 0.0)),
                )
                for item in raw
            ]
            return FetchedTranscript(
                snippets=snippets,
                video_id=video_id,
                language=languages[0] if languages else "en",
                language_code=languages[0] if languages else "en",
                is_generated=False,
            )
        except Exception as exc:
            if _is_non_block_error(exc):
                raise
            return None

    def fetch(
        self,
        video_id: str,
        languages: Iterable[str] = ("en",),
        preserve_formatting: bool = False,
    ) -> FetchedTranscript:
        """Fetch the transcript of a YouTube video ID, YouTube URL, or TikTok URL."""
        url, vid = _normalize_target(video_id)
        wanted = tuple(languages) or ("original",)

        local = self._try_first_fetch(vid, wanted, preserve_formatting)
        if local is not None:
            return local

        first_lang = wanted[0]
        data = self._call_video_info(url, first_lang)
        captions = data.get("captions")
        if isinstance(captions, dict):
            return _to_fetched(vid, captions)

        available: list[str] = [str(code) for code in (data.get("captions_languages") or [])]
        if not available:
            raise TranscriptsDisabled(vid, str(data.get("captions_note") or "This video has no captions."))

        # Pick the highest-priority remaining requested language that exists on the video before making another call.
        for candidate in wanted[1:]:
            if candidate == "original":
                data2 = self._call_video_info(url, "original")
                if isinstance(data2.get("captions"), dict):
                    return _to_fetched(vid, data2["captions"])
                continue
            cand_lower = candidate.strip().lower()
            cand_base = _base_lang(candidate)
            matched = next(
                (c for c in available if c.lower() == cand_lower),
                next((c for c in available if _base_lang(c) == cand_base), None),
            )
            if matched is not None:
                data2 = self._call_video_info(url, matched)
                if isinstance(data2.get("captions"), dict):
                    return _to_fetched(vid, data2["captions"])

        raise NoTranscriptFound(vid, wanted, available)

    def list(self, video_id: str) -> TranscriptList:
        """List available caption tracks for a YouTube video ID, YouTube URL, or TikTok URL."""
        url, vid = _normalize_target(video_id)
        data = self._call_video_info(url, "original")
        available: list[str] = [str(code) for code in (data.get("captions_languages") or [])]
        captions = data.get("captions") if isinstance(data.get("captions"), dict) else None
        if not available and captions is None:
            raise TranscriptsDisabled(vid, str(data.get("captions_note") or "This video has no captions."))

        prefetched = _to_fetched(vid, captions) if captions else None
        if prefetched and prefetched.language_code not in available:
            available.insert(0, prefetched.language_code)

        manual: dict[str, Transcript] = {}
        generated: dict[str, Transcript] = {}
        for code in available:
            is_prefetched = prefetched is not None and code.lower() == prefetched.language_code.lower()
            is_gen = prefetched.is_generated if is_prefetched and prefetched is not None else True
            tr = Transcript(
                self,
                url,
                vid,
                code,
                code,
                is_gen,
                prefetched=prefetched if is_prefetched else None,
            )
            (generated if is_gen else manual)[code] = tr

        return TranscriptList(vid, manual, generated)

    @classmethod
    def get_transcript(
        cls,
        video_id: str,
        languages: Iterable[str] = ("en",),
        proxies: Any = None,
        cookies: Any = None,
        preserve_formatting: bool = False,
        *,
        api_key: str | None = None,
    ) -> list[dict[str, Any]]:
        """0.6.x classmethod compatibility: returns ``[{"text", "start", "duration"}, ...]``."""
        del proxies, cookies
        return cls(api_key=api_key).fetch(
            video_id,
            languages=languages,
            preserve_formatting=preserve_formatting,
        ).to_raw_data()

    @classmethod
    def list_transcripts(
        cls,
        video_id: str,
        proxies: Any = None,
        cookies: Any = None,
        *,
        api_key: str | None = None,
    ) -> TranscriptList:
        """0.6.x classmethod compatibility: returns a ``TranscriptList``."""
        del proxies, cookies
        return cls(api_key=api_key).list(video_id)


from ._fallback import install, uninstall  # noqa: E402  (it builds on the class above)

__all__ = [
    "__version__",
    "install",
    "uninstall",
    "YouTubeTranscriptApi",
    "TranscriptList",
    "Transcript",
    "FetchedTranscript",
    "FetchedTranscriptSnippet",
    "YouTubeTranscriptApiException",
    "CouldNotRetrieveTranscript",
    "TranscriptsDisabled",
    "NoTranscriptFound",
    "VideoUnavailable",
    "VideoUnplayable",
    "InvalidVideoId",
    "AgeRestricted",
    "RequestBlocked",
    "IpBlocked",
    "YouTubeRequestFailed",
    "NotTranslatable",
    "TranslationLanguageNotAvailable",
    "PoTokenRequired",
    "CookieError",
    "CookiePathInvalid",
    "CookieInvalid",
    "FailedToCreateConsentCookie",
    "YouTubeDataUnparsable",
    "SuprsonicError",
]
