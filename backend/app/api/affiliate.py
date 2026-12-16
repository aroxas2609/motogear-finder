"""Public affiliate disclosure endpoint."""

from fastapi import APIRouter

from app.config import get_settings
from app.services.affiliate import disclosure_text

router = APIRouter(tags=["affiliate"])


@router.get("/affiliate/disclosure")
def get_disclosure():
    settings = get_settings()
    return {
        "enabled": settings.affiliate_enabled,
        "text": disclosure_text(),
        "amazon_configured": bool(settings.affiliate_amazon_tag),
        "ebay_configured": bool(settings.affiliate_ebay_campaign_id),
        "templates_configured": bool((settings.affiliate_link_templates or "").strip()),
    }
