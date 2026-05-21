"""StyleMate iteration 2 backend tests - admin, reviews, image-search.

Covers:
- Admin auth (admin/non-admin roles + 403 enforcement)
- Admin products CRUD + cascade cleanup
- Admin users list (no password_hash)
- Admin orders + status transitions + invalid status
- Admin analytics structure
- Reviews CRUD + rating-summary + validation
- Image-similarity search via Gemini Vision
"""
import base64
import io
import os
import uuid

import pytest
import requests
from PIL import Image

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL")
if not BASE_URL:
    env_path = "/app/frontend/.env"
    if os.path.exists(env_path):
        for line in open(env_path):
            if line.startswith("REACT_APP_BACKEND_URL"):
                BASE_URL = line.split("=", 1)[1].strip()
                break
BASE_URL = BASE_URL.rstrip("/")
API = f"{BASE_URL}/api"

ADMIN_EMAIL = "admin@stylemate.io"
ADMIN_PASSWORD = "admin123"
TESTER_EMAIL = "tester@stylemate.io"
TESTER_PASSWORD = "stylemate123"


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def http():
    s = requests.Session()
    s.headers.update({"Content-Type": "application/json"})
    return s


def _login(http, email, password):
    r = http.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=20)
    return r


@pytest.fixture(scope="module")
def admin_token(http):
    r = _login(http, ADMIN_EMAIL, ADMIN_PASSWORD)
    if r.status_code != 200:
        pytest.skip(f"Admin login failed: {r.status_code} {r.text}")
    return r.json()["token"], r.json()["user"]


