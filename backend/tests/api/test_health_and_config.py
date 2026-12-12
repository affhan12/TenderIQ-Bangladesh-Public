from app.core.config import Settings


def test_health_does_not_need_database(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_ready_checks_database(client):
    r = client.get("/health/ready")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"
    assert r.json()["domainModel"] == "unavailable"  # no model configured in API tests


def test_mysql_url_built_from_environment_without_leaking_password(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    s = Settings(_env_file=None, mysql_user="tenderiq_user", mysql_password="s3cret!@#", mysql_host="localhost", mysql_port=3306, mysql_database="tenderiq_db")
    url = s.sqlalchemy_url
    assert url.drivername == "mysql+pymysql" and url.database == "tenderiq_db" and url.username == "tenderiq_user"
    assert url.query["charset"] == "utf8mb4"
    assert "s3cret" not in str(url) and "s3cret" not in repr(s)


def test_cors_allows_vite_origin_with_credentials(client):
    r = client.c.options("/api/auth/me", headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert r.headers.get("access-control-allow-credentials") == "true"
    r = client.c.options("/api/auth/me", headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "GET"})
    assert r.headers.get("access-control-allow-origin") is None
