"""Search, filters, and product comparison tests using TEST FIXTURES only."""


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_search_products(client, sample_catalog):
    res = client.get("/api/v1/search", params={"q": "Shoei NXR2"})
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    assert any("NXR2" in item["name"] or item["model"] == "NXR2" for item in data["items"])


def test_search_filters_brand_and_condition(client, sample_catalog):
    res = client.get(
        "/api/v1/search",
        params={"q": "Shoei", "brand": "Shoei", "condition": "new", "sort": "lowest_price"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total"] >= 1
    for item in data["items"]:
        assert item["condition"] == "new"


def test_product_comparison_highlights_delivered(client, sample_catalog):
    product_id = sample_catalog["product"].id
    res = client.get(f"/api/v1/search/products/{product_id}")
    assert res.status_code == 200
    detail = res.json()
    assert len(detail["offers"]) >= 2
    cheapest = detail["cheapest_delivered"]
    assert cheapest is not None
    assert cheapest["delivered_price_available"] is True
    # AMX fixture: 799 + 0 shipping = 799; MX: 835 — AMX should win delivered
    assert cheapest["retailer_slug"] == "amx-superstores"
    # FC-Moto has unknown shipping — must not be cheapest delivered
    assert cheapest["retailer_slug"] != "fc-moto"
    fc = next(o for o in detail["offers"] if o["retailer_slug"] == "fc-moto")
    assert fc["delivered_price_available"] is False
    assert fc["total_delivered_aud"] is None


def test_used_and_new_are_separate_variants(client, sample_catalog):
    product_id = sample_catalog["product"].id
    res = client.get(f"/api/v1/search/products/{product_id}")
    detail = res.json()
    conditions = {v["condition"] for v in detail["variants"]}
    assert "new" in conditions
    assert "used" in conditions
    assert detail["safety_warning"] is not None


def test_region_filter_australian(client, sample_catalog):
    res = client.get("/api/v1/search", params={"q": "Shoei", "region": "AU"})
    assert res.status_code == 200
    assert res.json()["total"] >= 1
