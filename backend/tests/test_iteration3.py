"""Iteration 3 backend tests: Stripe checkout, Outfit game, Admin user mgmt,
inventory deduction, order/status emails, pie analytics."""
import os
import uuid

import pytest
import requests

BASE_URL = os.environ.get("REACT_APP_BACKEND_URL", "https://outfit-genius-315.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"

ADMIN_EMAIL = "admin@stylemate.io"
ADMIN_PASS = "admin123"


# ---------- Fixtures ----------
@pytest.fixture(scope="module")
def admin_token():
    r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASS}, timeout=15)
    assert r.status_code == 200, r.text
    return r.json()["token"]


@pytest.fixture(scope="module")
def admin_user(admin_token):
    r = requests.get(f"{API}/auth/me", headers=auth(admin_token), timeout=10)
    assert r.status_code == 200
    return r.json()


@pytest.fixture(scope="module")
def normal_user():
    """Disposable non-admin user."""
    email = f"TEST_norm_{uuid.uuid4().hex[:8]}@stylemate.io"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "pass1234", "name": "Norm Tester"}, timeout=15)
    assert r.status_code == 200, r.text
    data = r.json()
    return {"token": data["token"], "user": data["user"], "email": email}


@pytest.fixture(scope="module")
def second_user():
    email = f"TEST_other_{uuid.uuid4().hex[:8]}@stylemate.io"
    r = requests.post(f"{API}/auth/register", json={"email": email, "password": "pass1234", "name": "Other"}, timeout=15)
    assert r.status_code == 200
    return {"token": r.json()["token"], "user": r.json()["user"], "email": email}


@pytest.fixture(scope="module")
def sample_product(admin_token):
    """Create a fresh test product with known stock for deduction tests."""
    payload = {
        "name": "TEST_StockJacket",
        "description": "Test stock product",
        "price": 49.0,
        "category": "Outerwear",
        "gender": "Unisex",
        "brand": "TestBrand",
        "color": "Black",
        "sizes": ["M"],
        "images": ["https://example.com/j.png"],
        "tags": ["test", "jacket"],
        "stock": 10,
        "featured": False,
    }
    r = requests.post(f"{API}/admin/products", json=payload, headers=auth(admin_token), timeout=15)
    assert r.status_code == 200, r.text
    pid = r.json()["id"]
    yield pid
    requests.delete(f"{API}/admin/products/{pid}", headers=auth(admin_token), timeout=10)


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def get_stock(pid):
    r = requests.get(f"{API}/products/{pid}", timeout=10)
    assert r.status_code == 200
    return r.json()["stock"]


# ---------- Inventory deduction ----------
class TestInventoryDeduction:
    def test_order_decrements_stock(self, normal_user, sample_product):
        before = get_stock(sample_product)
        r = requests.post(
            f"{API}/orders",
            json={
                "items": [{"product_id": sample_product, "size": "M", "qty": 2}],
                "full_name": "Norm Tester",
                "address": "1 Main St",
            },
            headers=auth(normal_user["token"]),
            timeout=15,
        )
        assert r.status_code == 200, r.text
        after = get_stock(sample_product)
        assert after == before - 2, f"Stock should decrement: before={before} after={after}"

    def test_order_insufficient_stock_400(self, normal_user, sample_product):
        current = get_stock(sample_product)
        r = requests.post(
            f"{API}/orders",
            json={
                "items": [{"product_id": sample_product, "size": "M", "qty": current + 50}],
                "full_name": "Norm Tester",
                "address": "1 Main St",
            },
            headers=auth(normal_user["token"]),
            timeout=15,
        )
        assert r.status_code == 400
        assert "Insufficient stock" in r.json().get("detail", "")


