# youtube-transcript-api-suprsonic

Drop-in replacement for [youtube-transcript-api](https://pypi.org/project/youtube-transcript-api/) that works on cloud servers (AWS, GCP, Azure, Vercel, Render, Docker, GitHub Actions) without residential proxies or cookies.

Code that worked on your laptop stops on a server with:

```
youtube_transcript_api._errors.IpBlocked: YouTube is blocking requests from your IP
youtube_transcript_api._errors.RequestBlocked: YouTube is blocking requests from your IP
```

Swap one import line and keep the rest of your code (or keep every import and add [one line](#free-first-suprsonic-only-when-blocked), which also reaches LangChain, CrewAI, Agno and Open WebUI):

```diff
- from youtube_transcript_api import YouTubeTranscriptApi
+ from youtube_transcript_api_suprsonic import YouTubeTranscriptApi
```

```python
from youtube_transcript_api_suprsonic import YouTubeTranscriptApi

ytt = YouTubeTranscriptApi()
transcript = ytt.fetch("jNQXAC9IVRw", languages=("en",))

for snippet in transcript:
    print(f"{snippet.start:.1f}s: {snippet.text}")
```

Both `youtube-transcript-api` **1.x** (`YouTubeTranscriptApi().fetch(...)`, `.list(...)`, `FetchedTranscript`, `FetchedTranscriptSnippet`, `.to_raw_data()`) and **0.6.x** (`YouTubeTranscriptApi.get_transcript(...)`, `.list_transcripts(...)`) are supported, along with full YouTube and TikTok video URLs. Zero dependencies, Python 3.10+.

Captions are read through [Suprsonic's video-info API](https://suprsonic.ai/apis/video-info?utm_source=youtube-transcript-api&utm_medium=readme) (**1 credit per video, 0 credits when a video has no captions**, or **$2 per 1,000 videos** from a prepaid balance). You can also try a YouTube or TikTok link in your browser without an account at [suprsonic.ai/youtube-transcript](https://suprsonic.ai/youtube-transcript?utm_source=youtube-transcript-api&utm_medium=readme) or [suprsonic.ai/tiktok-transcript](https://suprsonic.ai/tiktok-transcript?utm_source=youtube-transcript-api&utm_medium=readme).

## Install

```bash
pip install youtube-transcript-api-suprsonic
uvx suprsonic login   # shows one link: open it and allow the key, which is then kept on this machine
```

Or set a key you made by hand: `export SUPRSONIC_API_KEY=omk_...`. A new key comes with 25 free credits (no card required): [get a key](https://suprsonic.ai/get-api-key?utm_source=youtube-transcript-api&utm_medium=readme). After that, 500 credits are $9 once (valid for 12 months), 2,500 credits are $29, the [Pro Annual Pass](https://suprsonic.ai/get-api-key?buy_pack=annual_pro_290&utm_source=youtube-transcript-api&utm_medium=readme) is $290 once for 24,000 credits valid for 12 months (+17% bonus), or a $25 prepaid balance bills $2 per 1,000 videos with captions. Test live with zero signup in the [Suprsonic API Playground](https://suprsonic.ai/playground?utm_source=youtube-transcript-api&utm_medium=readme) or read [Developer Briefs](https://suprsonic.ai/briefs?utm_source=youtube-transcript-api&utm_medium=readme).

## Why cloud servers fail (measured)

On 23 December 2026 we tested six free YouTube transcript libraries across eight GitHub Actions cloud machines on eight public videos (64 video attempts each). The best free library succeeded on 6 of 64 attempts (all on the same video); Suprsonic returned all 64. Full public test and data: [founden-bot/youtube-transcripts-measured](https://github.com/founden-bot/youtube-transcripts-measured) and [why YouTube transcripts work locally but not on a server](https://suprsonic.ai/articles/youtube-transcript-works-locally-not-on-server?utm_source=youtube-transcript-api&utm_medium=readme).

**If your code only runs from a home IP, use the free `youtube-transcript-api` directly.**

## Free first, Suprsonic only when blocked

```python
import youtube_transcript_api_suprsonic

youtube_transcript_api_suprsonic.install()
```

One call, once, anywhere before the first transcript is read. From then on the free `youtube-transcript-api` itself (1.0 or newer) tries first in the whole process, and only what YouTube refuses is read through Suprsonic. Your imports stay as they are, and so do its classes and exceptions. A video without captions, a private one or an age-restricted one is YouTube's real answer and is left alone.

### Inside CrewAI, Agno, LangChain, Open WebUI and other programs

They import `youtube-transcript-api` themselves, so there is no import of yours to swap. `install()` reaches them too:

```python
import youtube_transcript_api_suprsonic
from agno.tools.youtube import YouTubeTools

youtube_transcript_api_suprsonic.install()
print(YouTubeTools().get_youtube_video_captions("https://www.youtube.com/watch?v=aircAruvnKk"))
```

Measured on 26 December 2026 on one of GitHub's cloud machines, which YouTube blocks. Each program read the same three videos as installed from PyPI, then once more after `install()`:

| Program | As it is | After `install()` |
|---|---|---|
| LangChain `YoutubeLoader` (langchain-community 0.4.2) | 0 of 3, `IpBlocked` | 3 of 3 |
| Agno `YouTubeTools` (agno 3.3.6) | 0 of 3 | 3 of 3 |
| CrewAI `YoutubeVideoLoader` (crewai-tools 1.15.54) | 0 of 3 | 3 of 3 |
| Open WebUI `YoutubeLoader` (open-webui 0.14.3) | 0 of 3, "YouTube blocked the transcript request" | 3 of 3 |
| youtube-transcript-api 1.2.6 on its own | 0 of 3, `RequestBlocked` | 3 of 3 |

One transcript took 7 to 34 seconds, the free try included. The test is [tests/frameworks.py](https://github.com/founden-bot/youtube-transcript-api-suprsonic/blob/main/tests/frameworks.py), and its workflow runs in a fork with a key of your own.

### Programs whose code is not yours

Start them through this package and `install()` is done for them. A command, a module or a file:

```bash
python -m youtube_transcript_api_suprsonic open-webui serve
python -m youtube_transcript_api_suprsonic -m your_package.server --port 8000
python -m youtube_transcript_api_suprsonic their_script.py
```

It reaches the process it starts. A server that starts separate worker processes needs `install()` in the module those workers import.

### What it costs then

Nothing for a transcript YouTube gives. A refused one is 1 credit, and 1 more when the program wants another language than the first one read. The log `youtube_transcript_api_suprsonic` names every video it read (`INFO`), and says why when it could not (`WARNING`): your program then gets YouTube's own error, as without this package.

Prefer it only in your own code? Swap the import as above and set `YouTubeTranscriptApi.first = youtube_transcript_api.YouTubeTranscriptApi`.

## TikTok URLs and whole channels

You can also pass a full TikTok URL (use `languages=("original",)` for the spoken language):

```python
transcript = YouTubeTranscriptApi().fetch(
    "https://www.tiktok.com/@nasa/video/7722259756647288077",
    languages=("original",),
)
```

For a whole YouTube channel, playlist, or TikTok account as one file, use [suprsonic.ai/youtube-channel-transcripts](https://suprsonic.ai/youtube-channel-transcripts?utm_source=youtube-transcript-api&utm_medium=readme) or [suprsonic.ai/tiktok-profile-transcripts](https://suprsonic.ai/tiktok-profile-transcripts?utm_source=youtube-transcript-api&utm_medium=readme).

## License

MIT. Made by [Suprsonic](https://suprsonic.ai/?utm_source=youtube-transcript-api&utm_medium=readme). Not affiliated with YouTube, TikTok, or the maintainers of `youtube-transcript-api`.

## Run in Docker (`linux/amd64` & `linux/arm64`)

Fetch YouTube or TikTok captions (plain text, timestamped JSON, or SRT) from any cloud server, CI runner, or RAG pipeline without residential proxies:

```bash
docker run --rm -e SUPRSONIC_API_KEY="omk_your_key" \
  suprsonicai/youtube-transcript dQw4w9WgXcQ --format json
```

- **Docker Hub:** `suprsonicai/youtube-transcript:latest`
- **GHCR:** `ghcr.io/founden-bot/youtube-transcript-api-suprsonic:latest`
- **Web transcript tool:** [suprsonic.ai/youtube-transcript](https://suprsonic.ai/youtube-transcript?utm_source=dockerhub&utm_medium=youtube_transcript)
- **Free API key (25 credits, no card):** [suprsonic.ai/get-api-key](https://suprsonic.ai/get-api-key?utm_source=dockerhub&utm_medium=youtube_transcript)
- **Pro Annual Pass ($290 for 24,000 credits valid for 12 months):** [suprsonic.ai/get-api-key?buy_pack=annual_pro_290](https://suprsonic.ai/get-api-key?buy_pack=annual_pro_290&utm_source=dockerhub&utm_medium=youtube_transcript)

## 1-Click Login, Official MCP OCI Containers & Self-Serve Pricing

- **1-click terminal login (saves `~/.config/suprsonic/key`, 25 free credits, no card):** `uvx suprsonic login`
- **Multi-arch Docker & Official MCP Registry OCI:** `docker run --rm suprsonicai/youtube-transcript` (plus `docker run --rm -i suprsonicai/video-mcp-server` with 1-click in-chat device login)
- **Scale on Stripe (failed calls cost $0):** [Start 7-day Pro trial ($0 today, then $29/mo)](https://suprsonic.ai/app/subscription?plan=pro&sent_by=youtube_transcript_api&screen_hint=signup) | [$9 Starter Pack (500 cr)](https://suprsonic.ai/get-api-key?buy_pack=starter_500&utm_source=github&utm_medium=youtube_transcript_api) | [$29 Developer Pack (2,500 cr)](https://suprsonic.ai/get-api-key?buy_pack=dev_29&utm_source=github&utm_medium=youtube_transcript_api) | [$290 Pro Annual Pass (24,000 cr)](https://suprsonic.ai/get-api-key?buy_pack=annual_pro_290&utm_source=github&utm_medium=youtube_transcript_api)
