"""Comprehensive automated test suite for Celestial Classifier Fullstack API (HW4)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.classifier import MockClassifier
from app.config import settings
from app.db import get_session, seed_database
import app.main as main_module
from app.models import (
    AstronomerProfile,
    Base,
    Category,
    Classification,
    ObservationNote,
    Observatory,
    Tag,
    User,
    classification_tags,
)

TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)


@event.listens_for(test_engine, "connect")
def _enable_sqlite_fks(dbapi_conn, _connection_record):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


TestingSessionLocal = sessionmaker(
    bind=test_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def override_get_session():
    with TestingSessionLocal() as session:
        yield session


main_module.app.dependency_overrides[get_session] = override_get_session


@pytest.fixture(autouse=True)
def setup_database(monkeypatch):
    """Recreate tables and run the full seed_database routine before each test."""
    Base.metadata.create_all(bind=test_engine)
    monkeypatch.setattr(main_module, "ping_db", lambda: True)
    main_module.app.state.classifier = MockClassifier()

    with TestingSessionLocal() as session:
        seed_database(session)

    yield

    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture
def client() -> TestClient:
    return TestClient(main_module.app)


@pytest.fixture
def auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post(
        "/api/auth/login",
        json={"username": "astronomer", "password": "StarGazer2026!"},
    )
    assert res.status_code == 200
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# =============================================================================
# 1. Seed Data & Relational Integrity (>= 10 records in EVERY table)
# =============================================================================
def test_every_table_prepopulated_with_at_least_10_records():
    with TestingSessionLocal() as session:
        counts = {
            "categories": session.scalar(select(func.count(Category.slug))),
            "observatories": session.scalar(select(func.count(Observatory.id))),
            "users": session.scalar(select(func.count(User.id))),
            "astronomer_profiles": session.scalar(select(func.count(AstronomerProfile.id))),
            "tags": session.scalar(select(func.count(Tag.id))),
            "classifications": session.scalar(select(func.count(Classification.id))),
            "classification_tags": session.scalar(select(func.count()).select_from(classification_tags)),
            "observation_notes": session.scalar(select(func.count(ObservationNote.id))),
        }
    for table_name, count in counts.items():
        assert count is not None and count >= 10, f"Table {table_name} has only {count} records (expected >= 10)"


# =============================================================================
# 2. Public GET Endpoints (No Auth Required)
# =============================================================================
def test_public_get_endpoints_work_without_auth(client: TestClient):
    assert client.get("/api/health").status_code == 200
    stats = client.get("/api/stats")
    assert stats.status_code == 200
    stats_body = stats.json()
    assert stats_body["total"] >= 10
    assert stats_body["total_observatories"] >= 10
    assert stats_body["total_notes"] >= 10
    assert stats_body["total_tags"] >= 10
    assert stats_body["total_users"] >= 10

    assert len(client.get("/api/categories").json()) == 14
    assert len(client.get("/api/observatories").json()) >= 10
    assert len(client.get("/api/tags").json()) >= 10
    assert client.get("/api/classifications").json()["total"] >= 10
    assert len(client.get("/api/notes").json()) >= 10

    # Detail & related endpoints
    first_id = client.get("/api/classifications").json()["items"][0]["id"]
    detail = client.get(f"/api/classifications/{first_id}")
    assert detail.status_code == 200
    assert "tags" in detail.json()
    assert "notes" in detail.json()
    assert client.get(f"/api/classifications/{first_id}/image").status_code == 200
    assert client.get(f"/api/classifications/{first_id}/tags").status_code == 200
    assert client.get(f"/api/classifications/{first_id}/notes").status_code == 200


# =============================================================================
# 3. Authentication: Signup, Login, Refresh, Profile (1:1), Username & Password
# =============================================================================
def test_signup_login_me_and_1_to_1_profile(client: TestClient):
    signup_res = client.post(
        "/api/auth/signup",
        json={
            "username": "nova_tester",
            "email": "nova.tester@celestial.org",
            "password": "OrbitPassword99!",
            "full_name": "Nova Tester",
            "affiliation": "KBTU Space Lab",
            "specialization": "Exoplanet Atmospheres",
            "home_observatory_id": 1,
        },
    )
    assert signup_res.status_code == 201
    data = signup_res.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["user"]["username"] == "nova_tester"
    assert data["user"]["profile"]["full_name"] == "Nova Tester"
    assert data["user"]["profile"]["home_observatory"]["code"] == "JWST"

    # Duplicate username -> 409
    dup_user = client.post(
        "/api/auth/signup",
        json={"username": "nova_tester", "email": "other@celestial.org", "password": "OrbitPassword99!"},
    )
    assert dup_user.status_code == 409

    # Duplicate email -> 409
    dup_email = client.post(
        "/api/auth/signup",
        json={"username": "nova_other", "email": "nova.tester@celestial.org", "password": "OrbitPassword99!"},
    )
    assert dup_email.status_code == 409

    # GET /api/auth/me requires Bearer token
    assert client.get("/api/auth/me").status_code == 401
    me_res = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me_res.status_code == 200
    assert me_res.json()["username"] == "nova_tester"
    assert me_res.json()["profile"]["affiliation"] == "KBTU Space Lab"

    # Login by email works too
    login_res = client.post(
        "/api/auth/login",
        json={"username": "nova.tester@celestial.org", "password": "OrbitPassword99!"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["username"] == "nova_tester"

    # Wrong password -> 401
    bad_login = client.post(
        "/api/auth/login",
        json={"username": "nova_tester", "password": "WrongPassword123"},
    )
    assert bad_login.status_code == 401


def test_update_username_profile_and_change_password(client: TestClient, auth_headers: dict[str, str]):
    # Update username + 1:1 profile fields via PATCH /api/auth/me
    patch_res = client.patch(
        "/api/auth/me",
        headers=auth_headers,
        json={
            "username": "aria_deep_space",
            "full_name": "Dr. Aria Kovalenko-Updated",
            "bio": "Updated observatory bio.",
            "home_observatory_id": 2,
        },
    )
    assert patch_res.status_code == 200
    updated = patch_res.json()
    assert updated["user"]["username"] == "aria_deep_space"
    assert updated["user"]["profile"]["full_name"] == "Dr. Aria Kovalenko-Updated"
    assert updated["user"]["profile"]["home_observatory"]["code"] == "HST"

    # Fresh token works
    fresh_headers = {"Authorization": f"Bearer {updated['access_token']}"}
    assert client.get("/api/auth/me", headers=fresh_headers).json()["username"] == "aria_deep_space"

    # Dedicated username update endpoint
    uname_res = client.patch(
        "/api/auth/me/username",
        headers=fresh_headers,
        json={"username": "astronomer_prime"},
    )
    assert uname_res.status_code == 200
    assert uname_res.json()["user"]["username"] == "astronomer_prime"
    fresh_headers = {"Authorization": f"Bearer {uname_res.json()['access_token']}"}

    # Change password with wrong current password -> 400
    bad_pw = client.post(
        "/api/auth/change-password",
        headers=fresh_headers,
        json={"current_password": "NotMyPassword1", "new_password": "NewGalaxyPass2026!"},
    )
    assert bad_pw.status_code == 400

    # Change password succeeds
    ok_pw = client.post(
        "/api/auth/change-password",
        headers=fresh_headers,
        json={"current_password": "StarGazer2026!", "new_password": "NewGalaxyPass2026!"},
    )
    assert ok_pw.status_code == 200

    # Old password fails, new password works
    assert client.post("/api/auth/login", json={"username": "astronomer_prime", "password": "StarGazer2026!"}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "astronomer_prime", "password": "NewGalaxyPass2026!"}).status_code == 200


def test_jwt_refresh_and_expired_token_rejection(client: TestClient):
    login_res = client.post("/api/auth/login", json={"username": "astronomer", "password": "StarGazer2026!"})
    tokens = login_res.json()

    # Refresh token cannot be used as access token
    wrong_type = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert wrong_type.status_code == 401

    # Refresh endpoint issues valid new access token
    ref_res = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert ref_res.status_code == 200
    new_access = ref_res.json()["access_token"]
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_access}"}).status_code == 200

    # Expired JWT -> 401
    expired_payload = {
        "sub": "1",
        "username": "astronomer",
        "type": "access",
        "exp": int((datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp()),
    }
    expired_token = jwt.encode(expired_payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired_token}"}).status_code == 401


# =============================================================================
# 4. Write Endpoints Require Authentication (401 without JWT)
# =============================================================================
def test_all_write_endpoints_require_authentication(client: TestClient):
    first_clf = client.get("/api/classifications").json()["items"][0]["id"]
    first_obs = client.get("/api/observatories").json()[0]["id"]
    first_tag = client.get("/api/tags").json()[0]["id"]
    first_note = client.get("/api/notes").json()[0]["id"]

    # Observatories
    assert client.post("/api/observatories", json={"code": "TEST", "name": "Test", "location": "Earth", "observatory_type": "ground"}).status_code == 401
    assert client.put(f"/api/observatories/{first_obs}", json={"code": "TEST", "name": "Test", "location": "Earth", "observatory_type": "ground"}).status_code == 401
    assert client.patch(f"/api/observatories/{first_obs}", json={"name": "Nope"}).status_code == 401
    assert client.delete(f"/api/observatories/{first_obs}").status_code == 401
    assert client.post(f"/api/observatories/{first_obs}/classifications", json={"category": "galaxy"}).status_code == 401

    # Tags
    assert client.post("/api/tags", json={"slug": "test-tag", "name": "Test Tag"}).status_code == 401
    assert client.put(f"/api/tags/{first_tag}", json={"slug": "test-tag", "name": "Test Tag"}).status_code == 401
    assert client.patch(f"/api/tags/{first_tag}", json={"name": "Nope"}).status_code == 401
    assert client.delete(f"/api/tags/{first_tag}").status_code == 401

    # Classifications & M:N tags
    assert client.post("/api/classifications", json={"category": "nebula"}).status_code == 401
    assert client.post("/api/classify", files={"file": ("test.png", main_module.TINY_PNG, "image/png")}).status_code == 401
    assert client.put(f"/api/classifications/{first_clf}", json={"category": "nebula", "confidence": 0.9}).status_code == 401
    assert client.patch(f"/api/classifications/{first_clf}", json={"object_name": "Nope"}).status_code == 401
    assert client.delete(f"/api/classifications/{first_clf}").status_code == 401
    assert client.post(f"/api/classifications/{first_clf}/tags/{first_tag}").status_code == 401
    assert client.delete(f"/api/classifications/{first_clf}/tags/{first_tag}").status_code == 401

    # Observation Notes
    assert client.post(f"/api/classifications/{first_clf}/notes", json={"content": "Unauthorized note"}).status_code == 401
    assert client.put(f"/api/notes/{first_note}", json={"author_name": "No", "note_type": "comment", "content": "Unauthorized", "is_verified": False}).status_code == 401
    assert client.patch(f"/api/notes/{first_note}", json={"is_verified": True}).status_code == 401
    assert client.delete(f"/api/notes/{first_note}").status_code == 401


# =============================================================================
# 5. Full Authenticated CRUD: Observatories, Tags (M:N), Classifications, Notes
# =============================================================================
def test_observatories_full_crud(client: TestClient, auth_headers: dict[str, str]):
    create = client.post(
        "/api/observatories",
        headers=auth_headers,
        json={
            "code": "gemini_n",
            "name": "Gemini North Observatory",
            "location": "Mauna Kea, Hawaii",
            "observatory_type": "ground",
            "aperture_meters": 8.1,
        },
    )
    assert create.status_code == 201
    obs = create.json()
    assert obs["code"] == "GEMINI_N"

    # Duplicate -> 409
    assert client.post(
        "/api/observatories",
        headers=auth_headers,
        json={"code": "GEMINI_N", "name": "Dup", "location": "Nowhere", "observatory_type": "ground"},
    ).status_code == 409

    # PUT replace
    put_res = client.put(
        f"/api/observatories/{obs['id']}",
        headers=auth_headers,
        json={
            "code": "GEMINI_NORTH",
            "name": "Gemini North Telescope",
            "location": "Mauna Kea, Hawaii, USA",
            "observatory_type": "ground",
            "aperture_meters": 8.1,
            "description": "Northern hemisphere optical/IR observatory.",
        },
    )
    assert put_res.status_code == 200
    assert put_res.json()["code"] == "GEMINI_NORTH"

    # PATCH partial update
    patch_res = client.patch(
        f"/api/observatories/{obs['id']}",
        headers=auth_headers,
        json={"aperture_meters": 8.15},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["aperture_meters"] == pytest.approx(8.15)

    # DELETE
    assert client.delete(f"/api/observatories/{obs['id']}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/observatories/{obs['id']}").status_code == 404


def test_tags_full_crud_and_many_to_many_classifications(client: TestClient, auth_headers: dict[str, str]):
    # Create tag
    t_res = client.post(
        "/api/tags",
        headers=auth_headers,
        json={"slug": "protoplanetary", "name": "Protoplanetary Disk", "color": "#22d3ee", "description": "Young disk."},
    )
    assert t_res.status_code == 201
    tag = t_res.json()

    # PUT replace tag
    put_t = client.put(
        f"/api/tags/{tag['id']}",
        headers=auth_headers,
        json={"slug": "proto-disk", "name": "Proto Disk", "color": "#38bdf8", "description": "Updated."},
    )
    assert put_t.status_code == 200
    assert put_t.json()["slug"] == "proto-disk"

    # PATCH tag
    patch_t = client.patch(f"/api/tags/{tag['id']}", headers=auth_headers, json={"name": "Protoplanetary Ring"})
    assert patch_t.status_code == 200
    assert patch_t.json()["name"] == "Protoplanetary Ring"

    # Create classification with M:N tag_ids
    c_res = client.post(
        "/api/classifications",
        headers=auth_headers,
        json={
            "category": "star",
            "observatory_id": 8,
            "object_name": "HL Tauri",
            "confidence": 0.97,
            "visual_features": ["concentric dust gaps", "central protostar"],
            "tag_ids": [1, tag["id"]],
        },
    )
    assert c_res.status_code == 201
    clf = c_res.json()
    assert clf["created_by_username"] == "astronomer"
    assert len(clf["tags"]) == 2

    # Browse classifications via tag (M:N)
    tagged_list = client.get(f"/api/tags/{tag['id']}/classifications")
    assert tagged_list.status_code == 200
    assert tagged_list.json()["total"] == 1
    assert tagged_list.json()["items"][0]["object_name"] == "HL Tauri"

    # Detach and re-attach M:N tag
    assert client.delete(f"/api/classifications/{clf['id']}/tags/{tag['id']}", headers=auth_headers).status_code == 204
    assert len(client.get(f"/api/classifications/{clf['id']}/tags").json()) == 1
    assert client.post(f"/api/classifications/{clf['id']}/tags/{tag['id']}", headers=auth_headers).status_code == 201
    assert len(client.get(f"/api/classifications/{clf['id']}/tags").json()) == 2

    # Delete tag cascades join row without deleting classification
    assert client.delete(f"/api/tags/{tag['id']}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/classifications/{clf['id']}").status_code == 200


def test_classifications_upload_crud_and_notes_crud(client: TestClient, auth_headers: dict[str, str]):
    # Upload image via POST /api/classify
    up_res = client.post(
        "/api/classify",
        headers=auth_headers,
        files={"file": ("whirlpool.png", main_module.TINY_PNG, "image/png")},
        data={"observatory_id": "1", "tag_ids": "1,2"},
    )
    assert up_res.status_code == 201
    clf = up_res.json()
    assert clf["created_by_username"] == "astronomer"
    assert len(clf["tags"]) == 2

    # PUT replace classification
    put_c = client.put(
        f"/api/classifications/{clf['id']}",
        headers=auth_headers,
        json={
            "category": "galaxy",
            "observatory_id": 2,
            "object_name": "Whirlpool Galaxy (M51)",
            "description": "Grand-design spiral galaxy.",
            "confidence": 0.99,
            "visual_features": ["spiral arms"],
            "tag_ids": [8],
        },
    )
    assert put_c.status_code == 200
    assert put_c.json()["object_name"] == "Whirlpool Galaxy (M51)"
    assert len(put_c.json()["tags"]) == 1

    # PATCH classification
    patch_c = client.patch(
        f"/api/classifications/{clf['id']}",
        headers=auth_headers,
        json={"confidence": 0.995},
    )
    assert patch_c.status_code == 200
    assert patch_c.json()["confidence"] == pytest.approx(0.995)

    # Notes CRUD (POST, GET, PUT, PATCH, DELETE)
    n_res = client.post(
        f"/api/classifications/{clf['id']}/notes",
        headers=auth_headers,
        json={"note_type": "spectroscopy", "content": "Strong H-alpha along spiral arms.", "is_verified": False},
    )
    assert n_res.status_code == 201
    note = n_res.json()
    assert note["author_name"] == "Dr. Aria Kovalenko"

    put_n = client.put(
        f"/api/notes/{note['id']}",
        headers=auth_headers,
        json={"author_name": "Dr. Aria Kovalenko", "note_type": "verification", "content": "Peer verified M51.", "is_verified": True},
    )
    assert put_n.status_code == 200
    assert put_n.json()["is_verified"] is True

    patch_n = client.patch(
        f"/api/notes/{note['id']}",
        headers=auth_headers,
        json={"content": "Updated verification summary."},
    )
    assert patch_n.status_code == 200
    assert patch_n.json()["content"] == "Updated verification summary."

    assert client.delete(f"/api/notes/{note['id']}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/notes/{note['id']}").status_code == 404

    # Delete classification
    assert client.delete(f"/api/classifications/{clf['id']}", headers=auth_headers).status_code == 204
    assert client.get(f"/api/classifications/{clf['id']}").status_code == 404
