# youtube-transcript-api-suprsonic

Drop-in replacement for [youtube-transcript-api](https://pypi.org/project/youtube-transcript-api/) that works on cloud servers (AWS, GCP, Azure, Vercel, Render, Docker, GitHub Actions) without residential proxies or cookies.

Code that worked on your laptop stops on a server with:

```
youtube_transcript_api._errors.IpBlocked: YouTube is blocking requests from your IP
youtube_transcript_api._errors.RequestBlocked: YouTube is blocking requests from your IP
```

Swap one import line and keep the rest of your code:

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

Captions are read through [Suprsonic's video-info API](https://suprsonic.ai/apis/video-info?utm_source=youtube-transcript-api&utm_medium=readme) (**1 credit per video, 0 credits when a video has no captions**, or **$2 per 1,000 videos** from a non-expiring prepaid balance). You can also try a YouTube or TikTok link in your browser without an account at [suprsonic.ai/youtube-transcript](https://suprsonic.ai/youtube-transcript?utm_source=youtube-transcript-api&utm_medium=readme) or [suprsonic.ai/tiktok-transcript](https://suprsonic.ai/tiktok-transcript?utm_source=youtube-transcript-api&utm_medium=readme).

## Install

```bash
pip install youtube-transcript-api-suprsonic
export SUPRSONIC_API_KEY=omk_...
```

A new key comes with 25 free credits (no card required): [get a key](https://suprsonic.ai/get-api-key?utm_source=youtube-transcript-api&utm_medium=readme). After that, 500 credits are $9 once (never expire), 2,500 credits are $29, the [Pro Annual Pass](https://suprsonic.ai/get-api-key?buy_pack=annual_pro_290&utm_source=youtube-transcript-api&utm_medium=readme) is $290 once for 24,000 non-expiring credits (+17% bonus), or a $25 prepaid balance bills $2 per 1,000 videos with captions. Test live with zero signup in the [Suprsonic API Playground](https://suprsonic.ai/playground?utm_source=youtube-transcript-api&utm_medium=readme) or read [Developer Briefs](https://suprsonic.ai/briefs?utm_source=youtube-transcript-api&utm_medium=readme).

## Why cloud servers fail (measured)

On 23 December 2026 we tested six free YouTube transcript libraries across eight GitHub Actions cloud machines on eight public videos (64 video attempts each). The best free library succeeded on 6 of 64 attempts (all on the same video); Suprsonic returned all 64. Full public test and data: [founden-bot/youtube-transcripts-measured](https://github.com/founden-bot/youtube-transcripts-measured) and [why YouTube transcripts work locally but not on a server](https://suprsonic.ai/articles/youtube-transcript-works-locally-not-on-server?utm_source=youtube-transcript-api&utm_medium=readme).

**If your code only runs from a home IP, use the free `youtube-transcript-api` directly.**

## Free first, Suprsonic only when blocked

Hand over the free `YouTubeTranscriptApi` class once and it runs first. When YouTube blocks the server's IP, the same call falls back to Suprsonic automatically:

```python
import youtube_transcript_api
from youtube_transcript_api_suprsonic import YouTubeTranscriptApi

YouTubeTranscriptApi.first = youtube_transcript_api.YouTubeTranscriptApi

transcript = YouTubeTranscriptApi().fetch("jNQXAC9IVRw")
```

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
- **Pro Annual Pass ($290 for 24,000 non-expiring credits):** [suprsonic.ai/get-api-key?buy_pack=annual_pro_290](https://suprsonic.ai/get-api-key?buy_pack=annual_pro_290&utm_source=dockerhub&utm_medium=youtube_transcript)

## 1-Click Login, Official MCP OCI Containers & Self-Serve Pricing

- **1-click terminal login (saves `~/.config/suprsonic/key`, 25 free credits, no card):** `uvx suprsonic login`
- **Multi-arch Docker & Official MCP Registry OCI:** `docker run --rm suprsonicai/youtube-transcript` (plus `docker run --rm -i suprsonicai/video-mcp-server` with 1-click in-chat device login)
- **Scale on Stripe (failed calls cost $0):** [Start 7-day Pro trial ($0 today, then $29/mo)](https://suprsonic.ai/app/subscription?plan=pro&sent_by=youtube_transcript_api&screen_hint=signup) | [$9 Starter Pack (500 cr)](https://suprsonic.ai/get-api-key?buy_pack=starter_500&utm_source=github&utm_medium=youtube_transcript_api) | [$29 Developer Pack (2,500 cr)](https://suprsonic.ai/get-api-key?buy_pack=dev_29&utm_source=github&utm_medium=youtube_transcript_api) | [$290 Pro Annual Pass (24,000 cr)](https://suprsonic.ai/get-api-key?buy_pack=annual_pro_290&utm_source=github&utm_medium=youtube_transcript_api)
