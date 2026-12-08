"""Designer accounts, project isolation, paid AI Guide add-on and usage counting (FR-23, FR-24, T2)."""
from datetime import datetime, timedelta, timezone

from .conftest import AUTH as ADMIN

PASSPORT = {"fields": [{"key": "living.area_m2", "room": "LIVING", "value": "18.4", "unit": "m2",
                        "required": True, "status": "ok"}]}


def make_designer(client, did, addon=False, until=None):
    body = {"id": did, "name": did, "guide_addon": addon}
    if until:
        body["addon_until"] = until.isoformat()
    r = client.post("/v1/admin/designers", headers=ADMIN, json=body)
    assert r.status_code == 201, r.text
    return {"X-API-Key": r.json()["api_key"]}


def approved(client, key, pid):
    assert client.post("/v1/projects", headers=key, json={"id": pid, "name": pid}).status_code == 201
    client.put(f"/v1/projects/{pid}/passport", headers=key, json=PASSPORT)
    assert client.post(f"/v1/projects/{pid}/approve", headers=key).status_code == 200


def test_only_admin_manages_designers(client):
    key = make_designer(client, "studio-a")
    assert client.post("/v1/admin/designers", headers=key, json={"id": "x", "name": "x"}).status_code == 403
    assert client.post("/v1/admin/designers", json={"id": "x", "name": "x"}).status_code == 401


def test_designer_key_is_not_stored_in_plain_text(client):
    from app.db import SessionLocal
    from app import models
    key = make_designer(client, "studio-a")["X-API-Key"]
    with SessionLocal() as db:
        d = db.get(models.Designer, "studio-a")
        assert d.key_hash != key and len(d.key_hash) == 64


def test_designers_see_only_own_projects(client):
    a = make_designer(client, "studio-a")
    b = make_designer(client, "studio-b")
    assert client.post("/v1/projects", headers=a, json={"id": "pa", "name": "A"}).status_code == 201
    assert client.get("/v1/projects/pa", headers=a).status_code == 200
    assert client.get("/v1/projects/pa", headers=b).status_code == 404
    assert client.put("/v1/projects/pa/passport", headers=b, json=PASSPORT).status_code == 404
    assert client.get("/v1/projects/pa", headers=ADMIN).status_code == 200


def test_guide_needs_paid_addon(client):
    base = make_designer(client, "base-only")
    approved(client, base, "p-base")
    assert client.post("/v1/speech", headers=base, json={"project_id": "p-base"}).status_code == 402
    # Base functions still work without the add-on (FR-22 on the server side).
    assert client.get("/v1/projects/p-base/export", headers=base).status_code == 200

    client.patch("/v1/admin/designers/base-only", headers=ADMIN, json={"guide_addon": True})
    assert client.post("/v1/speech", headers=base, json={"project_id": "p-base"}).status_code == 201


def test_expired_addon_is_refused(client):
    past = datetime.now(timezone.utc) - timedelta(days=1)
    key = make_designer(client, "expired", addon=True, until=past)
    approved(client, key, "p-exp")
    assert client.post("/v1/speech", headers=key, json={"project_id": "p-exp"}).status_code == 402


def test_disabled_designer_is_locked_out(client):
    key = make_designer(client, "gone")
    client.patch("/v1/admin/designers/gone", headers=ADMIN, json={"active": False})
    assert client.get("/v1/projects/x", headers=key).status_code == 401


def test_rotated_key_replaces_old_one(client):
    old = make_designer(client, "rot")
    new = {"X-API-Key": client.post("/v1/admin/designers/rot/rotate-key", headers=ADMIN).json()["api_key"]}
    assert client.get("/v1/projects/none", headers=old).status_code == 401
    assert client.get("/v1/projects/none", headers=new).status_code == 404


def test_usage_is_counted_per_designer(client):
    key = make_designer(client, "paid", addon=True)
    approved(client, key, "p-paid")
    speech = client.post("/v1/speech", headers=key, json={"project_id": "p-paid", "languages": ["ru"]}).json()
    client.post(f"/v1/speech/{speech[0]['id']}/approve", headers=key)
    assert client.post("/v1/tts", headers=key, json={"speech_id": speech[0]["id"]}).status_code == 201

    month = datetime.now(timezone.utc).strftime("%Y-%m")
    u = client.get(f"/v1/admin/designers/paid/usage?month={month}", headers=ADMIN).json()
    assert u["by_kind"]["speech"]["requests"] == 1
    assert u["by_kind"]["tts"]["requests"] == 1
    assert u["total_chars"] == 2 * len(speech[0]["text"])
    assert client.get("/v1/admin/designers/paid/usage?month=2026-13", headers=ADMIN).status_code == 422
