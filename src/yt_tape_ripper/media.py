from __future__ import annotations

from pathlib import Path
import shutil
import subprocess

from .chapters import Chapter
from .files import safe_filename


class FfmpegError(RuntimeError):
    pass


def ensure_ffmpeg() -> None:
    if not shutil.which("ffmpeg"):
        raise FfmpegError("ffmpeg is not installed or is not available in PATH.")
    if not shutil.which("ffprobe"):
        raise FfmpegError("ffprobe is not installed or is not available in PATH.")


def split_to_mp3(video_path: Path, chapters: list[Chapter], output_dir: Path, duration: int | None = None) -> list[Path]:
    ensure_ffmpeg()
    ensure_audio_stream(video_path)
    if not chapters:
        chapters = [Chapter(start=0, title=video_path.stem)]

    output_files: list[Path] = []
    for index, chapter in enumerate(chapters):
        next_start = chapters[index + 1].start if index + 1 < len(chapters) else duration
        if next_start is not None and next_start <= chapter.start:
            continue

        segment_name = f"{index + 1:02d} - {safe_filename(chapter.title)}.mp3"
        segment_path = output_dir / segment_name
        command = [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            str(chapter.start),
            "-i",
            str(video_path),
        ]
        if next_start is not None:
            command.extend(["-t", str(next_start - chapter.start)])
        command.extend(["-map", "0:a:0", "-vn", "-codec:a", "libmp3lame", "-q:a", "2", str(segment_path)])

        completed = subprocess.run(command, capture_output=True, text=True)
        if completed.returncode != 0:
            raise FfmpegError(completed.stderr.strip() or f"ffmpeg failed for {segment_path}")
        output_files.append(segment_path)

    return output_files


def ensure_audio_stream(path: Path) -> None:
    command = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "a:0",
        "-show_entries",
        "stream=codec_type",
        "-of",
        "csv=p=0",
        str(path),
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0:
        raise FfmpegError(completed.stderr.strip() or f"ffprobe failed for {path}")
    if "audio" not in completed.stdout:
        raise FfmpegError(
            f"Downloaded source file has no audio stream: {path}. "
            "Try deleting the source file and running the command again with the updated audio selector."
        )