@pytest.fixture(scope="module")
def admin_headers(admin_token):
    return {"Authorization": f"Bearer {admin_token[0]}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def nonadmin_creds(http):
    """Register a brand-new normal user (random email) to ensure role=user."""
    email = f"normal_{uuid.uuid4().hex[:8]}@stylemate.io"
    password = "userpass123"
    r = http.post(f"{API}/auth/register",
                  json={"email": email, "password": password, "name": "Normal User"},
                  timeout=20)
    if r.status_code != 200:
        pytest.skip(f"Register failed: {r.status_code} {r.text}")
    data = r.json()
    return data["token"], data["user"]


@pytest.fixture(scope="module")
def nonadmin_headers(nonadmin_creds):
    return {"Authorization": f"Bearer {nonadmin_creds[0]}", "Content-Type": "application/json"}


# ---------------------------------------------------------------------------
# Admin auth role enforcement
# ---------------------------------------------------------------------------
class TestAdminAuth:
    def test_admin_login_role(self, admin_token):
        token, user = admin_token
        assert user["role"] == "admin", f"Expected admin role, got {user}"
        assert user["email"] == ADMIN_EMAIL

    def test_tester_promoted_admin(self, http):
        r = _login(http, TESTER_EMAIL, TESTER_PASSWORD)
        # tester may not exist yet — that's still acceptable per spec, but on a previous
        # iteration tester was registered. If login succeeds, role must be admin.
        if r.status_code == 200:
            assert r.json()["user"]["role"] == "admin", "tester@stylemate.io must be promoted to admin"

    def test_nonadmin_role_is_user(self, nonadmin_creds):
        _, user = nonadmin_creds
        assert user["role"] != "admin", "Newly registered user must NOT be admin"

    def test_nonadmin_blocked_users(self, http, nonadmin_headers):
        r = http.get(f"{API}/admin/users", headers=nonadmin_headers, timeout=15)
        assert r.status_code == 403, r.text

    def test_nonadmin_blocked_orders(self, http, nonadmin_headers):
        r = http.get(f"{API}/admin/orders", headers=nonadmin_headers, timeout=15)
        assert r.status_code == 403

    def test_nonadmin_blocked_analytics(self, http, nonadmin_headers):
        r = http.get(f"{API}/admin/analytics", headers=nonadmin_headers, timeout=15)
        assert r.status_code == 403

    def test_admin_endpoints_require_auth(self, http):
        r = http.get(f"{API}/admin/users", timeout=15)
        assert r.status_code == 401


# ---------------------------------------------------------------------------
# Admin products CRUD
# ---------------------------------------------------------------------------
class TestAdminProductsCRUD:
    def test_full_crud_with_cascade(self, http, admin_headers, nonadmin_headers):
        # CREATE
        payload = {
            "name": "TEST_AdminJacket",
            "description": "test jacket for admin CRUD",
            "price": 49.99,
            "category": "Outerwear",
            "gender": "Unisex",
            "brand": "TestBrand",
            "color": "Navy",
            "sizes": ["S", "M", "L"],
            "images": ["https://example.com/x.jpg"],
            "tags": ["jacket", "test"],
            "stock": 5,
            "featured": False,
        }
        r = http.post(f"{API}/admin/products", json=payload, headers=admin_headers, timeout=20)
        assert r.status_code == 200, r.text
        created = r.json()
        assert "id" in created and created["name"] == payload["name"]
        assert created["price"] == 49.99
        pid = created["id"]

        # GET verifies persistence (public endpoint)
        r2 = http.get(f"{API}/products/{pid}", timeout=20)
        assert r2.status_code == 200
        assert r2.json()["name"] == payload["name"]

        # UPDATE
        payload2 = dict(payload)
        payload2["name"] = "TEST_AdminJacket_v2"
        payload2["price"] = 59.99
        r3 = http.put(f"{API}/admin/products/{pid}", json=payload2, headers=admin_headers, timeout=20)
        assert r3.status_code == 200
        assert r3.json()["name"] == "TEST_AdminJacket_v2"
        assert r3.json()["price"] == 59.99

        # Verify update persisted via GET
        r3v = http.get(f"{API}/products/{pid}", timeout=20)
        assert r3v.json()["name"] == "TEST_AdminJacket_v2"

        # Add related cart + wishlist + review entries to test cascade
        # Use nonadmin user for cart/wishlist (admin works too)
        http.post(f"{API}/cart",
                  json={"product_id": pid, "size": "M", "qty": 1},
                  headers=nonadmin_headers, timeout=15)
        http.post(f"{API}/wishlist",
                  json={"product_id": pid},
                  headers=nonadmin_headers, timeout=15)
        rv = http.post(f"{API}/products/{pid}/reviews",
                       json={"rating": 5, "comment": "TEST review"},
                       headers=nonadmin_headers, timeout=15)
        assert rv.status_code == 200, rv.text

        # Sanity: review exists
        rs = http.get(f"{API}/products/{pid}/reviews", timeout=15)
        assert any(rv_item["comment"] == "TEST review" for rv_item in rs.json())

        # DELETE
        r4 = http.delete(f"{API}/admin/products/{pid}", headers=admin_headers, timeout=20)
        assert r4.status_code == 200
        assert r4.json().get("ok") is True

        # Confirm deletion
        r5 = http.get(f"{API}/products/{pid}", timeout=15)
        assert r5.status_code == 404

        # Cascade: reviews should be empty
        rs2 = http.get(f"{API}/products/{pid}/reviews", timeout=15)
        assert rs2.status_code == 200 and rs2.json() == []

        # Cascade: cart should no longer contain pid for nonadmin
        cart = http.get(f"{API}/cart", headers=nonadmin_headers, timeout=15).json()
        assert all(c["product_id"] != pid for c in cart)
        wl = http.get(f"{API}/wishlist", headers=nonadmin_headers, timeout=15).json()
        assert all(w["product_id"] != pid for w in wl)

    def test_update_nonexistent_404(self, http, admin_headers):
        payload = {
            "name": "x", "description": "x", "price": 1.0, "category": "x", "gender": "Unisex",
            "brand": "x", "color": "x", "sizes": ["M"], "images": ["http://x"], "tags": ["x"], "stock": 1,
        }
        r = http.put(f"{API}/admin/products/nope-{uuid.uuid4()}", json=payload, headers=admin_headers, timeout=15)
        assert r.status_code == 404

    def test_delete_nonexistent_404(self, http, admin_headers):
        r = http.delete(f"{API}/admin/products/nope-{uuid.uuid4()}", headers=admin_headers, timeout=15)
        assert r.status_code == 404

    def test_nonadmin_cannot_create(self, http, nonadmin_headers):
        payload = {
            "name": "x", "description": "x", "price": 1.0, "category": "x", "gender": "Unisex",
            "brand": "x", "color": "x", "sizes": ["M"], "images": ["http://x"], "tags": ["x"], "stock": 1,
        }
        r = http.post(f"{API}/admin/products", json=payload, headers=nonadmin_headers, timeout=15)
        assert r.status_code == 403


# ---------------------------------------------------------------------------
# Admin users
# ---------------------------------------------------------------------------
class TestAdminUsers:
    def test_users_no_password_hash(self, http, admin_headers):
        r = http.get(f"{API}/admin/users", headers=admin_headers, timeout=15)
        assert r.status_code == 200
        users = r.json()
        assert isinstance(users, list) and len(users) >= 1
        for u in users:
            assert "password_hash" not in u, f"password_hash leaked! {u}"
            assert "_id" not in u
            assert "email" in u and "role" in u


# ---------------------------------------------------------------------------
# Admin orders
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def created_order_id(http, nonadmin_headers):
    """Create an order as a normal user so admin has something to mutate."""
    prods = http.get(f"{API}/products", timeout=15).json()
    pid = prods[0]["id"]
    http.post(f"{API}/cart",
              json={"product_id": pid, "size": "M", "qty": 1},
              headers=nonadmin_headers, timeout=15)
    body = {
        "items": [{"product_id": pid, "size": "M", "qty": 1}],
        "address": "1 Admin Test St",
        "full_name": "Normal User",
    }
    r = http.post(f"{API}/orders", json=body, headers=nonadmin_headers, timeout=20)
    assert r.status_code == 200, r.text
    return r.json()["id"]


class TestAdminOrders:
    def test_list_orders_hydrated(self, http, admin_headers, created_order_id):
        r = http.get(f"{API}/admin/orders", headers=admin_headers, timeout=15)
        assert r.status_code == 200
        orders = r.json()
        assert any(o["id"] == created_order_id for o in orders)
        for o in orders:
            assert "user_name" in o and "user_email" in o
            assert "_id" not in o

    def test_valid_status_transitions(self, http, admin_headers, created_order_id):
        for st in ["processing", "shipped", "delivered"]:
            r = http.patch(f"{API}/admin/orders/{created_order_id}/status",
                           json={"status": st}, headers=admin_headers, timeout=15)
            assert r.status_code == 200, r.text
            assert r.json()["status"] == st

        # Verify via list
        orders = http.get(f"{API}/admin/orders", headers=admin_headers, timeout=15).json()
        match = next((o for o in orders if o["id"] == created_order_id), None)
        assert match and match["status"] == "delivered"

    def test_invalid_status_400(self, http, admin_headers, created_order_id):
        r = http.patch(f"{API}/admin/orders/{created_order_id}/status",
                       json={"status": "bogus-status"}, headers=admin_headers, timeout=15)
        assert r.status_code == 400

    def test_status_update_nonexistent_404(self, http, admin_headers):
        r = http.patch(f"{API}/admin/orders/nope-{uuid.uuid4()}/status",
                       json={"status": "shipped"}, headers=admin_headers, timeout=15)
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Admin analytics
# ---------------------------------------------------------------------------
class TestAdminAnalytics:
    def test_analytics_shape(self, http, admin_headers):
        r = http.get(f"{API}/admin/analytics", headers=admin_headers, timeout=20)
        assert r.status_code == 200
        data = r.json()
        for k in ["totals", "sales_series", "top_products", "status_counts"]:
            assert k in data, f"missing key {k}"
        for k in ["users", "products", "orders", "revenue"]:
            assert k in data["totals"], f"missing totals.{k}"
        assert isinstance(data["sales_series"], list)
        assert isinstance(data["top_products"], list)
        assert isinstance(data["status_counts"], list)
        assert data["totals"]["users"] >= 1
        assert data["totals"]["products"] >= 1


# ---------------------------------------------------------------------------
# Reviews
# ---------------------------------------------------------------------------
class TestReviews:
    def test_review_flow_and_summary(self, http, nonadmin_headers):
        prods = http.get(f"{API}/products", timeout=15).json()
        pid = prods[1]["id"]  # use 2nd product to avoid collisions

        # Baseline summary
        r0 = http.get(f"{API}/products/{pid}/rating-summary", timeout=15)
        assert r0.status_code == 200
        base = r0.json()
        assert "avg_rating" in base and "count" in base
        base_count = base["count"]

        # Submit a review
        r = http.post(f"{API}/products/{pid}/reviews",
                      json={"rating": 4, "comment": "TEST: nice fit"},
                      headers=nonadmin_headers, timeout=15)
        assert r.status_code == 200, r.text
        rev = r.json()
        assert rev["rating"] == 4
        assert rev["product_id"] == pid
        assert rev["user_name"]
        assert "id" in rev

        # GET reviews
        r2 = http.get(f"{API}/products/{pid}/reviews", timeout=15)
        assert r2.status_code == 200
        assert any(rv["id"] == rev["id"] for rv in r2.json())

        # Summary should increase count
        r3 = http.get(f"{API}/products/{pid}/rating-summary", timeout=15)
        assert r3.json()["count"] == base_count + 1
        assert 1 <= r3.json()["avg_rating"] <= 5

    def test_review_validation_rating_out_of_range(self, http, nonadmin_headers):
        prods = http.get(f"{API}/products", timeout=15).json()
        pid = prods[0]["id"]
        for bad in [0, 6, -1, 99]:
            r = http.post(f"{API}/products/{pid}/reviews",
                          json={"rating": bad, "comment": "bad"},
                          headers=nonadmin_headers, timeout=15)
            assert r.status_code == 422, f"rating={bad} should be 422, got {r.status_code}"

    def test_review_requires_auth(self, http):
        prods = http.get(f"{API}/products", timeout=15).json()
        pid = prods[0]["id"]
        r = http.post(f"{API}/products/{pid}/reviews",
                      json={"rating": 5, "comment": "noauth"}, timeout=15)
        assert r.status_code == 401

    def test_review_for_missing_product_404(self, http, nonadmin_headers):
        r = http.post(f"{API}/products/nope-{uuid.uuid4()}/reviews",
                      json={"rating": 5, "comment": "x"},
                      headers=nonadmin_headers, timeout=15)
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Image search
# ---------------------------------------------------------------------------
def _solid_png_b64(color=(40, 60, 120), size=256):
    img = Image.new("RGB", (size, size), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


class TestImageSearch:
    def test_image_search_returns_list(self, http, nonadmin_headers):
        b64 = _solid_png_b64()
        r = http.post(f"{API}/search/by-image",
                      json={"image_base64": b64},
                      headers=nonadmin_headers, timeout=90)
        assert r.status_code in (200, 502), f"{r.status_code} {r.text[:200]}"
        if r.status_code == 200:
            items = r.json()
            assert isinstance(items, list)
            assert len(items) <= 12
            if items:
                assert "id" in items[0]
        else:
            print("Gemini Vision returned 502 (acceptable per spec)")

    def test_image_search_requires_auth(self, http):
        b64 = _solid_png_b64()
        r = http.post(f"{API}/search/by-image",
                      json={"image_base64": b64}, timeout=30)
        assert r.status_code == 401


# ---------------------------------------------------------------------------
# Regression - core flows still working
# ---------------------------------------------------------------------------
class TestRegression:
    def test_products_list(self, http):
        r = http.get(f"{API}/products", timeout=15)
        assert r.status_code == 200 and len(r.json()) >= 1

    def test_facets(self, http):
        r = http.get(f"{API}/products/facets", timeout=15)
        assert r.status_code == 200

    def test_for_you(self, http, nonadmin_headers):
        r = http.get(f"{API}/recommendations/for-you", headers=nonadmin_headers, timeout=20)
        assert r.status_code == 200 and isinstance(r.json(), list)

    def test_me_admin(self, http, admin_headers):
        r = http.get(f"{API}/auth/me", headers=admin_headers, timeout=15)
        assert r.status_code == 200
        assert r.json()["role"] == "admin"
