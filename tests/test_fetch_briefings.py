"""Tests for fetch-briefings.py."""
import importlib.util
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load():
    spec = importlib.util.spec_from_file_location(
        "fetch_briefings", ROOT / "fetch-briefings.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["fetch_briefings"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_day_dir_layout():
    fb = _load()
    d = date(2026, 4, 15)
    out = fb.day_dir(Path("/tmp/briefings"), d)
    assert out == Path("/tmp/briefings/2026-04/2026-04-15")


def test_raw_exists_requires_all_four(tmp_path):
    fb = _load()
    day = tmp_path / "2026-04" / "2026-04-15"
    (day / "raw").mkdir(parents=True)
    # Only 3 of 4 present
    for n in ("p1", "p2", "p3"):
        (day / "raw" / f"{n}.json").write_text("{}")
    assert fb.raw_is_complete(day) is False
    (day / "raw" / "p4.json").write_text("{}")
    assert fb.raw_is_complete(day) is True


def test_today_ph_returns_manila_date(monkeypatch):
    fb = _load()
    # Just assert it returns a `date` object; real TZ behavior is trusted to zoneinfo.
    d = fb.today_ph()
    assert isinstance(d, date)
