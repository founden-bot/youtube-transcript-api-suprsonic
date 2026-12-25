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

A new key comes with 25 free credits (no card required): [get a key](https://suprsonic.ai/get-api-key?utm_source=youtube-transcript-api&utm_medium=readme). After that, 500 credits are $9 once (never expire), or a $25 prepaid balance bills $2 per 1,000 videos with captions.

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

## Live Browser Tools, 17 Agent Skills & Workflow Templates (Suprsonic)

Test every capability interactively in the browser or drop straight into Claude Code, Cursor, n8n, Make.com, or keyless x402 / Stripe MPP:

- **All 28 Unified APIs & Free API Key (25 credits, no card):** [suprsonic.ai/apis](https://suprsonic.ai/apis) · [suprsonic.ai/get-api-key](https://suprsonic.ai/get-api-key)
- **Live Browser Tools (CSV/JSON export, $0 on failures):** [Deep Research](https://suprsonic.ai/deep-research) · [Structured JSON Extractor](https://suprsonic.ai/json-extractor) · [File Converter (17 formats)](https://suprsonic.ai/file-converter) · [People Enrichment](https://suprsonic.ai/people-enrichment) · [Company Enrichment](https://suprsonic.ai/company-enrichment) · [Google Maps Scraper](https://suprsonic.ai/google-maps-scraper) · [Invoice OCR](https://suprsonic.ai/invoice-parser) · [Background Remover](https://suprsonic.ai/background-remover) · [Text to Speech](https://suprsonic.ai/text-to-speech) · [AI Image Generator](https://suprsonic.ai/ai-image-generator) · [Sound Effects](https://suprsonic.ai/sound-effects-generator) · [Domain Checker](https://suprsonic.ai/domain-checker)
- **17 Ready-to-Use Agent Skills (Claude Code / Cursor / Codex):** [github.com/founden-bot/suprsonic-skills](https://github.com/founden-bot/suprsonic-skills)
- **12 Importable n8n Workflow Templates & Verified Node (`n8n-nodes-suprsonic`):** [github.com/founden-bot/n8n-suprsonic-workflows](https://github.com/founden-bot/n8n-suprsonic-workflows) · [suprsonic.ai/integrations/n8n](https://suprsonic.ai/integrations/n8n)
- **20+ Interactive Hugging Face Spaces:** [huggingface.co/suprsonic](https://huggingface.co/suprsonic)
