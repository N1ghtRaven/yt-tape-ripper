from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from urllib.parse import urlparse

from .chapters import parse_chapters
from .files import safe_filename
from .media import FfmpegError, split_to_mp3
from .progress import ProgressBar, Spinner
from .rapidapi import RapidApiClient, RapidApiError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="yt-tape-ripper",
        description="Save YouTube mixtapes and albums locally as MP3 track segments.",
    )
    parser.add_argument("url", help="YouTube video URL")
    parser.add_argument("-o", "--output", type=Path, default=Path("downloads"), help="Output root directory")
    parser.add_argument("--api-key", required=True, help="RapidAPI key")
    parser.add_argument("--request-timeout", type=int, default=30, help="Per-request network timeout in seconds")
    parser.add_argument("--keep-source", action="store_true", help="Keep the downloaded source audio next to MP3 files")
    args = parser.parse_args(argv)

    video_url = normalize_url(args.url)
    client = RapidApiClient(args.api_key, timeout=args.request_timeout)

    try:
        return run(video_url, args, client)
    except RapidApiError as exc:
        print(f"RapidAPI error: {exc}", file=sys.stderr)
        return 1
    except FfmpegError as exc:
        print(f"Media error: {exc}", file=sys.stderr)
        return 1


def run(video_url: str, args: argparse.Namespace, client: RapidApiClient) -> int:
    with Spinner(f"Fetching video metadata from {client.base_url}"):
        info = client.video_info(video_url)
    print(f"Fetched video metadata from {client.base_url}.")
    title = extract_first(info, "title", "videoTitle", "name") or "youtube-video"
    description = extract_first(info, "description", "desc", "videoDescription") or ""
    thumbnail_url = extract_thumbnail_url(info)
    duration = extract_duration(info)

    target_dir = args.output / safe_filename(title, fallback="youtube-video")
    target_dir.mkdir(parents=True, exist_ok=True)
    (target_dir / "metadata.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    (target_dir / "description.txt").write_text(description, encoding="utf-8")

    if thumbnail_url:
        print("Downloading thumbnail...")
        cover_progress = ProgressBar("Thumbnail")
        client.save_url(
            normalize_url(thumbnail_url),
            target_dir / "cover.jpg",
            on_progress=cover_progress.update,
        )
        cover_progress.finish()
    else:
        print("Thumbnail URL was not found in metadata; skipping cover.jpg.")

    chapters = parse_chapters(description)
    print(f"Found {len(chapters)} chapter timestamp(s).")

    with Spinner("Resolving audio download URL"):
        started = client.start_download(video_url)
    print("Resolved audio download URL.")
    source_path = target_dir / source_filename(started.filename)
    audio_progress = ProgressBar("Audio")
    client.save_download_file(started, source_path, on_progress=audio_progress.update)
    audio_progress.finish()

    print("Splitting to MP3...")
    mp3_files = split_to_mp3(source_path, chapters, target_dir, duration=duration)

    if not args.keep_source:
        source_path.unlink(missing_ok=True)

    print(f"Done. Saved {len(mp3_files)} MP3 file(s) to {target_dir}")
    return 0


def normalize_url(value: str) -> str:
    parsed = urlparse(value)
    if parsed.scheme in {"http", "https"} and parsed.netloc:
        return value
    if not parsed.scheme and parsed.netloc:
        return f"https:{value}"
    if not parsed.scheme and value:
        return f"https://{value}"
    return value


def source_filename(filename: str | None) -> str:
    if not filename:
        return "source.m4a"
    safe = filename.replace("/", "_").replace("\\", "_")
    return safe or "source.m4a"


def extract_first(data: dict, *keys: str) -> str | None:
    for candidate in iter_dicts(data):
        for key in keys:
            value = candidate.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return None


def extract_thumbnail_url(data: dict) -> str | None:
    direct = extract_first(data, "thumbnail", "thumbnailUrl", "thumbnail_url", "image", "cover")
    if direct:
        return direct

    for candidate in iter_dicts(data):
        thumbnails = candidate.get("thumbnails")
        if isinstance(thumbnails, list) and thumbnails:
            for item in reversed(thumbnails):
                if isinstance(item, dict):
                    url = extract_first(item, "url", "src")
                    if url:
                        return url
                if isinstance(item, str):
                    return item
    return None


def extract_duration(data: dict) -> int | None:
    for candidate in iter_dicts(data):
        value = candidate.get("duration") or candidate.get("lengthSeconds") or candidate.get("durationSeconds")
        if isinstance(value, (int, float)):
            return int(value)
        if isinstance(value, str):
            if value.isdigit():
                return int(value)
            parts = value.split(":")
            if all(part.isdigit() for part in parts):
                total = 0
                for part in parts:
                    total = total * 60 + int(part)
                return total
    return None


def iter_dicts(value: object):
    if isinstance(value, dict):
        yield value
        for nested in value.values():
            yield from iter_dicts(nested)
    elif isinstance(value, list):
        for item in value:
            yield from iter_dicts(item)


if __name__ == "__main__":
    raise SystemExit(main())
