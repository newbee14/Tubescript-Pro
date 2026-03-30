# TubeScript Pro

YouTube transcript extraction, multi-person speaker diarization, and translation — from a single video or an entire playlist.

## Features

- **Transcript Extraction** — Download transcripts from any YouTube video or playlist (supports auto-generated captions in multiple languages)
- **Multi-Person Speaker Diarization** — Automatically identify and label speakers as Person1, Person2, Person3, etc. using an LLM
- **Translation** — Translate transcripts to any target language
- **Interactive CLI** — Terminal-based interface that guides you through each step
- **Resumable** — Already-downloaded and already-processed files are skipped on re-run

## Project Structure

```
├── .env                  # API keys and config (create from .env.example)
├── .env.example          # Template for .env
├── requirements.txt      # Python dependencies
├── src/
│   ├── __main__.py       # Entry point
│   ├── cli.py            # Interactive CLI
│   ├── config.py         # Loads .env settings
│   ├── diarize.py        # Speaker diarization + translation via LLM
│   ├── playlist.py       # YouTube playlist extraction (yt-dlp)
│   ├── scrape_video.py   # Transcript fetching (youtube-transcript-api)
│   ├── url_utils.py      # URL parsing (playlist vs single video)
│   └── writer.py         # File writing utilities
├── transcripts/          # Raw downloaded transcripts
└── transcripts_processed/# Diarized / translated output
```

## Setup

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd <repo-dir>
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure API keys

Copy the example env file and fill in your LLM API credentials:

```bash
cp .env.example .env
```

Edit `.env`:

```env
LLM_API_BASE_URL=https://your-api-gateway-url.com
LLM_API_KEY=your-api-key-here
LLM_MODEL=claude-sonnet-4-20250514
LLM_MAX_OUTPUT_TOKENS=16384
```

> **Note:** Diarization and translation require LLM access. Transcript download works without it.
> For local LLM access, you can use [Ollama](https://ollama.com). Set `LLM_API_BASE_URL=http://localhost:11434/v1` and `LLM_MODEL` to your preferred local model (e.g. `llama3`).

## Usage

Run the tool from the project root:

```bash
python -m tubescript_pro
```

The CLI will walk you through:

```
=======================================================
  TubeScript Pro
  Extract, Diarize & Translate YouTube transcripts
=======================================================

Enter YouTube URL (playlist or single video): https://youtube.com/playlist?list=...
Output directory for transcripts [./transcripts]:

Detected: Playlist
  Playlist: Money Matters (93 videos)
  Downloading: 100%|██████████| 93/93

  ✓ 93 transcript(s) downloaded → transcripts/Money Matters

Would you like to perform Speaker Diarization? [y/N]: y
Would you like to translate the transcripts? [y/N]: y
Target language for translation (e.g. English, Hindi, Spanish) [English]:

Starting Speaker Diarization + Translation to English...
Output directory for processed files [./transcripts_processed]:
  Processing: 100%|██████████| 93/93

All done!
```

### Single video

You can also pass a single video URL:

```
Enter YouTube URL (playlist or single video): https://www.youtube.com/watch?v=abc123
```

### Output

- **Raw transcripts** → `transcripts/<Playlist Name>/001 - <video_id>.txt`
- **Processed files** → `transcripts_processed/<Playlist Name>/001 - <video_id>.txt`

Processed files have speaker labels:

```
Person1: Welcome to today's episode. We have a special guest joining us.

Person2: Thank you for having me. I'm excited to be here.

Person1: So tell us a bit about yourself.
```

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `LLM_API_BASE_URL` | Base URL for the LLM API gateway | *(required)* |
| `LLM_API_KEY` | API key / auth token | *(required)* |
| `LLM_MODEL` | Model identifier | `claude-sonnet-4-20250514` |
| `LLM_MAX_OUTPUT_TOKENS` | Max output tokens per LLM call | `16384` |
