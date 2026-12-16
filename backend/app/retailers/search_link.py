"""Generic search-link-only retailer adapter."""

from __future__ import annotations

from urllib.parse import quote_plus

from app.retailers.base import CollectionResult, RetailerAdapter


class SearchLinkAdapter(RetailerAdapter):
    key = "search_link"
    supports_live_search = False
    supports_collection = False

    def __init__(self, name: str, search_url_template: str):
        self.name = name
        self.search_url_template = search_url_template

    def build_search_url(self, query: str) -> str:
        return self.search_url_template.format(query=quote_plus(query))

    def collect(self, query: str | None = None, max_items: int = 30) -> CollectionResult:
        q = query or "motorcycle gear"
        return CollectionResult(
            offers=[],
            status="search_link_only",
            message=(
                f"{self.name} is available as a search link only. "
                "Automated collection is not enabled (robots.txt, anti-bot, or no public feed)."
            ),
            search_url=self.build_search_url(q),
        )
