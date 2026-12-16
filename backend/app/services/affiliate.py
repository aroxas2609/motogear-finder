"""Affiliate / referral URL wrapping for outbound deal links.

Configure via environment (see .env.example). When disabled or unconfigured,
original retailer URLs are returned unchanged.
"""

from __future__ import annotations

import json
import logging
from urllib.parse import parse_qsl, quote, urlencode, urlparse, urlunparse

from app.config import get_settings

logger = logging.getLogger(__name__)


def _templates() -> dict[str, str]:
    settings = get_settings()
    raw = (settings.affiliate_link_templates or "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return {str(k): str(v) for k, v in data.items() if v}
    except json.JSONDecodeError:
        logger.warning("Invalid AFFILIATE_LINK_TEMPLATES JSON; ignoring")
    return {}


def affiliate_configured(retailer_slug: str | None = None) -> bool:
    settings = get_settings()
    if not settings.affiliate_enabled:
        return False
    slug = (retailer_slug or "").lower()
    if slug in _templates():
        return True
    if slug in {"amazon-au", "amazon"} and settings.affiliate_amazon_tag:
        return True
    if slug in {"ebay-au", "ebay"} and settings.affiliate_ebay_campaign_id:
        return True
    return False


def wrap_affiliate_url(url: str, retailer_slug: str | None = None) -> str:
    """Return an affiliate-tracked URL when configured; otherwise the original URL."""
    settings = get_settings()
    if not settings.affiliate_enabled or not url:
        return url

    slug = (retailer_slug or "").lower()
    templates = _templates()

    if slug in templates:
        return _apply_template(templates[slug], url)

    if slug in {"amazon-au", "amazon"} and settings.affiliate_amazon_tag:
        return _set_query_param(url, "tag", settings.affiliate_amazon_tag)

    if slug in {"ebay-au", "ebay"} and settings.affiliate_ebay_campaign_id:
        # eBay Partner Network deep-link style (campid). Merchants may prefer
        # custom rover links via AFFILIATE_LINK_TEMPLATES instead.
        return _set_query_param(url, "campid", settings.affiliate_ebay_campaign_id)

    return url


def _apply_template(template: str, url: str) -> str:
    encoded = quote(url, safe="")
    return (
        template.replace("{encoded_url}", encoded)
        .replace("{url}", url)
        .replace("{URL}", url)
    )


def _set_query_param(url: str, key: str, value: str) -> str:
    parsed = urlparse(url)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query[key] = value
    return urlunparse(parsed._replace(query=urlencode(query)))


def disclosure_text() -> str:
    settings = get_settings()
    return settings.affiliate_disclosure_text
