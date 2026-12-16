"""Retailer registry: seed data + adapter lookup."""

from __future__ import annotations

from urllib.parse import quote_plus

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.retailer import Retailer, RetailerRegion, RetailerStatus
from app.retailers.base import RetailerAdapter
from app.retailers.html_search import HtmlSearchAdapter
from app.retailers.json_feed import JsonFeedAdapter
from app.retailers.search_link import SearchLinkAdapter
from app.retailers.sportsbikeshop import SportsbikeshopAdapter

# Canonical retailer definitions
RETAILER_DEFINITIONS: list[dict] = [
    # Australia — live HTML / public search APIs where possible
    {
        "slug": "amx-superstores",
        "name": "AMX Superstores",
        "website_url": "https://www.amxsuperstores.com.au",
        "region": RetailerRegion.AU.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "search_link",
        "search_url_template": "https://www.amxsuperstores.com.au/search?q={query}",
        "status": RetailerStatus.SEARCH_LINK_ONLY.value,
        "status_notes": "Storefront returns HTTP 403 to automated clients. Search-link only.",
    },
    {
        "slug": "mcas",
        "name": "MCAS",
        "website_url": "https://www.mcas.com.au",
        "region": RetailerRegion.AU.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "html_search",
        "search_url_template": "https://www.mcas.com.au/?kw={query}",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "status_notes": "Live HTML search via Neto ?kw= query.",
    },
    {
        "slug": "mxstore",
        "name": "MXstore",
        "website_url": "https://www.mxstore.com.au",
        "region": RetailerRegion.AU.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "html_search",
        "searchspring_site_id": "mb3qxe",
        "search_url_template": "https://www.mxstore.com.au/search?q={query}",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "status_notes": "Live Searchspring API + HTML/DDG fallback.",
    },
    {
        "slug": "bikebiz",
        "name": "Bikebiz",
        "website_url": "https://www.bikebiz.com.au",
        "region": RetailerRegion.AU.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "html_search",
        "search_url_template": "https://www.bikebiz.com.au/search?q={query}",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "status_notes": "Live HTML/DDG discovery attempted. Falls back to search link if blocked.",
    },
    {
        "slug": "motoheaven",
        "name": "MotoHeaven",
        "website_url": "https://www.motoheaven.com.au",
        "region": RetailerRegion.AU.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "html_search",
        "shopify_suggest": True,
        "search_url_template": "https://www.motoheaven.com.au/search?q={query}",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "status_notes": "Shopify suggest.json + HTML search of public results.",
    },
    {
        "slug": "peter-stevens",
        "name": "Peter Stevens Motorcycles",
        "website_url": "https://www.peterstevens.com.au",
        "region": RetailerRegion.AU.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "html_search",
        "search_url_template": "https://www.peterstevens.com.au/catalogsearch/result/?q={query}",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "status_notes": "Live Magento catalogsearch HTML results.",
    },
    {
        "slug": "adventure-moto",
        "name": "Adventure Moto",
        "website_url": "https://www.adventuremoto.com.au",
        "region": RetailerRegion.AU.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "html_search",
        "searchspring_site_id": "2gvfm8",
        "search_url_template": "https://www.adventuremoto.com.au/search?q={query}",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "status_notes": "Live Searchspring API (same stack family as MXstore).",
    },
    {
        "slug": "jtr",
        "name": "JTR",
        "website_url": "https://www.jtr.com.au",
        "region": RetailerRegion.AU.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "html_search",
        "search_url_template": "https://www.jtr.com.au/?kw={query}",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "status_notes": "Live HTML search via Neto ?kw= query.",
    },
    # International — many major EU/US shops Cloudflare-block automated clients
    {
        "slug": "fc-moto",
        "name": "FC-Moto",
        "website_url": "https://www.fc-moto.com",
        "region": RetailerRegion.INTERNATIONAL.value,
        "country_code": "DE",
        "currency": "EUR",
        "adapter_key": "search_link",
        "search_url_template": "https://www.fc-moto.com/en/search?search={query}",
        "status": RetailerStatus.SEARCH_LINK_ONLY.value,
        "status_notes": "robots.txt disallows search/detail paths. Search-link only.",
        "robots_txt_notes": "Disallows */search$ and */detail/ for general crawlers.",
    },
    {
        "slug": "motocard",
        "name": "Motocard",
        "website_url": "https://www.motocard.com",
        "region": RetailerRegion.INTERNATIONAL.value,
        "country_code": "ES",
        "currency": "EUR",
        "adapter_key": "html_search",
        "search_url_template": "https://www.motocard.com/en/search?q={query}",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "status_notes": "Live HTML/DDG discovery attempted. Falls back to search link if blocked.",
    },
    {
        "slug": "chromeburner",
        "name": "Chromeburner",
        "website_url": "https://www.chromeburner.com",
        "region": RetailerRegion.INTERNATIONAL.value,
        "country_code": "NL",
        "currency": "EUR",
        "adapter_key": "search_link",
        "search_url_template": "https://www.chromeburner.com/catalogsearch/result/?q={query}",
        "status": RetailerStatus.SEARCH_LINK_ONLY.value,
        "status_notes": "robots.txt disallows Magento catalogsearch/product view. Search-link only.",
        "robots_txt_notes": "Disallows /catalogsearch/ and /catalog/product/view/.",
    },
    {
        "slug": "revzilla",
        "name": "RevZilla",
        "website_url": "https://www.revzilla.com",
        "region": RetailerRegion.INTERNATIONAL.value,
        "country_code": "US",
        "currency": "USD",
        "adapter_key": "html_search",
        "search_url_template": "https://www.revzilla.com/search?query={query}",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "status_notes": "Live HTML/DDG discovery attempted. Falls back to search link if blocked.",
    },
    {
        "slug": "sportsbikeshop",
        "name": "Sportsbikeshop",
        "website_url": "https://www.sportsbikeshop.co.uk",
        "region": RetailerRegion.INTERNATIONAL.value,
        "country_code": "GB",
        "currency": "GBP",
        "adapter_key": "sportsbikeshop",
        "search_url_template": "https://www.sportsbikeshop.co.uk/?q={query}",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "status_notes": (
            "Live search via public storefront Algolia index (same endpoint as their website)."
        ),
        "robots_txt_notes": "Disallows /motorcycle_parts/search/; storefront uses Algolia.",
    },
    # Marketplaces remain search-link (APIs restricted / login-walled)
    {
        "slug": "ebay-au",
        "name": "eBay Australia",
        "website_url": "https://www.ebay.com.au",
        "region": RetailerRegion.MARKETPLACE.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "search_link",
        "is_marketplace": True,
        "search_url_template": "https://www.ebay.com.au/sch/i.html?_nkw={query}",
        "status": RetailerStatus.SEARCH_LINK_ONLY.value,
        "status_notes": "Official APIs need free developer registration. Search-link fallback.",
    },
    {
        "slug": "amazon-au",
        "name": "Amazon Australia",
        "website_url": "https://www.amazon.com.au",
        "region": RetailerRegion.MARKETPLACE.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "search_link",
        "is_marketplace": True,
        "search_url_template": "https://www.amazon.com.au/s?k={query}",
        "status": RetailerStatus.SEARCH_LINK_ONLY.value,
        "status_notes": "Amazon Product Advertising API is restricted. Search-link fallback only.",
    },
    {
        "slug": "gumtree-au",
        "name": "Gumtree Australia",
        "website_url": "https://www.gumtree.com.au",
        "region": RetailerRegion.MARKETPLACE.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "search_link",
        "is_marketplace": True,
        "search_url_template": "https://www.gumtree.com.au/s-motorcycle-accessories/{query}/k0c18558",
        "status": RetailerStatus.SEARCH_LINK_ONLY.value,
        "status_notes": "No free public API. Search-link fallback only.",
    },
    {
        "slug": "facebook-marketplace",
        "name": "Facebook Marketplace",
        "website_url": "https://www.facebook.com/marketplace",
        "region": RetailerRegion.MARKETPLACE.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "search_link",
        "is_marketplace": True,
        "search_url_template": "https://www.facebook.com/marketplace/search/?query={query}",
        "status": RetailerStatus.SEARCH_LINK_ONLY.value,
        "status_notes": "Login-walled; automated collection not permitted. Search-link only.",
    },
    {
        "slug": "local-au-feed",
        "name": "Local AU Feed",
        "website_url": "https://localhost",
        "region": RetailerRegion.AU.value,
        "country_code": "AU",
        "currency": "AUD",
        "adapter_key": "json_feed",
        "search_url_template": "https://www.google.com/search?q={query}+motorcycle+gear+Australia",
        "status": RetailerStatus.NOT_CONFIGURED.value,
        "enabled": False,
        "status_notes": "Optional local JSON feed importer.",
    },
]

