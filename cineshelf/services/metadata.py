"""No-key public metadata scrapers (TVMaze + IMDb Suggest) and local poster cache."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path
import re
from typing import Any
from urllib.parse import quote

from bs4 import BeautifulSoup
import httpx

from cineshelf.models import MediaItem, MediaType, utc_now_iso

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


@dataclass
class MetadataResult:
    title: str
    media_type: MediaType
    year: int | None = None
    overview: str = ""
    genres: list[str] = field(default_factory=list)
    poster_url: str = ""
    external_ids: dict[str, str] = field(default_factory=dict)


class MetadataProvider(ABC):
    """Abstract interface for no-key public metadata providers."""

    @abstractmethod
    def search(self, query: str, limit: int = 10) -> list[MetadataResult]:
        """Search for matching movies or series."""


class TVMazeProvider(MetadataProvider):
    """Official free, no-key TVMaze JSON API provider."""

    BASE_URL = "https://api.tvmaze.com"

    def __init__(self, client: httpx.Client | None = None) -> None:
        self._client = client

    def _get_json(self, url: str) -> Any:
        if self._client is not None:
            resp = self._client.get(url, timeout=8.0)
            resp.raise_for_status()
            return resp.json()
        with httpx.Client(headers=DEFAULT_HEADERS, timeout=8.0, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    def _strip_html(raw: str | None) -> str:
        if not raw:
            return ""
        return BeautifulSoup(raw, "html.parser").get_text(" ", strip=True)

    def search(self, query: str, limit: int = 10) -> list[MetadataResult]:
        if not query.strip():
            return []
        url = f"{self.BASE_URL}/search/shows?q={quote(query.strip())}"
        data = self._get_json(url)
        results: list[MetadataResult] = []
        for entry in data[:limit]:
            show = entry.get("show") or {}
            premiered = str(show.get("premiered") or "")
            year = int(premiered[:4]) if len(premiered) >= 4 and premiered[:4].isdigit() else None
            image = show.get("image") or {}
            poster_url = str(image.get("original") or image.get("medium") or "")
            ext_ids: dict[str, str] = {}
            if show.get("id") is not None:
                ext_ids["tvmaze"] = str(show["id"])
            imdb_id = (show.get("externals") or {}).get("imdb")
            if imdb_id:
                ext_ids["imdb"] = str(imdb_id)

            results.append(
                MetadataResult(
                    title=str(show.get("name") or "").strip(),
                    media_type=MediaType.SERIES,
                    year=year,
                    overview=self._strip_html(show.get("summary")),
                    genres=[str(g) for g in (show.get("genres") or [])],
                    poster_url=poster_url,
                    external_ids=ext_ids,
                )
            )
        return results


class ImdbSuggestProvider(MetadataProvider):
    """No-key public IMDb suggestion JSON + optional JSON-LD page enrichment."""

    SUGGEST_URL = "https://v2.sg.media-imdb.com/suggestion/{prefix}/{query}.json"

    def __init__(self, client: httpx.Client | None = None, fetch_details: bool = True) -> None:
        self._client = client
        self.fetch_details = fetch_details

    def _get(self, url: str) -> httpx.Response:
        if self._client is not None:
            resp = self._client.get(url, timeout=8.0)
            resp.raise_for_status()
            return resp
        with httpx.Client(headers=DEFAULT_HEADERS, timeout=8.0, follow_redirects=True) as client:
            resp = client.get(url)
            resp.raise_for_status()
            return resp

    def _fetch_imdb_details(self, imdb_id: str) -> tuple[str, list[str]]:
        if not self.fetch_details or not imdb_id.startswith("tt"):
            return "", []
        try:
            resp = self._get(f"https://www.imdb.com/title/{imdb_id}/")
            soup = BeautifulSoup(resp.text, "html.parser")
            script = soup.find("script", attrs={"type": "application/ld+json"})
            if script and script.string:
                ld = json.loads(script.string)
                overview = str(ld.get("description") or "").strip()
                raw_genres = ld.get("genre") or []
                if isinstance(raw_genres, str):
                    genres = [raw_genres]
                else:
                    genres = [str(g) for g in raw_genres]
                return overview, genres
        except Exception:
            pass
        return "", []

    def search(self, query: str, limit: int = 10) -> list[MetadataResult]:
        cleaned = re.sub(r"[^a-zA-Z0-9\s]", " ", query).strip().lower()
        if not cleaned:
            return []
        prefix = cleaned[0]
        url = self.SUGGEST_URL.format(prefix=prefix, query=quote(cleaned.replace(" ", "_")))
        data = self._get(url).json()
        results: list[MetadataResult] = []
        for entry in data.get("d") or []:
            qid = str(entry.get("id") or "")
            if not qid.startswith("tt"):
                continue
            qtype = str(entry.get("qid") or entry.get("q") or "").lower()
            media_type = (
                MediaType.SERIES
                if any(tok in qtype for tok in ("tvseries", "tvminiseries", "tv series", "series"))
                else MediaType.MOVIE
            )
            year = entry.get("y")
            poster_url = str((entry.get("i") or {}).get("imageUrl") or "")
            overview = ""
            genres: list[str] = []
            if len(results) == 0 and self.fetch_details:
                overview, genres = self._fetch_imdb_details(qid)

            results.append(
                MetadataResult(
                    title=str(entry.get("l") or "").strip(),
                    media_type=media_type,
                    year=int(year) if isinstance(year, int) else None,
                    overview=overview,
                    genres=genres,
                    poster_url=poster_url,
                    external_ids={"imdb": qid},
                )
            )
            if len(results) >= limit:
                break
        return results


class PosterCache:
    """Downloads and caches poster images locally for offline rendering."""

    def __init__(self, cache_dir: str | Path, client: httpx.Client | None = None) -> None:
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._client = client

    def get_or_download(self, poster_url: str) -> str:
        if not poster_url.strip():
            return ""
        digest = hashlib.sha256(poster_url.encode("utf-8")).hexdigest()[:24]
        target = self.cache_dir / f"{digest}.jpg"
        if target.exists() and target.stat().st_size > 0:
            return str(target)
        try:
            if self._client is not None:
                resp = self._client.get(poster_url, timeout=10.0)
                resp.raise_for_status()
                content = resp.content
            else:
                with httpx.Client(headers=DEFAULT_HEADERS, timeout=10.0, follow_redirects=True) as client:
                    resp = client.get(poster_url)
                    resp.raise_for_status()
                    content = resp.content
            target.write_bytes(content)
            return str(target)
        except Exception:
            return ""


class MetadataService:
    """Coordinates no-key scrapers and local poster caching."""

    def __init__(
        self,
        poster_cache: PosterCache,
        tvmaze: TVMazeProvider | None = None,
        imdb: ImdbSuggestProvider | None = None,
    ) -> None:
        self.poster_cache = poster_cache
        self.tvmaze = tvmaze or TVMazeProvider()
        self.imdb = imdb or ImdbSuggestProvider()

    def search(self, query: str, media_type: MediaType | None = None, limit: int = 12) -> list[MetadataResult]:
        results: list[MetadataResult] = []
        if media_type in (None, MediaType.SERIES):
            try:
                results.extend(self.tvmaze.search(query, limit=limit // 2 if media_type is None else limit))
            except Exception:
                pass
        if media_type in (None, MediaType.MOVIE) or not results:
            try:
                imdb_results = self.imdb.search(query, limit=limit)
                if media_type is not None:
                    imdb_results = [r for r in imdb_results if r.media_type == media_type] or imdb_results
                results.extend(imdb_results)
            except Exception:
                pass

        seen: set[tuple[str, int | None]] = set()
        deduped: list[MetadataResult] = []
        for r in results:
            sig = (r.title.lower(), r.year)
            if sig not in seen and r.title:
                seen.add(sig)
                deduped.append(r)
        return deduped[:limit]

    def enrich_item(self, item: MediaItem) -> bool:
        """Fetch metadata & cache poster for an existing MediaItem. Returns True if updated."""
        query = f"{item.title} {item.year}" if item.year and item.media_type == MediaType.MOVIE else item.title
        candidates = self.search(query, media_type=item.media_type, limit=5)
        if not candidates and item.year:
            candidates = self.search(item.title, media_type=item.media_type, limit=5)
        if not candidates:
            return False

        best = candidates[0]
        if item.year:
            for c in candidates:
                if c.year == item.year:
                    best = c
                    break

        changed = False
        if best.overview and not item.overview:
            item.overview = best.overview
            changed = True
        if best.genres and not item.genres:
            item.genres = best.genres
            changed = True
        if best.year and not item.year:
            item.year = best.year
            changed = True
        if best.external_ids:
            item.external_ids.update(best.external_ids)
            changed = True
        if best.poster_url and not item.poster_url:
            item.poster_url = best.poster_url
            changed = True
        if item.poster_url and not item.poster_local_path:
            cached = self.poster_cache.get_or_download(item.poster_url)
            if cached:
                item.poster_local_path = cached
                changed = True
        if changed:
            item.updated_at = utc_now_iso()
        return changed
