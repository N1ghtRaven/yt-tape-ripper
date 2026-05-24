from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen


RAPIDAPI_HOST = "youtube-media-downloader.p.rapidapi.com"
API_BASE_URL = f"https://{RAPIDAPI_HOST}/v2"
class RapidApiError(RuntimeError):
    pass


@dataclass(frozen=True)
class DownloadResult:
    job_id: str
    filename: str | None = None
    url: str | None = None


class RapidApiClient:
    def __init__(self, api_key: str, base_url: str = API_BASE_URL, timeout: int = 30) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def video_info(self, url: str) -> dict[str, Any]:
        return self.video_details(extract_video_id(url))

    def video_details(self, video_id: str) -> dict[str, Any]:
        return self._request_json(
            "GET",
            "/video/details",
            {
                "videoId": video_id,
                "urlAccess": "normal",
                "videos": "false",
                "audios": "true",
                "subtitles": "true",
            },
        )

    def start_download(self, url: str) -> DownloadResult:
        details = self.video_info(url)
        media_url, filename = select_audio_url(details)
        return DownloadResult(job_id="direct", filename=filename, url=media_url)

    def download_file(self, result: DownloadResult) -> bytes:
        if result.url:
            return self._request_bytes(result.url)
        if not result.filename:
            raise RapidApiError("API did not return a download URL or filename.")
        raise RapidApiError("This provider did not return a direct media URL.")

    def save_download_file(
        self,
        result: DownloadResult,
        path: Path,
        on_progress: Callable[[int, int | None], None] | None = None,
    ) -> int:
        if result.url:
            url = result.url
        else:
            raise RapidApiError("This provider did not return a direct media URL.")
        return self._download_to_path(url, path, on_progress)

    def download_url(self, url: str) -> bytes:
        return self._request_bytes(url)

    def save_url(
        self,
        url: str,
        path: Path,
        on_progress: Callable[[int, int | None], None] | None = None,
    ) -> int:
        return self._download_to_path(url, path, on_progress)

    def _request_json(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        query = f"?{urlencode(payload)}" if method == "GET" and payload else ""
        url = f"{self.base_url}{path}{query}"
        body = json.dumps(payload).encode("utf-8") if method != "GET" and payload is not None else None
        headers = {"Content-Type": "application/json", **self._headers()}
        request = Request(url, data=body, headers=headers, method=method)
        raw = self._open(request)
        try:
            data = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise RapidApiError(f"API returned invalid JSON from {path}: {raw[:200]!r}") from exc
        if isinstance(data, dict) and data.get("error"):
            raise RapidApiError(str(data["error"]))
        if not isinstance(data, dict):
            raise RapidApiError(f"API returned unexpected JSON from {path}: {data!r}")
        return data

    def _request_bytes(self, url: str) -> bytes:
        return self._open(Request(url, headers=self._download_headers(url), method="GET"))

    def _download_to_path(
        self,
        url: str,
        path: Path,
        on_progress: Callable[[int, int | None], None] | None = None,
    ) -> int:
        request = Request(url, headers=self._download_headers(url), method="GET")
        try:
            with urlopen(request, timeout=self.timeout) as response:
                total = _content_length(response.headers.get("Content-Length"))
                downloaded = 0
                with path.open("wb") as file:
                    while True:
                        chunk = response.read(1024 * 256)
                        if not chunk:
                            break
                        file.write(chunk)
                        downloaded += len(chunk)
                        if on_progress:
                            on_progress(downloaded, total)
                if on_progress:
                    on_progress(downloaded, total)
                return downloaded
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RapidApiError(f"HTTP {exc.code} from API: {body}") from exc
        except URLError as exc:
            raise RapidApiError(f"Could not open {url}: {exc.reason}") from exc
        except TimeoutError as exc:
            raise RapidApiError(f"Timed out opening {url} after {self.timeout} seconds") from exc

    def _headers(self) -> dict[str, str]:
        return {
            "Accept": "application/json,*/*",
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            "x-rapidapi-key": self.api_key,
            "X-RapidAPI-Host": RAPIDAPI_HOST,
        }

    def _download_headers(self, url: str) -> dict[str, str]:
        parsed = urlparse(url)
        if parsed.netloc == RAPIDAPI_HOST:
            return self._headers()
        return {
            "Accept": "*/*",
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
        }

    def _open(self, request: Request) -> bytes:
        try:
            with urlopen(request, timeout=self.timeout) as response:
                return response.read()
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RapidApiError(f"HTTP {exc.code} from API: {body}") from exc
        except URLError as exc:
            raise RapidApiError(f"Could not open {request.full_url}: {exc.reason}") from exc
        except TimeoutError as exc:
            raise RapidApiError(f"Timed out opening {request.full_url} after {self.timeout} seconds") from exc

def _iter_dicts(value: Any):
    if isinstance(value, dict):
        yield value
        for nested in value.values():
            yield from _iter_dicts(nested)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_dicts(item)


def _content_length(value: str | None) -> int | None:
    if not value:
        return None
    try:
        return int(value)
    except ValueError:
        return None


def extract_video_id(url_or_id: str) -> str:
    value = url_or_id.strip()
    if re.fullmatch(r"[\w-]{11}", value):
        return value

    parsed = urlparse(value)
    if parsed.netloc in {"youtu.be", "www.youtu.be"}:
        candidate = parsed.path.strip("/").split("/")[0]
        if candidate:
            return candidate

    query_id = parse_qs(parsed.query).get("v")
    if query_id and query_id[0]:
        return query_id[0]

    parts = [part for part in parsed.path.split("/") if part]
    for marker in ("embed", "shorts", "live"):
        if marker in parts:
            index = parts.index(marker)
            if index + 1 < len(parts):
                return parts[index + 1]

    raise RapidApiError(f"Could not extract YouTube video id from URL: {url_or_id}")


def select_audio_url(details: dict[str, Any]) -> tuple[str, str | None]:
    candidates = list(_iter_audio_candidates(details))
    if not candidates:
        raise RapidApiError("API response does not contain downloadable audio URLs in audios.items.")

    scored = sorted(
        candidates,
        key=_audio_score,
        reverse=True,
    )
    selected = scored[0]
    url = selected.get("url") or selected.get("downloadUrl") or selected.get("signatureCipher")
    if not isinstance(url, str) or not url:
        raise RapidApiError(f"Selected media item does not contain a URL: {selected}")

    extension = _safe_extension(selected.get("extension") or selected.get("ext") or selected.get("container") or "m4a")
    label = selected.get("bitrate") or selected.get("audioBitrate") or selected.get("quality") or "audio"
    filename = f"source-{label}.{extension}"
    return url, filename

def _iter_audio_candidates(details: dict[str, Any]):
    for key in ("audios", "audio"):
        value = details.get(key)
        if isinstance(value, dict):
            items = value.get("items")
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict) and _has_media_url(item):
                        yield {**item, "_collection": key}
            elif _has_media_url(value):
                yield {**value, "_collection": key}
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, dict) and _has_media_url(item):
                    yield {**item, "_collection": key}


