"""Tests for NEXUS Reliability Guardian and Plex & Analytics permanent repairs."""
from __future__ import annotations

import asyncio
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _install_minimal_stubs_if_missing():
    """Allow running unit tests on hosts without fastapi/pydantic/httpx installed."""
    if "fastapi" not in sys.modules:
        fa = types.ModuleType("fastapi")
        fa.Request = type("Request", (), {})
        fa_resp = types.ModuleType("fastapi.responses")
        fa_resp.JSONResponse = lambda data, headers=None: {"data": data, "headers": headers}
        sys.modules["fastapi"] = fa
        sys.modules["fastapi.responses"] = fa_resp

    if "pydantic" not in sys.modules:
        pd = types.ModuleType("pydantic")

        class BaseModel:
            def __init__(self, **kwargs):
                for k, v in kwargs.items():
                    setattr(self, k, v)
                for name, val in self.__class__.__dict__.items():
                    if not name.startswith("_") and not hasattr(self, name) and not callable(val):
                        setattr(self, name, val)

            def model_dump(self):
                return dict(self.__dict__)

        pd.BaseModel = BaseModel
        pd.ConfigDict = lambda **kw: kw
        pd.Field = lambda default=None, **kw: kw.get("default_factory", lambda: default)() if "default_factory" in kw else default
        sys.modules["pydantic"] = pd

    if "httpx" not in sys.modules:
        hx = types.ModuleType("httpx")
        hx.Limits = lambda **kw: kw
        hx.AsyncClient = type("AsyncClient", (), {})
        hx.Client = type("Client", (), {})
        hx.MockTransport = type("MockTransport", (), {})
        hx.Response = type("Response", (), {})
        sys.modules["httpx"] = hx


_install_minimal_stubs_if_missing()

from astra_core import nexus_plex, nexus_reliability  # noqa: E402


