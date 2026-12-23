"""Exception hierarchy matching youtube-transcript-api (1.x and 0.6.x)."""

from __future__ import annotations

from typing import Iterable, Optional


class YouTubeTranscriptApiException(Exception):
    """Base exception for all transcript retrieval errors."""


class CouldNotRetrieveTranscript(YouTubeTranscriptApiException):
    """Raised when a transcript cannot be retrieved for a video."""

    def __init__(self, video_id: str, cause: str = "") -> None:
        self.video_id = video_id
        self.cause = cause
        msg = f"Could not retrieve a transcript for the video {video_id}."
        if cause:
            msg = f"{msg} {cause}"
        super().__init__(msg)


class TranscriptsDisabled(CouldNotRetrieveTranscript):
    """Raised when a video has no captions in any language."""

    def __init__(self, video_id: str, cause: str = "Subtitles are disabled for this video.") -> None:
        super().__init__(video_id, cause)


class NoTranscriptFound(CouldNotRetrieveTranscript):
    """Raised when no transcript matches the requested languages."""

    def __init__(
        self,
        video_id: str,
        requested_language_codes: Iterable[str],
        available_languages: Iterable[str] = (),
    ) -> None:
        self.requested_language_codes = list(requested_language_codes)
        self.available_languages = list(available_languages)
        avail = ", ".join(self.available_languages) if self.available_languages else "none"
        cause = (
            f"No transcripts were found for any of the requested language codes: "
            f"{self.requested_language_codes}. Available: {avail}."
        )
        super().__init__(video_id, cause)


class VideoUnavailable(CouldNotRetrieveTranscript):
    """Raised when the video is private, deleted, or unavailable."""


class VideoUnplayable(CouldNotRetrieveTranscript):
    """Raised when the video cannot be played."""


class InvalidVideoId(CouldNotRetrieveTranscript):
    """Raised when the provided video ID or URL is invalid."""


class AgeRestricted(CouldNotRetrieveTranscript):
    """Raised when the video requires age verification."""


class RequestBlocked(CouldNotRetrieveTranscript):
    """Raised when YouTube refuses requests from the current IP."""


class IpBlocked(RequestBlocked):
    """Raised when YouTube blocks the current IP."""


class YouTubeRequestFailed(CouldNotRetrieveTranscript):
    """Raised when the upstream request fails."""


class NotTranslatable(CouldNotRetrieveTranscript):
    """Raised when translation is requested for a track that does not support it."""


class TranslationLanguageNotAvailable(CouldNotRetrieveTranscript):
    """Raised when the requested translation language is not available."""


class PoTokenRequired(CouldNotRetrieveTranscript):
    """Raised when YouTube requires a PO token."""


class CookieError(YouTubeTranscriptApiException):
    """Base cookie error kept for API compatibility."""


class CookiePathInvalid(CookieError):
    """Kept for API compatibility."""


class CookieInvalid(CookieError):
    """Kept for API compatibility."""


class FailedToCreateConsentCookie(CouldNotRetrieveTranscript):
    """Kept for API compatibility."""


class YouTubeDataUnparsable(CouldNotRetrieveTranscript):
    """Kept for API compatibility."""


class SuprsonicError(YouTubeTranscriptApiException):
    """Raised on Suprsonic API authentication, billing, or transport errors."""

    def __init__(self, message: str, *, status: Optional[int] = None, retry_after: Optional[int] = None) -> None:
        self.status = status
        self.retry_after = retry_after
        super().__init__(message)