def _has_media_url(value: dict[str, Any]) -> bool:
    url = value.get("url") or value.get("downloadUrl")
    return isinstance(url, str) and url.startswith(("http://", "https://"))


def _audio_score(value: dict[str, Any]) -> tuple[int, int, int]:
    mime = str(value.get("mimeType") or value.get("mime") or value.get("type") or "").lower()
    extension = str(value.get("extension") or value.get("ext") or value.get("container") or "").lower()
    is_mp3 = int("mp3" in mime or extension == "mp3")
    bitrate = _bitrate_number(value)
    size = _size_number(value)
    return is_mp3, bitrate, size


def _bitrate_number(value: dict[str, Any]) -> int:
    for key in ("bitrate", "audioBitrate", "abr"):
        raw = value.get(key)
        if isinstance(raw, int):
            return raw
        if isinstance(raw, float):
            return int(raw)
        if isinstance(raw, str):
            match = re.search(r"\d+", raw)
            if match:
                return int(match.group())
    return 0


def _size_number(value: dict[str, Any]) -> int:
    raw = value.get("size")
    if isinstance(raw, int):
        return raw
    if isinstance(raw, float):
        return int(raw)
    return 0


def _safe_extension(value: object) -> str:
    extension = str(value or "m4a").lower()
    extension = extension.split(";")[0].split("/")[-1]
    extension = re.sub(r"[^a-z0-9]+", "", extension)
    return extension or "m4a"
