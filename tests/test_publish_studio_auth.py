"""Publish Studio 真发路径鉴权 (2026-12-03 决定 ②)。

- POST /api/studio/publish + /publish/batch: auto_publish=False (预发布)
  无 token 可达; auto_publish=True 无 token / 坏 token → 401, 合法 JWT 可达。
- POST /api/studio/publish/confirm: 恒须登录。无 token → 401 (仓内主鉴权
  HTTPBearer 缺头实测行为); 持合法 JWT 可达, 未知 task → 404。confirm 测试
  只覆盖 get_user_repository (伪造用户仓), 让真实的 get_current_user
  走完 Bearer + JWT 校验, 而不绕开它; 否则测试环境无库时 pg 连接会先 500。
- clone 恒 403 不变 (见 tests/test_p0_frontend_routes.py)。

注意: publish 的 stub adapter 在 auto_publish=True 时会返回捏造的
published_url (既有 stub 行为, 本次只修鉴权, 未做诚实化); 本文件只断言
鉴权已越过 (200 + 任务体), 不把 published 当真发证据。

Run: .venv/bin/python -m pytest tests/test_publish_studio_auth.py -q
(走 tests/conftest.py, 其 JWT_SECRET=<redacted>
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from hevi.api.main import app
from hevi.auth.dependencies import get_user_repository

_client = TestClient(app, raise_server_exceptions=False)


@pytest.fixture()
def client():
    return _client


@pytest.fixture()
def token():
    from hevi.auth.jwt_handler import sign_access_token

    return sign_access_token("auth-test-user")


@pytest.fixture()
def fake_user_repo():
    """伪造用户仓, 让真实的 get_current_user 走完 Bearer + JWT 校验。

    只覆盖 get_user_repository (不覆盖 get_current_user 本身): 测试环境
    无库, 真仓会在 pg 连接处先 500, 盖住 Bearer 的 401。
    """

    class _FakeRepo:
        async def get(self, user_id: str):
            return {"id": user_id, "is_active": True}

    app.dependency_overrides[get_user_repository] = lambda: _FakeRepo()
    yield
    app.dependency_overrides.clear()


def _publish_body(auto_publish: bool) -> dict:
    return {
        "platform": "xiaohongshu",
        "video_path": "/tmp/test.mp4",
        "title": "t",
        "auto_publish": auto_publish,
    }


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


# --- /publish: 预发布不动, auto_publish 须鉴权 ---


def test_publish_preview_no_token_ok(client):
    res = client.post("/api/studio/publish", json=_publish_body(False))
    assert res.status_code == 200
    assert res.json()["status"] == "ready_to_publish"


def test_publish_auto_no_token_401(client):
    res = client.post("/api/studio/publish", json=_publish_body(True))
    assert res.status_code == 401


def test_publish_auto_bad_token_401(client):
    res = client.post(
        "/api/studio/publish",
        json=_publish_body(True),
        headers=_auth("not-a-jwt"),
    )
    assert res.status_code == 401


def test_publish_auto_valid_token_reaches_handler(client, token):
    res = client.post(
        "/api/studio/publish",
        json=_publish_body(True),
        headers=_auth(token),
    )
    assert res.status_code == 200
    assert res.json()["id"]


# --- /publish/batch: 同上, 批量级 auto_publish 开关 ---


def test_publish_batch_preview_no_token_ok(client):
    res = client.post(
        "/api/studio/publish/batch",
        json={"tasks": [_publish_body(False)], "auto_publish": False},
    )
    assert res.status_code == 200
    assert res.json()["task_results"][0]["status"] == "ready_to_publish"


def test_publish_batch_auto_no_token_401(client):
    res = client.post(
        "/api/studio/publish/batch",
        json={"tasks": [_publish_body(True)], "auto_publish": True},
    )
    assert res.status_code == 401


def test_publish_batch_auto_valid_token_reaches_handler(client, token):
    res = client.post(
        "/api/studio/publish/batch",
        json={"tasks": [_publish_body(True)], "auto_publish": True},
        headers=_auth(token),
    )
    assert res.status_code == 200
    assert res.json()["task_results"][0]["id"]


# --- /publish/confirm: 恒须登录 ---


def test_confirm_no_token_rejected(client, fake_user_repo):
    res = client.post("/api/studio/publish/confirm", json={"task_id": "no-such-task"})
    assert res.status_code == 401


def test_confirm_authed_unknown_task_404(client, fake_user_repo, token):
    res = client.post(
        "/api/studio/publish/confirm",
        json={"task_id": "no-such-task"},
        headers=_auth(token),
    )
    assert res.status_code == 404
