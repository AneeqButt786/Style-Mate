"""StyleMate backend test suite — pytest based.

Covers: auth, products, cart, wishlist, orders, assistant chat, virtual try-on,
personalised recommendations.
"""
import base64
import io
import os
import time
import uuid

import pytest
import requests
from PIL import Image

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL")
if not BASE_URL:
    # fallback: read from frontend/.env
    env_path = "/app/frontend/.env"
    if os.path.exists(env_path):
        for line in open(env_path):
            if line.startswith("REACT_APP_BACKEND_URL"):
                BASE_URL = line.split("=", 1)[1].strip()
                break
BASE_URL = BASE_URL.rstrip("/")
API = f"{BASE_URL}/api"

TEST_EMAIL = "tester@stylemate.io"
TEST_PASSWORD = "stylemate123"
TEST_NAME = "Avery Stone"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="session")
def session_client():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


@pytest.fixture(scope="session")
def auth_token(session_client):
    """Login or register the canonical test user."""
    # Try login first
    r = session_client.post(f"{API}/auth/login",
                            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
                            timeout=20)
    if r.status_code == 200:
        return r.json()["token"]

    # Otherwise register
    r = session_client.post(f"{API}/auth/register",
                            json={"email": TEST_EMAIL, "password": TEST_PASSWORD, "name": TEST_NAME},
                            timeout=20)
    if r.status_code == 200:
        return r.json()["token"]

    # Final attempt – maybe race
    r = session_client.post(f"{API}/auth/login",
                            json={"email": TEST_EMAIL, "password": TEST_PASSWORD},
                            timeout=20)
    if r.status_code == 200:
        return r.json()["token"]
    pytest.skip(f"Could not authenticate: {r.status_code} {r.text}")


@pytest.fixture
def auth_headers(auth_token):
    return {"Authorization": f"Bearer {auth_token}", "Content-Type": "application/json"}


@pytest.fixture(scope="session")
def sample_product_id(session_client):
    r = session_client.get(f"{API}/products", timeout=20)
    assert r.status_code == 200
    items = r.json()
    assert len(items) > 0, "No products seeded"
    return items[0]["id"]


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
class TestHealth:
    def test_root(self, session_client):
        r = session_client.get(f"{API}/", timeout=10)
        assert r.status_code == 200
        assert r.json().get("status") == "ok"


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------
class TestAuth:
    def test_login_or_register(self, auth_token):
        assert isinstance(auth_token, str) and len(auth_token) > 20

    def test_me(self, session_client, auth_headers):
        r = session_client.get(f"{API}/auth/me", headers=auth_headers, timeout=10)
        assert r.status_code == 200
        data = r.json()
        assert data["email"] == TEST_EMAIL
        assert "id" in data and "name" in data

    def test_me_requires_token(self, session_client):
        r = session_client.get(f"{API}/auth/me", timeout=10)
        assert r.status_code == 401

    def test_login_bad_password(self, session_client):
        r = session_client.post(f"{API}/auth/login",
                                json={"email": TEST_EMAIL, "password": "wrong-pass"},
                                timeout=10)
        assert r.status_code == 401

    def test_register_duplicate(self, session_client):
        r = session_client.post(f"{API}/auth/register",
                                json={"email": TEST_EMAIL, "password": TEST_PASSWORD, "name": TEST_NAME},
                                timeout=10)
        assert r.status_code == 400