class _FakeStore:
    def __init__(self, db_path: Path):
        self.path = db_path
        with self.connection() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS incidents(
                  incident_id TEXT PRIMARY KEY, dedup_key TEXT NOT NULL, component_id TEXT NOT NULL,
                  host TEXT NOT NULL, category TEXT NOT NULL, severity TEXT NOT NULL, state TEXT NOT NULL,
                  first_detected_at TEXT NOT NULL, last_observed_at TEXT NOT NULL, resolved_at TEXT,
                  occurrence_count INTEGER NOT NULL DEFAULT 1, event_seq INTEGER NOT NULL DEFAULT 1,
                  latest_event_id TEXT NOT NULL, payload TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS incident_events(
                  seq INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT UNIQUE NOT NULL,
                  incident_id TEXT NOT NULL, event_type TEXT NOT NULL, from_state TEXT,
                  to_state TEXT NOT NULL, severity TEXT NOT NULL, created_at TEXT NOT NULL, payload TEXT NOT NULL);
                """
            )

    @contextmanager
    def connection(self):
        with closing(sqlite3.connect(self.path, timeout=5)) as db:
            db.row_factory = sqlite3.Row
            with db:
                yield db

    def settings(self):
        return 1, {"profile": "family"}


class _FakeIncidentStore:
    def _append_event(self, db, event_id, incident_id, event_type, from_state, to_state, record, now_iso):
        db.execute(
            """INSERT INTO incident_events(event_id, incident_id, event_type, from_state, to_state, severity, created_at, payload)
               VALUES(?,?,?,?,?,?,?,?)""",
            (event_id, incident_id, event_type, from_state, to_state, record["severity"], now_iso, json.dumps(record)),
        )

    def list_incidents(self, limit=50):
        return {"summary": {"open": 0}, "incidents": []}


class _FakeInfra:
    def __init__(self, rows=None):
        self._rows = rows or []
        self.polled = 0

    def snapshot(self):
        return list(self._rows)

    async def poll(self):
        self.polled += 1


class _FakePlexMonitor:
    def __init__(self, healthy=True, stale=False, error=None):
        self.healthy = healthy
        self.stale = stale
        self.error = error
        self.history_synced = True

    def collector_health(self):
        return {
            "status": "healthy" if self.healthy else "stopped",
            "db_ok": True,
            "consecutive_failures": 0 if self.healthy else 3,
            "total_recorded_sessions": 12,
            "last_error": "" if self.healthy else "collector stopped",
            "history_synced": self.history_synced,
        }

    async def fetch_live_sessions(self):
        if self.error:
            return {"status": "error", "error": self.error, "sessions": [], "stale": True}
        if self.stale:
            return {
                "status": "stale",
                "stale": True,
                "cached": True,
                "last_good_at": "2026-12-09T12:00:00+00:00",
                "sessions": [{"title": "Cached Movie"}],
                "error": "Timeout",
            }
        return {"status": "connected", "stale": False, "cached": False, "sessions": [], "is_empty_legitimate": True}

    def analytics(self, range_key="30d"):
        return {"status": "connected", "summary": {"plays": 5}}

    async def sync_server_history(self, limit=200):
        self.history_synced = True
        return {"status": "ok", "inserted": 3}


class _FakeApp:
    def __init__(self, pm=None, incidents=None):
        self.state = types.SimpleNamespace(
            plex_monitor=pm,
            incidents=incidents,
            autonomy_ops=object(),
            ensure_plex_collector=None,
            run_contextual_resolve=None,
        )


class TestPlexMonitorReliability(unittest.TestCase):
    def test_persistent_cache_retains_last_known_good_and_distinguishes_empty(self):
        with tempfile.TemporaryDirectory() as td:
            db_path = Path(td) / "plex.db"
            pm = nexus_plex.PlexMonitor(db_path)

            # Empty DB with 0 failures -> legitimate empty
            ana = pm.analytics("30d")
            self.assertEqual(ana["status"], "connected")
            self.assertTrue(ana["is_empty_legitimate"])

            # Write cached live sessions and re-instantiate PlexMonitor (simulating restart)
            sample = {
                "status": "connected",
                "session_count": 1,
                "sessions": [{"title": "Dune", "user": "Shea"}],
                "checked_at": "2026-12-09T10:00:00+00:00",
                "last_good_at": "2026-12-09T10:00:00+00:00",
            }
            pm._write_cache("live_sessions", sample, "2026-12-09T10:00:00+00:00")

            pm2 = nexus_plex.PlexMonitor(db_path)
            self.assertTrue(pm2._last_live.get("cached"))
            self.assertTrue(pm2._last_live.get("stale"))
            self.assertEqual(pm2._last_live.get("last_good_at"), "2026-12-09T10:00:00+00:00")
            self.assertEqual(len(pm2._last_live.get("sessions", [])), 1)

            # Unconfigured creds should not masquerade as legitimate empty
            old_url = os.environ.pop("ASTRA_PLEX_URL", None)
            old_tok = os.environ.pop("ASTRA_PLEX_TOKEN", None)
            try:
                res = asyncio.run(pm2.fetch_live_sessions())
                self.assertEqual(res["status"], "not_configured")
                self.assertFalse(res["is_empty_legitimate"])
                self.assertTrue(res["stale"])
            finally:
                if old_url is not None:
                    os.environ["ASTRA_PLEX_URL"] = old_url
                if old_tok is not None:
                    os.environ["ASTRA_PLEX_TOKEN"] = old_tok


class TestReliabilityGuardian(unittest.TestCase):
    def test_registry_and_dynamic_registration(self):
        with tempfile.TemporaryDirectory() as td:
            store = _FakeStore(Path(td) / "admin.db")
            app = _FakeApp(pm=_FakePlexMonitor(), incidents=_FakeIncidentStore())
            g = nexus_reliability.ReliabilityGuardian(app, store, _FakeInfra())
            for required in ("plex-monitor", "command-center", "reliability", "incidents", "media-hub", "infrastructure"):
                self.assertIn(required, g.surfaces)

            entry = g.register_surface({"id": "custom-screen", "label": "Custom Screen", "endpoints": ["/nexus-api/custom"]})
            self.assertEqual(entry["id"], "custom-screen")
            self.assertIn("custom-screen", g.surfaces)

    def test_self_healing_restarts_stalled_plex_collector_and_respects_cooldown(self):
        with tempfile.TemporaryDirectory() as td:
            store = _FakeStore(Path(td) / "admin.db")
            pm = _FakePlexMonitor(healthy=False)
            inc = _FakeIncidentStore()
            now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
            infra = _FakeInfra([
                {"id": "home-assistant", "status": "operational", "freshness": "current", "checked": now_iso},
                {"id": "sonarr", "status": "operational", "freshness": "current", "checked": now_iso},
                {"id": "radarr", "status": "operational", "freshness": "current", "checked": now_iso},
                {"id": "prowlarr", "status": "operational", "freshness": "current", "checked": now_iso},
                {"id": "qbittorrent", "status": "operational", "freshness": "current", "checked": now_iso},
                {"id": "gluetun", "status": "operational", "freshness": "current", "checked": now_iso},
                {"id": "adguard-dns", "status": "operational", "freshness": "current", "checked": now_iso},
            ])
            app = _FakeApp(pm=pm, incidents=inc)
            restarts = []

            def ensure_plex():
                restarts.append(1)
                pm.healthy = True

            app.state.ensure_plex_collector = ensure_plex
            g = nexus_reliability.ReliabilityGuardian(app, store, infra)

            res = asyncio.run(g.run_check(surface_id="plex-monitor", auto_repair=True))
            self.assertEqual(len(restarts), 1)
            self.assertEqual(len(res["repairs"]), 1)
            self.assertTrue(res["repairs"][0]["verified"])
            self.assertEqual(res["results"][0]["status"], "healthy")

            # If it breaks again immediately, cooldown prevents thrashing
            pm.healthy = False
            res2 = asyncio.run(g.run_check(surface_id="plex-monitor", auto_repair=True))
            self.assertEqual(len(restarts), 1)
            self.assertEqual(len(res2["repairs"]), 0)
            self.assertEqual(res2["results"][0]["status"], "failed")

            # Incident Center should have 1 deduplicated open incident for plex-monitor
            with store.connection() as db:
                rows = db.execute("SELECT * FROM incidents WHERE dedup_key='NEXUS:plex-monitor:reliability'").fetchall()
                self.assertEqual(len(rows), 1)
                self.assertNotEqual(rows[0]["state"], "resolved")

            # Once healthy again, incident auto-resolves
            pm.healthy = True
            asyncio.run(g.run_check(surface_id="plex-monitor", auto_repair=False))
            with store.connection() as db:
                rows = db.execute("SELECT * FROM incidents WHERE dedup_key='NEXUS:plex-monitor:reliability'").fetchall()
                self.assertEqual(rows[0]["state"], "resolved")

    def test_auto_recovery_forbidden_never_restarts_protected_services(self):
        with tempfile.TemporaryDirectory() as td:
            store = _FakeStore(Path(td) / "admin.db")
            now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
            infra = _FakeInfra([
                {"id": "gluetun", "status": "offline", "freshness": "current", "checked": now_iso},
                {"id": "sonarr", "status": "operational", "freshness": "current", "checked": now_iso},
            ])
            app = _FakeApp(pm=_FakePlexMonitor(), incidents=_FakeIncidentStore())
            resolved_calls = []

            async def fake_resolve(dep):
                resolved_calls.append(dep)
                return {"verified": True}

            app.state.run_contextual_resolve = fake_resolve
            g = nexus_reliability.ReliabilityGuardian(app, store, infra)
            res = asyncio.run(g.run_check(surface_id="media-hub", auto_repair=True))
            self.assertEqual(resolved_calls, [])
            self.assertEqual(res["results"][0]["status"], "failed")

    def test_frontend_error_report_degrades_surface(self):
        with tempfile.TemporaryDirectory() as td:
            store = _FakeStore(Path(td) / "admin.db")
            app = _FakeApp(pm=_FakePlexMonitor(), incidents=_FakeIncidentStore())
            g = nexus_reliability.ReliabilityGuardian(app, store, _FakeInfra())
            form = nexus_reliability.FrontendReportForm(
                surface_id="plex-monitor",
                widget_id="live-sessions",
                kind="js_error",
                ok=False,
                status="error",
                message="TypeError: cannot read properties of undefined",
            )
            g.record_frontend_report(form)
            res = asyncio.run(g.run_check(surface_id="plex-monitor", auto_repair=False))
            self.assertEqual(res["results"][0]["status"], "failed")
            self.assertIn("Frontend live-sessions", res["results"][0]["failure_summary"])


if __name__ == "__main__":
    unittest.main()
