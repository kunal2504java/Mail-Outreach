"""API smoke tests in mock mode. Run: python tests/test_api.py  (or: pytest)"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["MOCK_MODE"] = "1"  # never spends API credits

import app as A  # noqa: E402


def _c():
    return A.app.test_client()


def test_status_is_mock():
    j = _c().get("/api/status").get_json()
    assert j["mock_mode"] is True


def test_meta_counts():
    j = _c().get("/api/meta").get_json()
    assert j["counts"]["funding"] > 0
    assert isinstance(j["stages"], list)


def test_funding_list_and_filter():
    c = _c()
    assert isinstance(c.get("/api/funding?limit=5").get_json(), list)
    seed = c.get("/api/funding?stage=Seed&limit=5").get_json()
    assert all(r["funding_stage"] == "Seed" for r in seed)


def test_generate_email_mock():
    j = _c().post("/api/generate", json={
        "channel": "email", "length": "short", "company": "Acme", "person_name": "Sam Patel",
    }).get_json()
    assert j["_mock"] is True
    assert len(j["subjects"]) >= 3
    assert "Acme" in j["body"]
    assert j["follow_up"]


def test_generate_dm_note_mock():
    j = _c().post("/api/generate", json={"channel": "dm_note", "company": "Acme", "person_name": "Sam"}).get_json()
    assert j["subjects"] == []
    assert len(j["body"]) <= 300


def test_linkedin_fetch_mock():
    j = _c().post("/api/linkedin/fetch", json={"url": "https://linkedin.com/in/x"}).get_json()
    assert j["mock"] is True
    assert j["profile"]["name"]


def test_outreach_crud():
    c = _c()
    rid = c.post("/api/outreach", json={
        "company_name": "Acme", "person_name": "Sam", "channel": "email", "body": "hi", "status": "draft",
    }).get_json()["id"]
    assert c.patch(f"/api/outreach/{rid}", json={"status": "sent"}).get_json()["updated"] == 1
    got = [r for r in c.get("/api/outreach").get_json() if r["id"] == rid][0]
    assert got["status"] == "sent" and got["sent_at"]
    assert c.delete(f"/api/outreach/{rid}").get_json()["deleted"] is True


def test_company_add_and_patch():
    c = _c()
    rid = c.post("/api/companies", json={"name": "ZZ Test Co", "source": "manual"}).get_json()["id"]
    assert c.patch(f"/api/companies/{rid}", json={"status": "Applied", "notes": "x"}).get_json()["updated"] == 1
    # cleanup
    conn = A.db.get_conn()
    conn.execute("DELETE FROM companies WHERE id = ?", (rid,))
    conn.commit()
    conn.close()


if __name__ == "__main__":
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"  ok  {fn.__name__}")
    print(f"\n{len(fns)} API checks passed.")