# ---------------------------------------------------------------------------
# Products
# ---------------------------------------------------------------------------
class TestProducts:
    def test_list(self, session_client):
        r = session_client.get(f"{API}/products", timeout=20)
        assert r.status_code == 200
        items = r.json()
        assert isinstance(items, list) and len(items) >= 1
        p = items[0]
        for k in ["id", "name", "price", "category", "gender", "brand", "color", "sizes", "images"]:
            assert k in p

    def test_filter_featured(self, session_client):
        r = session_client.get(f"{API}/products", params={"featured": "true"}, timeout=20)
        assert r.status_code == 200
        for it in r.json():
            assert it["featured"] is True

    def test_filter_price_range(self, session_client):
        r = session_client.get(f"{API}/products",
                               params={"min_price": 0, "max_price": 200}, timeout=20)
        assert r.status_code == 200
        for it in r.json():
            assert 0 <= it["price"] <= 200

    def test_search_q(self, session_client):
        r = session_client.get(f"{API}/products", params={"q": "a"}, timeout=20)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_facets(self, session_client):
        r = session_client.get(f"{API}/products/facets", timeout=20)
        assert r.status_code == 200
        data = r.json()
        for k in ["categories", "brands", "colors", "genders", "sizes"]:
            assert k in data and isinstance(data[k], list)
            assert len(data[k]) > 0, f"{k} is empty"

    def test_product_detail(self, session_client, sample_product_id):
        r = session_client.get(f"{API}/products/{sample_product_id}", timeout=20)
        assert r.status_code == 200
        assert r.json()["id"] == sample_product_id

    def test_product_detail_404(self, session_client):
        r = session_client.get(f"{API}/products/does-not-exist-xyz", timeout=20)
        assert r.status_code == 404

    def test_recommendations(self, session_client, sample_product_id):
        r = session_client.get(f"{API}/products/{sample_product_id}/recommendations", timeout=20)
        assert r.status_code == 200
        recs = r.json()
        assert isinstance(recs, list)
        assert len(recs) <= 4
        for it in recs:
            assert it["id"] != sample_product_id


# ---------------------------------------------------------------------------
# Cart
# ---------------------------------------------------------------------------
class TestCart:
    def test_cart_full_flow(self, session_client, auth_headers, sample_product_id):
        # Clear any pre-existing cart items
        r = session_client.get(f"{API}/cart", headers=auth_headers, timeout=15)
        assert r.status_code == 200
        for it in r.json():
            session_client.delete(f"{API}/cart/{it['id']}", headers=auth_headers, timeout=15)

        # Add to cart
        payload = {"product_id": sample_product_id, "size": "M", "qty": 1}
        r = session_client.post(f"{API}/cart", json=payload, headers=auth_headers, timeout=15)
        assert r.status_code == 200, r.text
        item = r.json()
        assert item["product_id"] == sample_product_id
        assert item["qty"] == 1
        assert item["product"]["id"] == sample_product_id
        item_id = item["id"]

        # Idempotent add (same product+size) should bump qty, not create new
        r2 = session_client.post(f"{API}/cart", json=payload, headers=auth_headers, timeout=15)
        assert r2.status_code == 200
        assert r2.json()["id"] == item_id
        assert r2.json()["qty"] == 2

        # GET cart
        r3 = session_client.get(f"{API}/cart", headers=auth_headers, timeout=15)
        assert r3.status_code == 200
        cart = r3.json()
        assert any(c["id"] == item_id and c["qty"] == 2 for c in cart)

        # DELETE
        r4 = session_client.delete(f"{API}/cart/{item_id}", headers=auth_headers, timeout=15)
        assert r4.status_code == 200

        # Verify removal
        r5 = session_client.get(f"{API}/cart", headers=auth_headers, timeout=15)
        assert all(c["id"] != item_id for c in r5.json())


# ---------------------------------------------------------------------------
# Wishlist
# ---------------------------------------------------------------------------
class TestWishlist:
    def test_wishlist_flow(self, session_client, auth_headers, sample_product_id):
        # Clear
        r = session_client.get(f"{API}/wishlist", headers=auth_headers, timeout=15)
        for it in r.json():
            session_client.delete(f"{API}/wishlist/{it['id']}", headers=auth_headers, timeout=15)

        r = session_client.post(f"{API}/wishlist",
                                json={"product_id": sample_product_id},
                                headers=auth_headers, timeout=15)
        assert r.status_code == 200
        wid = r.json()["id"]
        assert r.json()["product"]["id"] == sample_product_id

        # Idempotent
        r2 = session_client.post(f"{API}/wishlist",
                                 json={"product_id": sample_product_id},
                                 headers=auth_headers, timeout=15)
        assert r2.status_code == 200
        assert r2.json()["id"] == wid

        r3 = session_client.get(f"{API}/wishlist", headers=auth_headers, timeout=15)
        assert any(w["id"] == wid for w in r3.json())

        r4 = session_client.delete(f"{API}/wishlist/{wid}", headers=auth_headers, timeout=15)
        assert r4.status_code == 200