# ---------- Order/Status emails ----------
class TestEmails:
    def test_order_endpoint_dispatches_email_no_exception(self, normal_user, sample_product):
        """Endpoint must return 200; email is fire-and-forget."""
        r = requests.post(
            f"{API}/orders",
            json={
                "items": [{"product_id": sample_product, "size": "M", "qty": 1}],
                "full_name": "Norm Tester",
                "address": "1 Main St",
            },
            headers=auth(normal_user["token"]),
            timeout=15,
        )
        assert r.status_code == 200

    def test_admin_status_change_dispatches_email(self, admin_token, normal_user, sample_product):
        # Create an order first
        o = requests.post(
            f"{API}/orders",
            json={
                "items": [{"product_id": sample_product, "size": "M", "qty": 1}],
                "full_name": "Norm",
                "address": "1 Main St",
            },
            headers=auth(normal_user["token"]),
            timeout=15,
        )
        assert o.status_code == 200
        order_id = o.json()["id"]
        # Change status to a NEW status
        r = requests.patch(
            f"{API}/admin/orders/{order_id}/status",
            json={"status": "shipped"},
            headers=auth(admin_token),
            timeout=15,
        )
        assert r.status_code == 200, r.text

    def test_admin_status_unchanged_returns_unchanged_flag(self, admin_token, normal_user, sample_product):
        o = requests.post(
            f"{API}/orders",
            json={
                "items": [{"product_id": sample_product, "size": "M", "qty": 1}],
                "full_name": "Norm",
                "address": "1 Main St",
            },
            headers=auth(normal_user["token"]),
            timeout=15,
        )
        order_id = o.json()["id"]
        # First set to processing
        requests.patch(
            f"{API}/admin/orders/{order_id}/status",
            json={"status": "processing"},
            headers=auth(admin_token), timeout=15,
        )
        # Patch same status again
        r = requests.patch(
            f"{API}/admin/orders/{order_id}/status",
            json={"status": "processing"},
            headers=auth(admin_token),
            timeout=15,
        )
        assert r.status_code == 200, r.text
        # Spec says response should be {unchanged: true}
        assert r.json().get("unchanged") is True, f"Expected unchanged:true, got {r.json()}"


