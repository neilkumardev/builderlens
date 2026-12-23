import uuid

import pytest
from fastapi.testclient import TestClient

from builderlens.analysis import heuristic
from builderlens.discovery import load_sessions
from builderlens.profile.report import build_report
from builderlens.redaction import redact_session
from server import models  # noqa: F401
from server.app import app
from server.db import Base, engine


@pytest.fixture(scope="module")
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    return TestClient(app)


@pytest.fixture(scope="module")
def report(demo_home):
    sessions = [redact_session(s)[0] for s in load_sessions(demo_home)[0]]
    obs = [o for s in sessions for o in heuristic.analyze_session(s)]
    return build_report(sessions, obs, {"analyzer": "rules"}, include_excerpts=True, demo=True)


def account(client, email):
    res = client.post("/auth/register", json={"email": email, "password": "correct horse battery"})
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


def test_upload_aggregate_and_access_control(client, report):
    alice, bob = account(client, "alice@example.com"), account(client, "bob@example.com")
    token = client.post("/me/api-token", headers=alice).json()["token"]
    cli = {"Authorization": f"Bearer {token}"}

    first = client.post("/reports", json=report, headers=cli).json()
    assert first["created"]
    assert client.post("/reports", json=report, headers=cli).json() == {"id": first["id"], "created": False}
    second = {**report, "report_id": str(uuid.uuid4())}
    client.post("/reports", json=second, headers=cli)

    profile = client.get("/profile", headers=alice).json()["profile"]
    assert profile["snapshot_count"] == 2 and profile["metrics"]["sessions"] == 36  # sessions not double counted
    assert len(client.get("/reports", headers=alice).json()["reports"]) == 2

    rid = first["id"]
    assert client.get("/profile", headers=cli).status_code == 401  # upload token cannot read
    assert client.get("/profile").status_code == 401
    assert client.get("/profile", headers=bob).json()["profile"] is None
    for method, path in (("get", ""), ("delete", ""), ("post", "/share"), ("delete", "/share")):
        assert getattr(client, method)(f"/reports/{rid}{path}", headers=bob).status_code == 404

    share = client.post(f"/reports/{rid}/share", headers=alice).json()["share_id"]
    public = client.get(f"/shared/{share}")
    assert public.status_code == 200
    for private in ("/demo/projects", "excerpt", '"observations"', "alice@", "demo-000"):
        assert private not in public.text
    client.delete(f"/reports/{rid}/share", headers=alice)
    assert client.get(f"/shared/{share}").status_code == 404

    bench = client.get("/benchmarks", headers=alice).json()
    assert bench["available"] is False and "medians" not in bench

    assert client.delete(f"/reports/{rid}", headers=alice).status_code == 204
    assert client.get("/profile", headers=alice).json()["profile"]["snapshot_count"] == 1
    assert client.post("/me/delete", json={"password": "wrong password"}, headers=alice).status_code == 403
    assert client.post("/me/delete", json={"password": "correct horse battery"}, headers=alice).status_code == 204
    assert client.get("/me", headers=cli).status_code == 401
    with engine.connect() as con:
        for table in ("report_snapshots", "sessions", "evidence_references", "normalized_events", "session_metrics", "repositories"):
            assert con.exec_driver_sql(f"SELECT count(*) FROM {table}").scalar() == 0, table


def test_server_recomputes_scores_and_encrypts(client, report):
    carol = account(client, "carol@example.com")
    forged = {**report, "report_id": str(uuid.uuid4()), "dimensions": {"planning": {"score": 100}}}
    forged["observations"] = [{**o, "excerpt": "leaked sk-ant-api03-abcdefghijklmnopqrstuv"} for o in report["observations"]]
    rid = client.post("/reports", json=forged, headers=carol).json()["id"]
    stored = client.get(f"/reports/{rid}", headers=carol).json()
    assert stored["dimensions"]["product"]["score"] is None and "sk-ant-api03" not in str(stored)
    with engine.connect() as con:
        raw = con.exec_driver_sql("SELECT payload_encrypted FROM report_snapshots").scalar()
        assert "demo/projects" not in raw
    bad = {**report, "report_id": str(uuid.uuid4()), "observations": [{**report["observations"][0], "signal": "made_up"}]}
    assert client.post("/reports", json=bad, headers=carol).status_code == 422
    twice = {**report, "report_id": str(uuid.uuid4()), "sessions": [report["sessions"][0]] * 2, "observations": []}
    assert client.post("/reports", json=twice, headers=carol).status_code == 422