# ---------------------------------------------------------------------------
# Orders
# ---------------------------------------------------------------------------
class TestOrders:
    def test_order_creation_clears_cart_and_totals(self, session_client, auth_headers, sample_product_id):
        # Make sure cart is empty
        r = session_client.get(f"{API}/cart", headers=auth_headers, timeout=15)
        for it in r.json():
            session_client.delete(f"{API}/cart/{it['id']}", headers=auth_headers, timeout=15)

        # Add 2 items to cart
        for _ in range(2):
            session_client.post(f"{API}/cart",
                                json={"product_id": sample_product_id, "size": "M", "qty": 1},
                                headers=auth_headers, timeout=15)

        # Get product price
        p = session_client.get(f"{API}/products/{sample_product_id}", timeout=15).json()
        expected_total = round(p["price"] * 2, 2)

        # Create order
        body = {
            "items": [{"product_id": sample_product_id, "size": "M", "qty": 2}],
            "address": "1 Test St, Test City",
            "full_name": TEST_NAME,
        }
        r = session_client.post(f"{API}/orders", json=body, headers=auth_headers, timeout=20)
        assert r.status_code == 200, r.text
        order = r.json()
        assert order["status"] == "confirmed"
        assert order["total"] == expected_total
        assert order["items"][0]["product_id"] == sample_product_id
        assert order["items"][0]["qty"] == 2

        # Cart should be cleared
        r2 = session_client.get(f"{API}/cart", headers=auth_headers, timeout=15)
        assert r2.json() == []

        # Order should appear in list
        r3 = session_client.get(f"{API}/orders", headers=auth_headers, timeout=15)
        assert any(o["id"] == order["id"] for o in r3.json())


# ---------------------------------------------------------------------------
# AI Assistant chat
# ---------------------------------------------------------------------------
class TestAssistant:
    def test_chat_and_context(self, session_client, auth_headers):
        # First message
        r = session_client.post(f"{API}/assistant/chat",
                                json={"message": "I need an outfit for a winter wedding. My favorite color is navy."},
                                headers=auth_headers, timeout=60)
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["session_id"]
        assert isinstance(data["reply"], str) and len(data["reply"].strip()) > 0
        sid = data["session_id"]

        # Follow-up referencing prior context
        r2 = session_client.post(f"{API}/assistant/chat",
                                 json={"session_id": sid, "message": "What color did I just say I liked?"},
                                 headers=auth_headers, timeout=60)
        assert r2.status_code == 200, r2.text
        reply2 = r2.json()["reply"].lower()
        assert "navy" in reply2, f"Context not maintained — reply: {reply2}"

        # History
        r3 = session_client.get(f"{API}/assistant/history/{sid}", headers=auth_headers, timeout=15)
        assert r3.status_code == 200
        hist = r3.json()
        assert hist["session_id"] == sid
        assert len(hist["messages"]) >= 4  # 2 user + 2 assistant


# ---------------------------------------------------------------------------
# Virtual Try-On
# ---------------------------------------------------------------------------
def _make_placeholder_png_b64(size=256):
    img = Image.new("RGB", (size, size), color=(200, 180, 160))
    # add a vertical "person" silhouette
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    d.ellipse([(size//2-30, 30), (size//2+30, 90)], fill=(220, 200, 180))  # head
    d.rectangle([(size//2-40, 90), (size//2+40, size-20)], fill=(120, 100, 90))  # torso
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


class TestTryOn:
    def test_tryon_endpoint(self, session_client, auth_headers, sample_product_id):
        b64 = _make_placeholder_png_b64()
        r = session_client.post(f"{API}/tryon",
                                json={"product_id": sample_product_id, "user_image_base64": b64},
                                headers=auth_headers, timeout=120)
        # 200 success OR 502 if model rejects synthetic image
        assert r.status_code in (200, 502), f"Unexpected status {r.status_code}: {r.text}"
        if r.status_code == 200:
            data = r.json()
            assert data["product_id"] == sample_product_id
            assert isinstance(data["result_image_base64"], str)
            assert len(data["result_image_base64"]) > 100
        else:
            print(f"Try-on returned 502 (acceptable per spec): {r.text[:200]}")

    def test_tryon_history(self, session_client, auth_headers):
        r = session_client.get(f"{API}/tryon/history", headers=auth_headers, timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json(), list)


# ---------------------------------------------------------------------------
# Personalised recommendations
# ---------------------------------------------------------------------------
class TestForYou:
    def test_for_you_returns_products(self, session_client, auth_headers):
        r = session_client.get(f"{API}/recommendations/for-you",
                               headers=auth_headers, timeout=20)
        assert r.status_code == 200
        items = r.json()
        assert isinstance(items, list)
        assert len(items) >= 1
        assert "id" in items[0]
