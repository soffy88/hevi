"""HyperFrames 浏览器寻址：/pwbrowsers 挂载点（2026-12-03 GSAP 路失败根因）。

部署事实：宿主 ~/.cache/ms-playwright 以只读方式挂载在容器 /pwbrowsers
（deploy/docker-compose-cftunnel.yml）；旧 resolver 三处候选在容器内全空，
Playwright 找不到浏览器，render_gsap_video 失败（frames=0）；legacy 驱动
_capture_frames 只认 PATH 上的 google-chrome-stable/chrome，同样找不到，
走静态 fallback（10 帧相同）。
"""
from __future__ import annotations

import asyncio
import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from hevi.video import hyperframes_capture as hfc
from hevi.video.hyperframes_capture import (
    PLAYWRIGHT_BROWSERS_CANDIDATES,
    find_chromium_executable,
    resolve_playwright_browsers,
    seek_capture_available,
)

REAL_BROWSERS = Path.home() / ".cache" / "ms-playwright"

needs_browser = pytest.mark.skipif(
    not seek_capture_available(), reason="playwright chromium unavailable"
)


def _fake_browsers_dir(tmp_path: Path) -> Path:
    """造一个 /pwbrowsers 形状的目录：含 chromium_headless_shell-1234 可执行文件。"""
    exe = (
        tmp_path
        / "chromium_headless_shell-1234"
        / "chrome-headless-shell-linux64"
        / "chrome-headless-shell"
    )
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"fake-chrome")
    exe.chmod(0o755)
    return tmp_path


def _link_real_browsers_dir(tmp_path: Path) -> Path:
    """tmp 目录内 symlink 真实浏览器构建，模拟挂载点内容（只读挂载的等价形状）。"""
    tmp_path.mkdir(parents=True, exist_ok=True)
    for name in ("chromium_headless_shell-1234", "chromium-1248"):
        src = REAL_BROWSERS / name
        assert src.is_dir(), f"missing real browser build {src}"
        os.symlink(src, tmp_path / name)
    return tmp_path


def _clear_browser_env(monkeypatch):
    monkeypatch.delenv("PLAYWRIGHT_BROWSERS_PATH", raising=False)
    monkeypatch.delenv("HYPERFRAMES_CHROMIUM", raising=False)


# ── resolver 单元测试（无需浏览器）─────────────────────────────────
def test_pwbrowsers_in_candidates():
    assert "/pwbrowsers" in PLAYWRIGHT_BROWSERS_CANDIDATES
    # 挂载点优先于家目录候选（容器内家目录候选不存在）
    assert PLAYWRIGHT_BROWSERS_CANDIDATES.index("/pwbrowsers") == 0


def test_resolve_finds_pwbrowsers_shaped_dir(tmp_path, monkeypatch):
    d = _fake_browsers_dir(tmp_path)
    _clear_browser_env(monkeypatch)
    monkeypatch.setattr(hfc, "PLAYWRIGHT_BROWSERS_CANDIDATES", (str(d),))
    assert resolve_playwright_browsers() == str(d)
    assert os.environ["PLAYWRIGHT_BROWSERS_PATH"] == str(d)


def test_resolve_env_var_still_wins(tmp_path, monkeypatch):
    d = _fake_browsers_dir(tmp_path)
    other = tmp_path / "other"
    _fake_browsers_dir(other)
    _clear_browser_env(monkeypatch)
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(other))
    monkeypatch.setattr(hfc, "PLAYWRIGHT_BROWSERS_CANDIDATES", (str(d),))
    assert resolve_playwright_browsers() == str(other)


def test_resolve_returns_none_when_no_candidate(tmp_path, monkeypatch):
    _clear_browser_env(monkeypatch)
    monkeypatch.setattr(hfc, "PLAYWRIGHT_BROWSERS_CANDIDATES", (str(tmp_path / "empty"),))
    assert resolve_playwright_browsers() is None


def test_find_chromium_executable_via_browsers_dir(tmp_path, monkeypatch):
    d = _fake_browsers_dir(tmp_path)
    _clear_browser_env(monkeypatch)
    monkeypatch.setenv("PLAYWRIGHT_BROWSERS_PATH", str(d))
    exe = find_chromium_executable()
    assert exe is not None and exe.endswith("chrome-headless-shell") and Path(exe).is_file()


# ── legacy _capture_frames 单元测试（mock 掉子进程）────────────────
class _FakeProc:
    async def wait(self):
        return 0


