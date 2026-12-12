import pytest

ADMIN_GETS = ["/api/admin/dashboard", "/api/admin/statistics", "/api/admin/activities", "/api/admin/users", "/api/admin/requirement-reviews", "/api/admin/jobs", "/api/ml/status"]
COMPANY_GETS = ["/api/company/profile", "/api/company/files", "/api/dashboard/company", "/api/tracked-tenders", "/api/match-results"]


@pytest.mark.parametrize("url", ADMIN_GETS + COMPANY_GETS + ["/api/tenders", "/api/auth/me"])
def test_unauthenticated_requests_get_401(client, url):
    assert client.get(url).status_code == 401


@pytest.mark.parametrize("url", ADMIN_GETS)
def test_company_user_cannot_use_admin_endpoints(company_client, url):
    r = company_client.get(url)
    assert r.status_code == 403 and r.json()["code"] == "forbidden"


@pytest.mark.parametrize("url", COMPANY_GETS)
def test_admin_cannot_use_company_endpoints(admin_client, url):
    assert admin_client.get(url).status_code == 403


def test_deactivated_user_loses_access(admin_client, company_client):
    users = admin_client.get("/api/admin/users").json()
    assert len(users) == 1 and users[0]["isActive"] is True
    r = admin_client.patch(f"/api/admin/users/{users[0]['userId']}", json={"isActive": False})
    assert r.status_code == 200 and r.json()["isActive"] is False
    assert company_client.get("/api/company/profile").status_code == 401
    assert company_client.post("/api/auth/refresh").status_code == 401
    admin_client.patch(f"/api/admin/users/{users[0]['userId']}", json={"isActive": True})


def test_no_public_admin_creation_route(app):
    paths = {r.path for r in app.routes}
    assert not any("admin" in p and ("register" in p or "create" in p) for p in paths)
