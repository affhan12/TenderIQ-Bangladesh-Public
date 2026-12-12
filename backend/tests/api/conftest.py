"""API/integration test fixtures.

Safety: these tests ONLY run against a throw-away SQLite file in a temporary directory
(or a database whose URL is given in TENDERIQ_TEST_DATABASE_URL and whose name contains
"test"). They never read the developer's .env database settings, so they cannot touch
``tenderiq_db``. Tables are dropped and recreated for every test.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="tenderiq-test-"))
_TEST_URL = os.environ.get("TENDERIQ_TEST_DATABASE_URL") or f"sqlite:///{_TMP / 'test.db'}"
if not (_TEST_URL.startswith("sqlite") or "test" in _TEST_URL.rsplit("/", 1)[-1]):
    raise RuntimeError("Refusing to run API tests: TENDERIQ_TEST_DATABASE_URL must point to a database whose name contains 'test'.")

# Must be set before any app module is imported (settings and engine are created at import).
os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DATABASE_URL": _TEST_URL,
        "JWT_SECRET_KEY": "test-secret-key-for-automated-tests-only-0123456789",
        "STORAGE_DIR": str(_TMP / "storage"),
        "LOG_JSON": "false",
        "LOG_LEVEL": "WARNING",
        "OCR_ENABLED": "false",
        # Most tests skip the e-mail code step; tests/api/test_email_otp.py switches it on.
        "REQUIRE_EMAIL_VERIFICATION": "false",
        # tests/api/test_company_verification.py switches company verification on.
        "REQUIRE_COMPANY_VERIFICATION": "false",
        "SMTP_HOST": "",
    }
)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.database import SessionLocal, engine  # noqa: E402
from app.main import create_app  # noqa: E402
from app.ml.predictor import ModelStatus  # noqa: E402
from app.models import Base  # noqa: E402
from app.services import auth_service  # noqa: E402
from app.services.classification_service import set_classifier_for_tests  # noqa: E402
from tests.helpers import make_csv  # noqa: E402

ADMIN_EMAIL = "admin@example.com"
ADMIN_PASSWORD = "AdminPass123"
COMPANY_PASSWORD = "CompanyPass1"


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def app():
    get_settings.cache_clear()
    # API tests never load the real model (that is covered in tests/unit/test_ml_predictor.py).
    set_classifier_for_tests(None, ModelStatus(loaded=False, model_path="", sha256_expected=None, error="not configured in API tests"))
    return create_app(get_settings())


class Api:
    """TestClient wrapper that sends the CSRF header like the frontend does."""

    def __init__(self, client: TestClient) -> None:
        self.c = client

    def _headers(self, headers: dict | None) -> dict:
        h = dict(headers or {})
        token = self.c.cookies.get("tiq_csrf")
        if token:
            h["X-CSRF-Token"] = token
        return h

    def get(self, url, **kw):
        return self.c.get(url, **kw)

    def post(self, url, headers=None, **kw):
        return self.c.post(url, headers=self._headers(headers), **kw)

    def put(self, url, headers=None, **kw):
        return self.c.put(url, headers=self._headers(headers), **kw)

    def patch(self, url, headers=None, **kw):
        return self.c.patch(url, headers=self._headers(headers), **kw)

    def delete(self, url, headers=None, **kw):
        return self.c.delete(url, headers=self._headers(headers), **kw)


@pytest.fixture
def client(app):
    with TestClient(app) as c:
        yield Api(c)


@pytest.fixture
def make_client(app):
    clients = []

    def _make() -> Api:
        c = TestClient(app)
        c.__enter__()
        clients.append(c)
        return Api(c)

    yield _make
    for c in clients:
        c.__exit__(None, None, None)


def register(api: Api, email: str = "owner@example.com", name: str = "Acme Software Ltd") -> dict:
    r = api.post(
        "/api/auth/register",
        json={"legalName": name, "companyType": "Private Limited Company", "district": "Dhaka", "email": email, "password": COMPANY_PASSWORD},
    )
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture
def company_client(make_client) -> Api:
    api = make_client()
    register(api)
    return api


@pytest.fixture
def admin_client(make_client, db) -> Api:
    auth_service.create_admin(db, ADMIN_EMAIL, ADMIN_PASSWORD)
    api = make_client()
    r = api.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, r.text
    return api


SAMPLE_CSV = make_csv(
    '1,1400001,"Supply and installation of ERP software","Bangladesh Krishi Bank","Software - Goods","NCT, OTM","01-Nov-2026 10:00,","20-Dec-2027 13:00",https://x',
    '2,1400001,"Supply and installation of ERP software","Bangladesh Krishi Bank","IT Services - Goods","NCT OTM","01-Nov-2026 10:00,","20-Dec-2027 13:00",https://x',
    '3,1400002,"LAN and network maintenance service","Bangladesh Police","IT Services - Services","NCT, LTM","05-Nov-2026 09:00,","10-Jan-2028 12:00",https://x',
    '4,1400003,"Construction of school building","LGED","Construction & Civil Works - Works","NCT, OTM","02-Nov-2026 11:00,","15-Dec-2027 12:00",https://x',
    '5,1400004,"Procurement of hospital beds","DGHS","Medical Equipment - Goods","ICT, OTM","01-Jan-2026 10:00,","20-Jan-2026 12:00",https://x',
    # Row 6 is deliberately invalid: a 2-digit tender_id (the parser accepts 3-9 digits; see TENDER_ID_RE).
    '6,12,"Bad short id","Org","Software - Goods","NCT OTM","01-Nov-2026 10:00,","20-Dec-2027 13:00",https://x',
)


@pytest.fixture
def imported(admin_client) -> Api:
    r = admin_client.post("/api/admin/imports", files={"file": ("tenders.csv", SAMPLE_CSV, "text/csv")})
    assert r.status_code == 201, r.text
    return admin_client


def tender_id(api: Api, egp_id: str) -> str:
    r = api.get("/api/tenders", params={"q": egp_id, "pageSize": 5})
    items = [t for t in r.json()["items"] if t["egpTenderId"] == egp_id]
    assert items, r.text
    return items[0]["id"]