# Map slug -> Searchspring site id for HtmlSearchAdapter
SEARCHSPRING_IDS = {
    "mxstore": "mb3qxe",
    "adventure-moto": "2gvfm8",
}

SHOPIFY_SUGGEST_SLUGS = frozenset({"motoheaven"})


def get_adapter(retailer: Retailer) -> RetailerAdapter:
    key = retailer.adapter_key
    if key == "sportsbikeshop":
        return SportsbikeshopAdapter()
    if key == "json_feed":
        return JsonFeedAdapter(
            name=retailer.name,
            feed_filename="local_au_feed.json",
            search_url_template=retailer.search_url_template
            or "https://www.google.com/search?q={query}",
            default_currency=retailer.currency,
        )
    if key == "html_search":
        return HtmlSearchAdapter(
            name=retailer.name,
            website_url=retailer.website_url,
            search_url_template=retailer.search_url_template
            or f"{retailer.website_url}/search?q={{query}}",
            currency=retailer.currency,
            searchspring_site_id=SEARCHSPRING_IDS.get(retailer.slug),
            shopify_suggest=retailer.slug in SHOPIFY_SUGGEST_SLUGS,
        )
    return SearchLinkAdapter(
        name=retailer.name,
        search_url_template=retailer.search_url_template
        or f"{retailer.website_url}/search?q={{query}}",
    )