def test_legacy_capture_uses_resolver_binary(tmp_path, monkeypatch):
    from hevi.video import hyperframes_service as hfs

    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    html = tmp_path / "index.html"
    html.write_text("<html><body>x</body></html>")
    fake_bin = str(tmp_path / "chrome-headless-shell")
    monkeypatch.setattr(hfs, "find_chromium_executable", lambda: fake_bin)
    seen: list[list[str]] = []

    async def fake_create(*cmd, **kw):
        seen.append(list(cmd))
        shot = next(a for a in cmd if a.startswith("--screenshot="))
        out = Path(shot.split("=", 1)[1])
        out.write_bytes(b"fake-png-" + str(len(seen)).encode())
        return _FakeProc()

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create)
    asyncio.run(hfs._capture_frames(html, frames_dir, 160, 90, 4, 0.5))
    assert len(seen) == 2 and all(c[0] == fake_bin for c in seen)
    frames = sorted(frames_dir.glob("frame_*.png"))
    assert len(frames) == 2
    assert frames[0].read_bytes() != frames[1].read_bytes()


def test_legacy_capture_falls_back_when_no_browser(tmp_path, monkeypatch):
    from hevi.video import hyperframes_service as hfs

    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    html = tmp_path / "index.html"
    html.write_text("<html><body>x</body></html>")
    monkeypatch.setattr(hfs, "find_chromium_executable", lambda: None)
    monkeypatch.setattr(shutil, "which", lambda *a, **k: None)
    asyncio.run(hfs._capture_frames(html, frames_dir, 160, 90, 4, 0.5))
    frames = sorted(frames_dir.glob("frame_*.png"))
    assert len(frames) == 2
    # 无浏览器时走既有静态 fallback：单帧复制，各帧相同
    assert frames[0].read_bytes() == frames[1].read_bytes()


# ── 真实渲染：/pwbrowsers 形状目录端到端 ─────────────────────────
def _frame_digests(mp4: Path, tmp_path: Path) -> list[str]:
    ff = shutil.which("ffmpeg")
    assert ff, "ffmpeg not found"
    outdir = tmp_path / "decoded"
    outdir.mkdir()
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(mp4),
                    str(outdir / "f_%04d.png")], check=True)
    return [hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(outdir.glob("*.png"))]


@needs_browser
def test_gsap_render_via_pwbrowsers_shaped_dir(tmp_path, monkeypatch):
    """resolver 候选被换成 /pwbrowsers 形状目录时，GSAP 路仍能真实渲染出帧。"""
    from hevi.video.hyperframes_service import render_gsap_video

    d = _link_real_browsers_dir(tmp_path / "pw")
    _clear_browser_env(monkeypatch)
    monkeypatch.setattr(hfc, "PLAYWRIGHT_BROWSERS_CANDIDATES", (str(d),))
    html = ('<div id="b" style="position:absolute;left:0;top:20px;width:20px;height:20px;'
            'background:#f00"></div>')
    out = tmp_path / "gsap.mp4"
    r = asyncio.run(render_gsap_video(html, out, width=160, height=90, fps=4, duration=1.0,
                                      gsap_script="tl.to('#b', {x: 100, duration: 1});", crf=30))
    assert r.success and r.frame_count == 4, r.error
    assert len(set(r.frame_hashes)) == 4  # 每帧都在动


@needs_browser
def test_legacy_render_frames_differ_via_pwbrowsers_shaped_dir(tmp_path, monkeypatch):
    """legacy 驱动经 resolver 找到 headless-shell 后，逐帧捕获须验真（不再 10 帧相同）。"""
    from hevi.video.hyperframes_service import render_html_video

    d = _link_real_browsers_dir(tmp_path / "pw")
    _clear_browser_env(monkeypatch)
    monkeypatch.setattr(hfc, "PLAYWRIGHT_BROWSERS_CANDIDATES", (str(d),))
    html = ('<div style="width:40px;height:40px;background:#f00;'
            'animation:mv 1s linear forwards"></div>'
            '<style>@keyframes mv{to{transform:translateX(100px)}}</style>')
    out = tmp_path / "legacy.mp4"
    r = asyncio.run(render_html_video(html, out, width=160, height=90, fps=4, duration=1.0,
                                      driver="legacy"))
    assert r.success, r.error
    digests = _frame_digests(out, tmp_path)
    assert len(digests) == 4
    assert len(set(digests)) > 1  # 逐帧捕获，非静态 fallback 复制
