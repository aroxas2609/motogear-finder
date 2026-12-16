"""Admin auth, saved products, alerts, retailer failure handling."""

from decimal import Decimal

from app.models.user_data import PriceAlert
from app.retailers.base import CollectionResult
from app.retailers.search_link import SearchLinkAdapter


def test_admin_login_and_dashboard(client):
    bad = client.post("/api/v1/admin/login", json={"username": "admin", "password": "wrong"})
    assert bad.status_code == 401

    ok = client.post("/api/v1/admin/login", json={"username": "admin", "password": "testpass"})
    assert ok.status_code == 200
    token = ok.json()["access_token"]

    denied = client.get("/api/v1/admin/dashboard")
    assert denied.status_code == 401

    dash = client.get(
        "/api/v1/admin/dashboard",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert dash.status_code == 200
    body = dash.json()
    assert body["totals"]["retailers"] >= 10
    assert any(r["slug"] == "sportsbikeshop" for r in body["retailers"])


def test_saved_products_and_alerts(client, sample_catalog):
    product_id = sample_catalog["product"].id
    variant_id = sample_catalog["variant"].id
    key = "test-client-1"

    saved = client.post(
        "/api/v1/saved",
        json={"client_key": key, "product_id": product_id, "variant_id": variant_id},
    )
    assert saved.status_code == 200

    alert = client.post(
        "/api/v1/alerts",
        json={
            "client_key": key,
            "product_id": product_id,
            "variant_id": variant_id,
            "target_price_aud": "900.00",
            "use_delivered_price": True,
            "label": "NXR2 under 900",
        },
    )
    assert alert.status_code == 200

    triggered = client.post("/api/v1/alerts/evaluate", params={"client_key": key})
    assert triggered.status_code == 200
    assert len(triggered.json()) >= 1


def test_search_link_adapter_does_not_fabricate_offers():
    adapter = SearchLinkAdapter(
        name="AMX Superstores",
        search_url_template="https://www.amxsuperstores.com.au/search?q={query}",
    )
    result = adapter.collect(query="Shoei NXR2", max_items=10)
    assert isinstance(result, CollectionResult)
    assert result.offers == []
    assert result.status == "search_link_only"
    assert "Shoei" in result.search_url or "NXR2" in result.search_url


def test_retailer_list_public(client):
    res = client.get("/api/v1/retailers")
    assert res.status_code == 200
    slugs = {r["slug"] for r in res.json()}
    assert "sportsbikeshop" in slugs
    assert "amx-superstores" in slugs