def list_adapter_keys() -> list[str]:
    return ["search_link", "sportsbikeshop", "json_feed", "html_search"]


def seed_retailers(db: Session) -> list[Retailer]:
    created: list[Retailer] = []
    for definition in RETAILER_DEFINITIONS:
        existing = db.scalar(select(Retailer).where(Retailer.slug == definition["slug"]))
        if existing:
            # Keep configs in sync for adapter upgrades without wiping status history
            existing.adapter_key = definition.get("adapter_key", existing.adapter_key)
            existing.search_url_template = definition.get(
                "search_url_template", existing.search_url_template
            )
            existing.status_notes = definition.get("status_notes", existing.status_notes)
            existing.robots_txt_notes = definition.get(
                "robots_txt_notes", existing.robots_txt_notes
            )
            # Honour explicit search-link-only demotions from registry.
            if definition.get("adapter_key") == "search_link":
                existing.status = definition.get(
                    "status", RetailerStatus.SEARCH_LINK_ONLY.value
                )
            continue
        retailer = Retailer(
            slug=definition["slug"],
            name=definition["name"],
            website_url=definition["website_url"],
            region=definition["region"],
            country_code=definition.get("country_code"),
            currency=definition.get("currency", "AUD"),
            status=definition.get("status", RetailerStatus.NOT_CONFIGURED.value),
            enabled=definition.get("enabled", True),
            is_marketplace=definition.get("is_marketplace", False),
            search_url_template=definition.get("search_url_template"),
            adapter_key=definition.get("adapter_key", "search_link"),
            robots_txt_notes=definition.get("robots_txt_notes"),
            status_notes=definition.get("status_notes"),
        )
        db.add(retailer)
        created.append(retailer)
    db.commit()
    return created


def build_search_links(db: Session, query: str) -> list[dict]:
    from app.services.affiliate import affiliate_configured, wrap_affiliate_url

    retailers = db.scalars(
        select(Retailer).where(Retailer.enabled.is_(True)).order_by(Retailer.name)
    ).all()
    links = []
    for retailer in retailers:
        adapter = get_adapter(retailer)
        url = adapter.build_search_url(query)
        links.append(
            {
                "retailer_slug": retailer.slug,
                "retailer_name": retailer.name,
                "region": retailer.region,
                "status": retailer.status,
                "url": wrap_affiliate_url(url, retailer.slug),
                "is_affiliate": affiliate_configured(retailer.slug),
                "verified": False,
                "is_marketplace": retailer.is_marketplace,
                "note": "Opens retailer search. Prices are not verified unless previously collected.",
            }
        )
    return links


def encode_query(query: str) -> str:
    return quote_plus(query)