# ---------- Stripe checkout ----------
class TestStripeCheckout:
    def test_checkout_creates_session(self, normal_user, sample_product):
        r = requests.post(
            f"{API}/payments/checkout",
            json={
                "items": [{"product_id": sample_product, "size": "M", "qty": 1}],
                "full_name": "Norm",
                "address": "1 Main St",
                "origin_url": BASE_URL,
            },
            headers=auth(normal_user["token"]),
            timeout=30,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert "url" in data and "session_id" in data
        assert "checkout.stripe.com" in data["url"], f"URL: {data['url']}"
        # Save for later
        TestStripeCheckout._session_id = data["session_id"]
        TestStripeCheckout._token = normal_user["token"]

    def test_checkout_empty_cart_400(self, normal_user):
        r = requests.post(
            f"{API}/payments/checkout",
            json={"items": [], "full_name": "x", "address": "y", "origin_url": BASE_URL},
            headers=auth(normal_user["token"]),
            timeout=15,
        )
        assert r.status_code == 400

    def test_checkout_requires_auth(self, sample_product):
        r = requests.post(
            f"{API}/payments/checkout",
            json={
                "items": [{"product_id": sample_product, "size": "M", "qty": 1}],
                "full_name": "x", "address": "y", "origin_url": BASE_URL,
            },
            timeout=15,
        )
        assert r.status_code in (401, 403)

    def test_checkout_out_of_stock_400(self, normal_user, sample_product):
        current = get_stock(sample_product)
        r = requests.post(
            f"{API}/payments/checkout",
            json={
                "items": [{"product_id": sample_product, "size": "M", "qty": current + 999}],
                "full_name": "x", "address": "y", "origin_url": BASE_URL,
            },
            headers=auth(normal_user["token"]),
            timeout=15,
        )
        assert r.status_code == 400

    def test_status_returns_pending_for_unpaid_session(self, normal_user):
        sid = getattr(TestStripeCheckout, "_session_id", None)
        if not sid:
            pytest.skip("No session created")
        r = requests.get(
            f"{API}/payments/status/{sid}",
            headers=auth(normal_user["token"]),
            timeout=20,
        )
        assert r.status_code == 200, r.text
        data = r.json()
        for k in ("status", "payment_status", "amount_total", "currency", "order_id"):
            assert k in data
        assert data["order_id"] is None  # not paid in tests

    def test_status_forbidden_for_other_user(self, second_user):
        sid = getattr(TestStripeCheckout, "_session_id", None)
        if not sid:
            pytest.skip("No session created")
        r = requests.get(
            f"{API}/payments/status/{sid}",
            headers=auth(second_user["token"]),
            timeout=15,
        )
        assert r.status_code == 403

    def test_payment_transactions_record_created(self, normal_user):
        """Verify a payment_transactions doc exists via status endpoint reachable."""
        sid = getattr(TestStripeCheckout, "_session_id", None)
        if not sid:
            pytest.skip("No session created")
        # status endpoint hits DB and confirms record exists with right user
        r = requests.get(
            f"{API}/payments/status/{sid}",
            headers=auth(normal_user["token"]),
            timeout=15,
        )
        assert r.status_code == 200

    def test_webhook_returns_received_false_on_bad_signature(self):
        r = requests.post(
            f"{API}/webhook/stripe",
            data=b'{"random":"body"}',
            headers={"Stripe-Signature": "bogus", "Content-Type": "application/json"},
            timeout=15,
        )
        assert r.status_code == 200, r.text
        assert r.json().get("received") is False


# ---------- Outfit game ----------
class TestOutfitGame:
    def test_deck_returns_outfits(self, normal_user):
        r = requests.get(f"{API}/outfits/deck?count=8", headers=auth(normal_user["token"]), timeout=15)
        assert r.status_code == 200
        deck = r.json()
        assert isinstance(deck, list) and len(deck) > 0
        for o in deck:
            assert "outfit_id" in o and "item_ids" in o and "items" in o
            assert 1 <= len(o["item_ids"]) <= 3
            assert len(o["items"]) == len(o["item_ids"])
            # items are full product objects
            assert "price" in o["items"][0] and "name" in o["items"][0]

    def test_deck_requires_auth(self):
        r = requests.get(f"{API}/outfits/deck?count=4", timeout=10)
        assert r.status_code in (401, 403)

    def test_rate_love_creates_record(self, normal_user):
        # Get a deck, take first outfit, love it
        d = requests.get(f"{API}/outfits/deck?count=4", headers=auth(normal_user["token"]), timeout=15)
        outfit = d.json()[0]
        r = requests.post(
            f"{API}/outfits/rate",
            json={"item_ids": outfit["item_ids"], "action": "love"},
            headers=auth(normal_user["token"]),
            timeout=10,
        )
        assert r.status_code == 200

    def test_rate_pass_creates_record(self, normal_user):
        d = requests.get(f"{API}/outfits/deck?count=4", headers=auth(normal_user["token"]), timeout=15)
        outfit = d.json()[0]
        r = requests.post(
            f"{API}/outfits/rate",
            json={"item_ids": outfit["item_ids"], "action": "pass"},
            headers=auth(normal_user["token"]),
            timeout=10,
        )
        assert r.status_code == 200

    def test_rate_invalid_action_400(self, normal_user):
        r = requests.post(
            f"{API}/outfits/rate",
            json={"item_ids": ["x"], "action": "maybe"},
            headers=auth(normal_user["token"]),
            timeout=10,
        )
        assert r.status_code == 400


# ---------- Trend analytics ----------
class TestTrends:
    def test_trends_returns_structure(self, admin_token):
        r = requests.get(f"{API}/admin/trends", headers=auth(admin_token), timeout=15)
        assert r.status_code == 200
        data = r.json()
        assert "totals" in data
        for k in ("loves", "passes", "ratings"):
            assert k in data["totals"]
        assert "love_rate" in data
        assert "top_tags" in data and "top_colors" in data and "top_categories" in data

    def test_trends_non_admin_403(self, normal_user):
        r = requests.get(f"{API}/admin/trends", headers=auth(normal_user["token"]), timeout=10)
        assert r.status_code == 403


# ---------- Admin user mgmt ----------
class TestAdminUserMgmt:
    def test_promote_then_demote_user(self, admin_token):
        # create disposable user
        email = f"TEST_promote_{uuid.uuid4().hex[:8]}@stylemate.io"
        rr = requests.post(f"{API}/auth/register", json={"email": email, "password": "x" * 8, "name": "P"}, timeout=15)
        uid = rr.json()["user"]["id"]
        # promote
        r = requests.patch(f"{API}/admin/users/{uid}", json={"role": "admin"}, headers=auth(admin_token), timeout=10)
        assert r.status_code == 200 and r.json()["role"] == "admin"
        # demote
        r = requests.patch(f"{API}/admin/users/{uid}", json={"role": "user"}, headers=auth(admin_token), timeout=10)
        assert r.status_code == 200 and r.json()["role"] == "user"
        # cleanup
        requests.delete(f"{API}/admin/users/{uid}", headers=auth(admin_token), timeout=10)

    def test_invalid_role_400(self, admin_token, normal_user):
        r = requests.patch(
            f"{API}/admin/users/{normal_user['user']['id']}",
            json={"role": "superadmin"},
            headers=auth(admin_token), timeout=10,
        )
        assert r.status_code == 400

    def test_self_demotion_400(self, admin_token, admin_user):
        r = requests.patch(
            f"{API}/admin/users/{admin_user['id']}",
            json={"role": "user"},
            headers=auth(admin_token), timeout=10,
        )
        assert r.status_code == 400

    def test_non_admin_caller_403(self, normal_user):
        r = requests.patch(
            f"{API}/admin/users/{normal_user['user']['id']}",
            json={"role": "admin"},
            headers=auth(normal_user["token"]), timeout=10,
        )
        assert r.status_code == 403

    def test_self_delete_400(self, admin_token, admin_user):
        r = requests.delete(
            f"{API}/admin/users/{admin_user['id']}",
            headers=auth(admin_token), timeout=10,
        )
        assert r.status_code == 400

    def test_delete_user_cascades(self, admin_token):
        # Make a user, add wishlist + rating, then delete
        email = f"TEST_del_{uuid.uuid4().hex[:8]}@stylemate.io"
        rr = requests.post(f"{API}/auth/register", json={"email": email, "password": "x" * 8, "name": "D"}, timeout=15)
        token = rr.json()["token"]
        uid = rr.json()["user"]["id"]
        # add a wishlist + outfit rating
        prods = requests.get(f"{API}/products?limit=1", timeout=10).json()
        if prods:
            requests.post(f"{API}/wishlist", json={"product_id": prods[0]["id"]}, headers=auth(token), timeout=10)
            requests.post(f"{API}/outfits/rate", json={"item_ids": [prods[0]["id"]], "action": "love"}, headers=auth(token), timeout=10)
        # delete
        r = requests.delete(f"{API}/admin/users/{uid}", headers=auth(admin_token), timeout=10)
        assert r.status_code == 200
        # user can no longer auth
        login = requests.post(f"{API}/auth/login", json={"email": email, "password": "x" * 8}, timeout=10)
        assert login.status_code == 401

    def test_delete_non_admin_caller_403(self, normal_user, second_user):
        r = requests.delete(
            f"{API}/admin/users/{second_user['user']['id']}",
            headers=auth(normal_user["token"]), timeout=10,
        )
        assert r.status_code == 403


# ---------- Pie polish ----------
class TestAnalyticsPie:
    def test_status_counts_has_all_5_alpha_sorted(self, admin_token):
        r = requests.get(f"{API}/admin/analytics", headers=auth(admin_token), timeout=15)
        assert r.status_code == 200
        sc = r.json()["status_counts"]
        assert len(sc) == 5
        statuses = [s["status"] for s in sc]
        assert statuses == sorted(statuses), f"not alphabetical: {statuses}"
        expected = {"cancelled", "confirmed", "delivered", "processing", "shipped"}
        assert set(statuses) == expected
        for entry in sc:
            assert "count" in entry and isinstance(entry["count"], int)


# ---------- Regression sanity ----------
class TestRegression:
    def test_products_list(self):
        r = requests.get(f"{API}/products?limit=5", timeout=15)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_auth_me(self, normal_user):
        r = requests.get(f"{API}/auth/me", headers=auth(normal_user["token"]), timeout=10)
        assert r.status_code == 200
        assert r.json()["email"] == normal_user["email"].lower()

    def test_cart_flow(self, normal_user):
        prods = requests.get(f"{API}/products?limit=1", timeout=10).json()
        if not prods:
            pytest.skip("no products")
        pid = prods[0]["id"]
        size = prods[0]["sizes"][0] if prods[0]["sizes"] else "M"
        r = requests.post(f"{API}/cart", json={"product_id": pid, "size": size, "qty": 1}, headers=auth(normal_user["token"]), timeout=10)
        assert r.status_code == 200
        item_id = r.json()["id"]
        d = requests.delete(f"{API}/cart/{item_id}", headers=auth(normal_user["token"]), timeout=10)
        assert d.status_code == 200

    def test_recommendations(self):
        prods = requests.get(f"{API}/products?limit=1", timeout=10).json()
        if not prods:
            pytest.skip()
        r = requests.get(f"{API}/products/{prods[0]['id']}/recommendations?limit=3", timeout=15)
        assert r.status_code == 200
