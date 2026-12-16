"""Retailer integration package."""

from app.retailers.registry import get_adapter, list_adapter_keys, seed_retailers

__all__ = ["get_adapter", "list_adapter_keys", "seed_retailers"]
