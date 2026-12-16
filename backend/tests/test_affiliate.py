"""Affiliate URL wrapping tests."""

from app.config import get_settings
from app.services.affiliate import affiliate_configured, wrap_affiliate_url


def test_wrap_passthrough_when_unconfigured(monkeypatch):
    monkeypatch.setenv("AFFILIATE_ENABLED", "true")
    monkeypatch.setenv("AFFILIATE_AMAZON_TAG", "")
    monkeypatch.setenv("AFFILIATE_EBAY_CAMPAIGN_ID", "")
    monkeypatch.setenv("AFFILIATE_LINK_TEMPLATES", "")
    get_settings.cache_clear()

    url = "https://www.mcas.com.au/product/example"
    assert wrap_affiliate_url(url, "mcas") == url
    assert affiliate_configured("mcas") is False


def test_amazon_tag_appended(monkeypatch):
    monkeypatch.setenv("AFFILIATE_ENABLED", "true")
    monkeypatch.setenv("AFFILIATE_AMAZON_TAG", "motogear-22")
    get_settings.cache_clear()

    url = "https://www.amazon.com.au/s?k=arai"
    out = wrap_affiliate_url(url, "amazon-au")
    assert "tag=motogear-22" in out
    assert affiliate_configured("amazon-au") is True


def test_template_encoded_url(monkeypatch):
    monkeypatch.setenv("AFFILIATE_ENABLED", "true")
    monkeypatch.setenv(
        "AFFILIATE_LINK_TEMPLATES",
        '{"sportsbikeshop":"https://tracker.example/go?u={encoded_url}"}',
    )
    get_settings.cache_clear()

    url = "https://www.sportsbikeshop.co.uk/item?x=1&y=2"
    out = wrap_affiliate_url(url, "sportsbikeshop")
    assert out.startswith("https://tracker.example/go?u=")
    assert "sportsbikeshop.co.uk" in out
    assert affiliate_configured("sportsbikeshop") is True


def test_disabled_skips_wrapping(monkeypatch):
    monkeypatch.setenv("AFFILIATE_ENABLED", "false")
    monkeypatch.setenv("AFFILIATE_AMAZON_TAG", "motogear-22")
    get_settings.cache_clear()

    url = "https://www.amazon.com.au/s?k=arai"
    assert wrap_affiliate_url(url, "amazon-au") == url
