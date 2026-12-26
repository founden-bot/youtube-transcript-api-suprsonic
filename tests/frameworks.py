"""Programs that read YouTube transcripts with the free library, as they are installed from PyPI, on this machine twice:
alone, and after install(). Run by .github/workflows/frameworks.yml on a cloud server; uses SUPRSONIC_API_KEY's credits.

    python tests/frameworks.py langchain|agno|crewai|open-webui|the-library
"""

from __future__ import annotations

import logging
import os
import sys
import time
from importlib.metadata import version
from pathlib import Path
from typing import Any, Callable

VIDEOS = ["jNQXAC9IVRw", "aircAruvnKk", "UF8uR6Z6KLc"]


def langchain(url: str) -> str:
    from langchain_community.document_loaders import YoutubeLoader

    return "".join(document.page_content for document in YoutubeLoader.from_youtube_url(url, language=["en"]).load())


def agno(url: str) -> str:
    from agno.tools.youtube import YouTubeTools

    said = YouTubeTools().get_youtube_video_captions(url)
    if said.startswith("Error"):
        raise RuntimeError(said)
    return said


def crewai(url: str) -> str:
    from crewai_tools.rag.loaders.youtube_video_loader import YoutubeVideoLoader
    from crewai_tools.rag.source_content import SourceContent

    return YoutubeVideoLoader().load(SourceContent(url)).content


def open_webui(url: str) -> str:
    from open_webui.retrieval.loaders.youtube import YoutubeLoader

    return "".join(document.page_content for document in YoutubeLoader(url).load())


def the_library(url: str) -> str:
    from youtube_transcript_api import YouTubeTranscriptApi

    return " ".join(line.text for line in YouTubeTranscriptApi().fetch(url[-11:]))


PROGRAMS: dict[str, tuple[Callable[[str], str], str]] = {
    "langchain": (langchain, "langchain-community"),
    "agno": (agno, "agno"),
    "crewai": (crewai, "crewai-tools"),
    "open-webui": (open_webui, "open-webui"),
    "the-library": (the_library, "youtube-transcript-api"),
}


def read(program: Callable[[str], str], video: str) -> tuple[bool, str]:
    began = time.monotonic()
    try:
        text = program(f"https://www.youtube.com/watch?v={video}")
    except Exception as error:
        why = " ".join(str(error).split())
        return False, f"{type(error).__name__}: {why[:110]}"
    return bool(text.strip()), f"{len(text):,} characters in {time.monotonic() - began:.0f} s" if text.strip() else "nothing"


def main() -> int:
    program, package = PROGRAMS[sys.argv[1]]
    alone = [read(program, video) for video in VIDEOS]

    import youtube_transcript_api_suprsonic

    logging.basicConfig()
    logging.getLogger("youtube_transcript_api_suprsonic").setLevel(logging.INFO)
    youtube_transcript_api_suprsonic.install()
    helped = [read(program, video) for video in VIDEOS]

    name = f"{package} {version(package)}"
    rows = [f"| {name} | {v} | {a[1].replace('|', '/')} | {h[1].replace('|', '/')} |" for v, a, h in zip(VIDEOS, alone, helped)]
    table = "\n".join(["| Program | Video | As it is | After install() |", "|---|---|---|---|", *rows, ""])
    print(table)
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        Path(summary).write_text(table, encoding="utf-8")
    return 0 if all(worked for worked, _ in helped) else 1


if __name__ == "__main__":
    sys.exit(main())
