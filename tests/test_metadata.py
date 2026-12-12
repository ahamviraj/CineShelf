"""Tests for no-key MetadataService providers and PosterCache."""

from pathlib import Path
import httpx

from cineshelf.models import MediaItem, MediaType
from cineshelf.services.metadata import (
    ImdbSuggestProvider,
    MetadataService,
    PosterCache,
    TVMazeProvider,
)


def test_tvmaze_and_imdb_providers_with_mock_transport(tmp_path: Path) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "api.tvmaze.com" in url:
            return httpx.Response(
                200,
                json=[
                    {
                        "show": {
                            "id": 169,
                            "name": "Breaking Bad",
                            "premiered": "2008-01-20",
                            "genres": ["Drama", "Crime"],
                            "summary": "<p>A chemistry teacher turns to crime.</p>",
                            "image": {"original": "https://img.example/bb.jpg"},
                            "externals": {"imdb": "tt0903747"},
                        }
                    }
                ],
            )
        if "v2.sg.media-imdb.com" in url:
            return httpx.Response(
                200,
                json={
                    "d": [
                        {
                            "id": "tt1375666",
                            "l": "Inception",
                            "qid": "movie",
                            "y": 2010,
                            "i": {"imageUrl": "https://img.example/inception.jpg"},
                        }
                    ]
                },
            )
        if "img.example" in url:
            return httpx.Response(200, content=b"FAKEJPEGDATA")
        return httpx.Response(404)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    cache = PosterCache(tmp_path / "posters", client=client)
    service = MetadataService(
        poster_cache=cache,
        tvmaze=TVMazeProvider(client=client),
        imdb=ImdbSuggestProvider(client=client, fetch_details=False),
    )

    series = MediaItem(title="Breaking Bad", media_type=MediaType.SERIES)
    assert service.enrich_item(series) is True
    assert series.year == 2008
    assert series.external_ids["tvmaze"] == "169"
    assert "chemistry teacher" in series.overview
    assert Path(series.poster_local_path).exists()

    movie = MediaItem(title="Inception", media_type=MediaType.MOVIE, year=2010)
    assert service.enrich_item(movie) is True
    assert movie.external_ids["imdb"] == "tt1375666"
    assert Path(movie.poster_local_path).exists()
