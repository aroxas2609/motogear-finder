"""AU-delivered shipping estimates for domestic retailers.

Destination is Australia (mainland). We do not invent international freight or
import duties. Scraped shipping always wins over policy estimates.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.models.retailer import Retailer, RetailerRegion


DESTINATION_LABEL = "Australia (mainland)"


@dataclass(frozen=True)
class ShippingPolicy:
    """Domestic AU shipping rule for a retailer."""

    # Flat charge when no free-shipping threshold applies.
    flat_aud: Decimal
    # Free shipping when product price (AUD) is at or above this.
    free_over_aud: Decimal | None = None
    note: str = "Estimated AU mainland shipping — confirm at checkout"


# Conservative public-rate style policies for AU shops we scrape.
# Tuned to be slightly cautious (not the absolute cheapest promo rate).
_AU_POLICIES: dict[str, ShippingPolicy] = {
    "mcas": ShippingPolicy(
        flat_aud=Decimal("9.95"),
        free_over_aud=Decimal("99.00"),
        note="Est. MCAS AU shipping (often free over $99) — confirm at checkout",
    ),
    "motoheaven": ShippingPolicy(
        flat_aud=Decimal("12.95"),
        free_over_aud=Decimal("149.00"),
        note="Est. MotoHeaven AU shipping — confirm at checkout",
    ),
    "peter-stevens": ShippingPolicy(
        flat_aud=Decimal("12.95"),
        free_over_aud=Decimal("149.00"),
        note="Est. Peter Stevens AU shipping — confirm at checkout",
    ),
    "adventure-moto": ShippingPolicy(
        flat_aud=Decimal("14.95"),
        free_over_aud=Decimal("199.00"),
        note="Est. Adventure Moto AU shipping — confirm at checkout",
    ),
    "jtr": ShippingPolicy(
        flat_aud=Decimal("12.95"),
        free_over_aud=Decimal("150.00"),
        note="Est. JTR AU shipping — confirm at checkout",
    ),
    "mxstore": ShippingPolicy(
        flat_aud=Decimal("9.95"),
        free_over_aud=Decimal("99.00"),
        note="Est. MXstore AU shipping — confirm at checkout",
    ),
    "bikebiz": ShippingPolicy(
        flat_aud=Decimal("12.95"),
        free_over_aud=Decimal("149.00"),
        note="Est. Bikebiz AU shipping — confirm at checkout",
    ),
    "amx-superstores": ShippingPolicy(
        flat_aud=Decimal("12.95"),
        free_over_aud=Decimal("99.00"),
        note="Est. AMX AU shipping — confirm at checkout",
    ),
}

_DEFAULT_AU = ShippingPolicy(
    flat_aud=Decimal("12.95"),
    free_over_aud=Decimal("149.00"),
    note="Estimated AU mainland shipping — confirm at checkout",
)


@dataclass(frozen=True)
class ShippingEstimate:
    amount_aud: Decimal
    estimated: bool
    note: str
    destination: str = DESTINATION_LABEL


def policy_for(retailer: Retailer) -> ShippingPolicy | None:
    """Return a domestic AU policy, or None when we refuse to estimate."""
    if retailer.is_marketplace:
        return None
    if retailer.region != RetailerRegion.AU.value:
        return None
    return _AU_POLICIES.get(retailer.slug, _DEFAULT_AU)


def estimate_au_shipping(
    retailer: Retailer,
    price_aud: Decimal | None,
) -> ShippingEstimate | None:
    """Estimate AU mainland shipping for a domestic retailer listing."""
    policy = policy_for(retailer)
    if policy is None or price_aud is None:
        return None

    if policy.free_over_aud is not None and price_aud >= policy.free_over_aud:
        return ShippingEstimate(
            amount_aud=Decimal("0.00"),
            estimated=True,
            note=policy.note,
        )
    return ShippingEstimate(
        amount_aud=policy.flat_aud.quantize(Decimal("0.01")),
        estimated=True,
        note=policy.note,
    )
