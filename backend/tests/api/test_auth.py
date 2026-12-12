from app.models import RefreshToken, User

from .conftest import ADMIN_EMAIL, ADMIN_PASSWORD, COMPANY_PASSWORD, register


def test_register_sets_httponly_cookies_and_returns_company_user(client):
    user = register(client)
    assert user["role"] == "company_user" and user["companyId"] and isinstance(user["id"], str)
    assert "password" not in str(user).lower()
    cookies = {c.name: c for c in client.c.cookies.jar}
    assert {"tiq_access", "tiq_refresh", "tiq_csrf"} <= set(cookies)
    assert cookies["tiq_refresh"].path == "/api/auth"
    me = client.get("/api/auth/me")
    assert me.status_code == 200 and me.json()["email"] == "owner@example.com"


def test_register_rejects_duplicate_email_and_weak_password(client, make_client):
    register(client)
    other = make_client()
    r = other.post("/api/auth/register", json={"legalName": "X Ltd", "companyType": "Private Limited Company", "district": "Dhaka", "email": "OWNER@example.com", "password": COMPANY_PASSWORD})
    assert r.status_code == 409
    r = other.post("/api/auth/register", json={"legalName": "X Ltd", "companyType": "Private Limited Company", "district": "Dhaka", "email": "n@example.com", "password": "short"})
    assert r.status_code == 422 and isinstance(r.json()["detail"], list)


def test_registration_cannot_create_admin(client, db):
    r = client.post(
        "/api/auth/register",
        json={"legalName": "Hack Ltd", "companyType": "Private Limited Company", "district": "Dhaka", "email": "h@example.com", "password": COMPANY_PASSWORD, "role": "admin"},
    )
    assert r.status_code == 201 and r.json()["role"] == "company_user"
    assert db.query(User).filter_by(role="admin").count() == 0


def test_login_failures_are_generic_and_throttled(make_client, db):
    api = make_client()
    register(api)
    api.post("/api/auth/logout")
    fresh = make_client()
    r = fresh.post("/api/auth/login", json={"email": "owner@example.com", "password": "WrongPass1"})
    assert r.status_code == 401 and r.json()["detail"] == "Incorrect email or password."
    r2 = fresh.post("/api/auth/login", json={"email": "nobody@example.com", "password": "WrongPass1"})
    assert r2.json()["detail"] == r.json()["detail"]
    for _ in range(10):
        fresh.post("/api/auth/login", json={"email": "owner@example.com", "password": "WrongPass1"})
    r = fresh.post("/api/auth/login", json={"email": "owner@example.com", "password": COMPANY_PASSWORD})
    assert r.status_code == 429


def test_csrf_header_required_for_unsafe_requests(company_client):
    r = company_client.c.post("/api/auth/logout")  # raw client: no X-CSRF-Token
    assert r.status_code == 403 and r.json()["code"] == "csrf_failed"
    r = company_client.c.post("/api/auth/logout", headers={"X-CSRF-Token": "wrong"})
    assert r.status_code == 403
    assert company_client.post("/api/auth/logout").status_code == 200


def test_refresh_rotates_and_detects_reuse(company_client, db):
    old = company_client.c.cookies.get("tiq_refresh")
    r = company_client.post("/api/auth/refresh")
    assert r.status_code == 200
    new = company_client.c.cookies.get("tiq_refresh")
    assert new and new != old
    stored = [t.token_hash for t in db.query(RefreshToken).all()]
    assert old not in stored and new not in stored  # only hashes are stored
    # Replaying the old token revokes the whole family.
    company_client.c.cookies.set("tiq_refresh", old, path="/api/auth")
    r = company_client.post("/api/auth/refresh")
    assert r.status_code == 401 and r.json()["code"] == "refresh_reused"
    db.expire_all()
    assert all(t.revoked_at is not None for t in db.query(RefreshToken).all())


def test_logout_revokes_refresh_token(company_client):
    token = company_client.c.cookies.get("tiq_refresh")
    assert company_client.post("/api/auth/logout").status_code == 200
    company_client.c.cookies.set("tiq_refresh", token, path="/api/auth")
    company_client.c.cookies.set("tiq_csrf", "x")
    r = company_client.c.post("/api/auth/refresh", headers={"X-CSRF-Token": "x"})
    assert r.status_code == 401


def test_change_password(company_client, make_client):
    r = company_client.post("/api/auth/change-password", json={"currentPassword": "nope", "newPassword": "NewPass123"})
    assert r.status_code == 422
    r = company_client.post("/api/auth/change-password", json={"currentPassword": COMPANY_PASSWORD, "newPassword": "NewPass123"})
    assert r.status_code == 200
    assert company_client.get("/api/auth/me").status_code == 200  # new cookies issued
    other = make_client()
    assert other.post("/api/auth/login", json={"email": "owner@example.com", "password": COMPANY_PASSWORD}).status_code == 401
    assert other.post("/api/auth/login", json={"email": "owner@example.com", "password": "NewPass123"}).status_code == 200


def test_admin_login_and_me(admin_client):
    me = admin_client.get("/api/auth/me").json()
    assert me["role"] == "admin" and me["companyId"] is None and me["email"] == ADMIN_EMAIL
    assert ADMIN_PASSWORD not in str(me)
