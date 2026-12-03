"""API tests that run against an in-memory fake Redis (no Docker needed)."""

import fakeredis
import pytest
import redis.asyncio as redis
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(redis, "from_url", lambda *a, **k: fakeredis.FakeAsyncRedis(decode_responses=True))
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_health(client):
    assert client.get("/health").json() == {"status": "ok", "redis": "connected"}


def test_shorten_and_redirect(client):
    target = "https://github.com/aminishereai/url_shortner"
    res = client.post("/urls/", params={"url": target})
    assert res.status_code == 200
    code = res.json()["hash"].rsplit("/", 1)[1]
    assert len(code) == 6

    redirect = client.get(f"/urls/{code}", follow_redirects=False)
    assert redirect.status_code == 308
    assert redirect.headers["location"] == target


def test_same_url_gives_same_code(client):
    first = client.post("/urls/", params={"url": "https://example.com/a"}).json()["hash"]
    second = client.post("/urls/", params={"url": "https://example.com/a"}).json()["hash"]
    assert first == second


def test_unknown_code_is_rfc7807(client):
    res = client.get("/urls/doesnotexist")
    assert res.status_code == 404
    assert res.json()["title"] == "Not Found"
    assert res.json()["instance"] == "/urls/doesnotexist"


def test_invalid_url_is_rfc7807(client):
    res = client.post("/urls/", params={"url": "not-a-url"})
    assert res.status_code == 422
    assert set(res.json()) == {"type", "title", "status", "detail", "instance"}
