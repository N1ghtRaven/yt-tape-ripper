from __future__ import annotations

from dataclasses import dataclass
import re


TIMECODE_RE = re.compile(
    r"(?m)^\s*(?P<time>(?:\d{1,2}:)?\d{1,2}:\d{2})(?:\s*[-–—|.)]\s*|\s+)(?P<title>.+?)\s*$"
)


@dataclass(frozen=True)
class Chapter:
    start: int
    title: str


def parse_timecode(value: str) -> int:
    parts = [int(part) for part in value.split(":")]
    if len(parts) == 2:
        minutes, seconds = parts
        return minutes * 60 + seconds
    if len(parts) == 3:
        hours, minutes, seconds = parts
        return hours * 3600 + minutes * 60 + seconds
    raise ValueError(f"Unsupported timecode: {value}")


def parse_chapters(description: str) -> list[Chapter]:
    chapters: list[Chapter] = []
    seen_starts: set[int] = set()

    for match in TIMECODE_RE.finditer(description or ""):
        start = parse_timecode(match.group("time"))
        title = match.group("title").strip()
        if start in seen_starts or not title:
            continue
        seen_starts.add(start)
        chapters.append(Chapter(start=start, title=title))

    return sorted(chapters, key=lambda chapter: chapter.start)
