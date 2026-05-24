# yt-tape-ripper

Save YouTube mixes, albums, and compilations locally.

This tool fetches the video description through RapidAPI, extracts timestamps from it, download audio and splits it into MP3 files. The video thumbnail is saved alongside the tracks as `cover.jpg`.

## Requirements

- Python 3.11+
- `ffmpeg` in `PATH`
- RapidAPI key for the [YouTube Media Downloader](https://rapidapi.com/DataFanatic/api/youtube-media-downloader) provider
- `pipx` for  installation into OS

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
pipx install .
```

## Quick Start

```bash
yt-tape-ripper "<YT_TARGET_URL>" --api-key "<YOUR_API_KEY>"
```

## Output

By default, files are saved to:

```text
downloads/<YT_VIDEO_TITLE>/
```

The folder will contain:

```text
cover.jpg
description.txt
metadata.json
01 - Track name.mp3
02 - Track name.mp3
...
```

If the description does not contain timestamps, the whole audio will be saved as a single MP3 file.

## Options

Available options:

- `--api-key` RapidAPI key. Required.
- `--output` output directory. Defaults to `downloads`.
- `--request-timeout` network request timeout in seconds. Defaults to `30`.
- `--keep-source` keep the downloaded source audio file next to the MP3 segments.

## Timestamps

Timestamps are read from the video description. Lines like these are supported:

```text
00:00 Intro
01:23 First track
04:56 Second track
1:02:10 Outro
```

Each timestamp becomes the start of a segment. The segment ends at the next timestamp, or at the end of the audio.
