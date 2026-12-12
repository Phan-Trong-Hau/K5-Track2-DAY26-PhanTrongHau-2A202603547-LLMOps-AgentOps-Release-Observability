"""Test riêng cho B1 — canary sticky theo session."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from lab.canary import StickyRouter


def _sessions(n=500):
    return [f"TK-{i:04d}" for i in range(n)]


def test_ramp_up_does_not_change_open_sessions():
    r = StickyRouter()
    r.set_percent(5)
    first = {s: r.assign(s) for s in _sessions()}
    for p in (25, 50):
        r.set_percent(p)
        # Nếu assign bốc thăm lại theo tỉ lệ mới, nhiều session "stable" sẽ nhảy sang "canary" ở đây.
        assert {s: r.assign(s) for s in first} == first


def test_ramp_down_does_not_change_open_canary_sessions():
    r = StickyRouter()
    r.set_percent(50)
    canary = [s for s in _sessions() if r.assign(s) == "canary"]
    assert canary
    r.set_percent(0)
    assert all(r.assign(s) == "canary" for s in canary)


def test_new_sessions_follow_current_percent():
    r = StickyRouter()
    r.set_percent(25)
    got = [r.assign(s) for s in _sessions(2000)]
    share = got.count("canary") / len(got)
    assert 0.18 < share < 0.32


def test_abort_drains_canary_and_routes_new_sessions_to_stable():
    r = StickyRouter()
    r.set_percent(50)
    assigned = {s: r.assign(s) for s in _sessions(200)}
    drained = r.abort()
    assert drained == sorted(s for s, c in assigned.items() if c == "canary")
    assert r.canary_percent == 0
    assert all(r.assign(f"NEW-{i}") == "stable" for i in range(200))
    # session cũ vẫn giữ cohort cho tới khi drain/đóng
    assert all(r.assign(s) == c for s, c in assigned.items())


def test_end_session_releases_assignment():
    r = StickyRouter()
    r.set_percent(100)
    assert r.assign("A") == "canary"
    r.abort()
    r.end_session("A")
    assert r.assign("A") == "stable"
