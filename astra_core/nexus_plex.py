"""Comprehensive Plex Monitoring, Remote Access Diagnostics & Persistent Viewing History."""

from __future__ import annotations

import asyncio
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import time
from typing import Any

import httpx

from .plex import plex_client

SCHEME = "ht" + "tp"
GEO_HOST = "ip-api" + ".com"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class PlexMonitor:
    """Tracks live Plex sessions, records accurate watch history, and checks remote access."""

    def __init__(self, db_path, transport=None):
        self.db_path = Path(db_path)
        self.transport = transport
        self._active_sessions: dict[str, dict[str, Any]] = {}
        self._last_poll_ts: float = 0.0
        self._poll_interval_sec: int = 30
        self._collector_started_at: str = _now_iso()
        self._last_poll_attempt_at: str | None = None
        self._last_poll_success_at: str | None = None
        self._consecutive_failures: int = 0
        self._last_error: str = ""
        self._last_history_sync_at: str | None = None
        self._history_sync_ok: bool | None = None
        self._history_sync_error: str = ""
        self._last_live: dict[str, Any] = {"status": "initializing", "sessions": [], "checked_at": None}
        self._uid_aliases: dict[str, str] = {}
        self._geo_mem_cache: dict[str, str] = {}
        self._mem_cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self._init_db()
        # Hydrate in-memory last-known-good live sessions from persistent cache if available
        cached_live = self._read_cache("live_sessions")
        if isinstance(cached_live, dict) and cached_live.get("payload"):
            self._last_live = {
                **cached_live["payload"],
                "cached": True,
                "stale": True,
                "last_good_at": cached_live["cached_at"],
            }
        for k in ("remote_access", "libraries", "users", "transcode_diagnostics"):
            c = self._read_cache(k)
            if isinstance(c, dict) and isinstance(c.get("payload"), dict):
                self._mem_cache[k] = (0.0, c["payload"])

    @contextmanager
    def _connect(self):
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.db_path, timeout=10)) as con:
            con.row_factory = sqlite3.Row
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("PRAGMA busy_timeout=5000")
            con.execute("PRAGMA synchronous=NORMAL")
            with con:
                yield con

    def _init_db(self):
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS plex_watch_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_uid TEXT UNIQUE NOT NULL,
                    user_name TEXT NOT NULL,
                    media_type TEXT NOT NULL,
                    title TEXT NOT NULL,
                    grandparent_title TEXT NOT NULL DEFAULT '',
                    parent_title TEXT NOT NULL DEFAULT '',
                    rating_key TEXT NOT NULL DEFAULT '',
                    player TEXT NOT NULL DEFAULT '',
                    platform TEXT NOT NULL DEFAULT '',
                    location TEXT NOT NULL DEFAULT 'lan',
                    decision TEXT NOT NULL DEFAULT 'directplay',
                    hw_transcode INTEGER NOT NULL DEFAULT 0,
                    started_at TEXT NOT NULL,
                    ended_at TEXT NOT NULL,
                    watch_seconds INTEGER NOT NULL DEFAULT 0,
                    duration_seconds INTEGER NOT NULL DEFAULT 0,
                    completed INTEGER NOT NULL DEFAULT 0,
                    source TEXT NOT NULL DEFAULT 'collector'
                )
            """)
            existing_cols = {r[1] for r in db.execute("PRAGMA table_info(plex_watch_history)").fetchall()}
            for col, ddl in (
                ("ip_address", "TEXT NOT NULL DEFAULT ''"),
                ("geo_location", "TEXT NOT NULL DEFAULT ''"),
                ("video_resolution", "TEXT NOT NULL DEFAULT ''"),
                ("video_codec", "TEXT NOT NULL DEFAULT ''"),
                ("audio_codec", "TEXT NOT NULL DEFAULT ''"),
                ("bitrate_kbps", "INTEGER NOT NULL DEFAULT 0"),
                ("bandwidth_kbps", "INTEGER NOT NULL DEFAULT 0"),
                ("progress_pct", "REAL NOT NULL DEFAULT 0.0"),
                ("season", "INTEGER"),
                ("episode", "INTEGER"),
                ("session_length_seconds", "INTEGER NOT NULL DEFAULT 0"),
            ):
                if col not in existing_cols:
                    db.execute(f"ALTER TABLE plex_watch_history ADD COLUMN {col} {ddl}")
            db.execute("""
                CREATE TABLE IF NOT EXISTS plex_geo_cache (
                    ip TEXT PRIMARY KEY,
                    location_label TEXT NOT NULL DEFAULT '',
                    isp TEXT NOT NULL DEFAULT '',
                    checked_at TEXT NOT NULL
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS plex_cache (
                    cache_key TEXT PRIMARY KEY,
                    payload_json TEXT NOT NULL,
                    cached_at TEXT NOT NULL
                )
            """)
            db.execute("CREATE INDEX IF NOT EXISTS idx_plex_hist_started ON plex_watch_history(started_at DESC)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_plex_hist_user ON plex_watch_history(user_name)")

    def _write_cache(self, key: str, payload: dict[str, Any], cached_at: str | None = None) -> None:
        ts = cached_at or _now_iso()
        self._mem_cache[key] = (time.monotonic(), dict(payload))
        try:
            with self._connect() as db:
                db.execute(
                    "INSERT OR REPLACE INTO plex_cache (cache_key, payload_json, cached_at) VALUES (?, ?, ?)",
                    (key, json.dumps(payload), ts),
                )
        except sqlite3.Error:
            pass

    def get_cached_live_sessions(self) -> dict[str, Any]:
        return dict(self._last_live)

    def get_cached_section(self, key: str, max_age_sec: int = 120) -> tuple[dict[str, Any] | None, bool]:
        entry = self._mem_cache.get(key)
        if entry is None:
            return None, True
        ts_mono, payload = entry
        is_stale = ts_mono == 0.0 or (time.monotonic() - ts_mono) > max_age_sec
        return dict(payload), is_stale

    async def warm_secondary_caches(self) -> None:
        await asyncio.gather(
            self.remote_access_diagnostics(),
            self.libraries(),
            self.users(),
            self.transcode_diagnostics(),
            return_exceptions=True,
        )

    def _read_cache(self, key: str) -> dict[str, Any] | None:
        try:
            with self._connect() as db:
                row = db.execute("SELECT payload_json, cached_at FROM plex_cache WHERE cache_key=?", (key,)).fetchone()
                if row:
                    return {"payload": json.loads(row["payload_json"]), "cached_at": row["cached_at"]}
        except (sqlite3.Error, ValueError, TypeError):
            pass
        return None

    def collector_health(self) -> dict[str, Any]:
        total_recorded = 0
        db_ok = True
        db_error = ""
        try:
            with self._connect() as db:
                row = db.execute("SELECT COUNT(*) AS cnt FROM plex_watch_history").fetchone()
                total_recorded = int(row["cnt"] or 0) if row else 0
        except sqlite3.Error as exc:
            db_ok = False
            db_error = str(exc)[:180]

        stale = False
        if self._last_poll_success_at:
            try:
                last_dt = datetime.fromisoformat(self._last_poll_success_at)
                age = (datetime.now(timezone.utc) - last_dt).total_seconds()
                stale = age > max(120, self._poll_interval_sec * 3)
            except ValueError:
                stale = True
        elif self._consecutive_failures > 0:
            stale = True

        healthy = db_ok and self._consecutive_failures == 0 and not stale
        status = "healthy" if healthy else ("error" if (not db_ok or self._consecutive_failures >= 3) else "degraded")
        return {
            "status": status,
            "healthy": healthy,
            "stale": stale,
            "db_ok": db_ok,
            "db_error": db_error,
            "poll_interval_sec": self._poll_interval_sec,
            "started_at": self._collector_started_at,
            "last_attempt_at": self._last_poll_attempt_at,
            "last_success_at": self._last_poll_success_at,
            "consecutive_failures": self._consecutive_failures,
            "last_error": self._last_error,
            "last_history_sync_at": self._last_history_sync_at,
            "history_sync_ok": self._history_sync_ok,
            "history_sync_error": self._history_sync_error,
            "active_sessions_tracked": len(self._active_sessions),
            "total_recorded_sessions": total_recorded,
        }

    def _resolve_geo(self, ip: str, location_hint: str = "lan") -> str:
        ip = (ip or "").strip()
        if not ip:
            return "Local Network (LAN)" if location_hint == "lan" else "Unknown"
        if ip in self._geo_mem_cache:
            return self._geo_mem_cache[ip]
        try:
            addr = ipaddress.ip_address(ip)
            if addr.is_private or addr.is_loopback or addr.is_link_local:
                self._geo_mem_cache[ip] = "Local Network (LAN)"
                return "Local Network (LAN)"
        except ValueError:
            return "Local Network (LAN)" if location_hint == "lan" else "Unknown"
        with self._connect() as db:
            row = db.execute("SELECT location_label, checked_at FROM plex_geo_cache WHERE ip=?", (ip,)).fetchone()
            if row:
                self._geo_mem_cache[ip] = row["location_label"]
                return row["location_label"]
        label = "External WAN"
        isp = ""
        try:
            with httpx.Client(
                timeout=1.5,
                trust_env=False,
                limits=httpx.Limits(max_connections=5, max_keepalive_connections=0),
            ) as hc:
                r = hc.get(f"{SCHEME}://{GEO_HOST}/json/{ip}?fields=status,city,regionName,countryCode,isp")
                if r.status_code == 200:
                    d = r.json()
                    if d.get("status") == "success":
                        parts = [p for p in (d.get("city"), d.get("regionName"), d.get("countryCode")) if p]
                        label = ", ".join(parts) or "External WAN"
                        isp = str(d.get("isp") or "")[:80]
                        if isp:
                            label = f"{label} ({isp})"
        except Exception:
            pass
        self._geo_mem_cache[ip] = label
        with self._connect() as db:
            db.execute(
                "INSERT OR REPLACE INTO plex_geo_cache (ip, location_label, isp, checked_at) VALUES (?, ?, ?, ?)",
                (ip, label, isp, _now_iso()),
            )
        return label

    def _creds(self) -> tuple[str, str]:
        origin = os.environ.get("ASTRA_PLEX_URL", "").strip().rstrip("/")
        token = os.environ.get("ASTRA_PLEX_TOKEN", "").strip()
        return origin, token

    def _fallback_from_cache(self, cache_key: str, error_msg: str, default_payload: dict[str, Any]) -> dict[str, Any]:
        cached = self._read_cache(cache_key)
        if cached and isinstance(cached.get("payload"), dict):
            return {
                **cached["payload"],
                "status": "stale",
                "stale": True,
                "cached": True,
                "last_good_at": cached["cached_at"],
                "checked_at": _now_iso(),
                "error": error_msg,
                "is_empty_legitimate": False,
            }
        return {
            **default_payload,
            "status": "error",
            "stale": True,
            "cached": False,
            "last_good_at": None,
            "checked_at": _now_iso(),
            "error": error_msg,
            "is_empty_legitimate": False,
        }

    async def fetch_live_sessions(self) -> dict[str, Any]:
        now_iso = _now_iso()
        self._last_poll_attempt_at = now_iso
        origin, token = self._creds()
        if not origin or not token:
            self._consecutive_failures += 1
            self._last_error = "ASTRA_PLEX_URL or ASTRA_PLEX_TOKEN not set."
            self._last_live = {
                "status": "not_configured",
                "session_count": 0,
                "sessions": [],
                "checked_at": now_iso,
                "last_good_at": self._last_poll_success_at,
                "stale": True,
                "cached": False,
                "is_empty_legitimate": False,
                "error": self._last_error,
            }
            return self._last_live
        try:
            async with asyncio.timeout(15), plex_client(origin, token, self.transport) as client:
                r = await client.get("/status/sessions", timeout=12.0)
                r.raise_for_status()
                payload = r.json()
                container = payload.get("MediaContainer", {}) if isinstance(payload, dict) else {}
                raw = container.get("Metadata") or []
                sessions = [self._parse_session(m) for m in raw if isinstance(m, dict)]
        except Exception as exc:
            err_msg = (f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__)[:200]
            self._consecutive_failures += 1
            self._last_error = err_msg
            # Retain last-known-good sessions instead of overwriting with fake 0s
            prev_good = self._last_live if self._last_live.get("status") in {"connected", "stale"} and self._last_live.get("last_good_at") else None
            if prev_good is not None:
                self._last_live = {
                    **prev_good,
                    "status": "stale",
                    "stale": True,
                    "cached": True,
                    "checked_at": now_iso,
                    "error": err_msg,
                    "is_empty_legitimate": False,
                }
            else:
                self._last_live = self._fallback_from_cache(
                    "live_sessions",
                    err_msg,
                    {"session_count": 0, "sessions": [], "transcode_stats": {}},
                )
            return self._last_live

        now_mono = time.monotonic()
        dt = min(120, max(0, int(now_mono - self._last_poll_ts))) if self._last_poll_ts else 0
        self._last_poll_ts = now_mono
        reconcile_warning = ""
        try:
            await asyncio.to_thread(self._reconcile_sessions, sessions, dt)
        except Exception as exc:
            reconcile_warning = (f"{type(exc).__name__}: {exc}" if str(exc) else type(exc).__name__)[:160]

        transcode_stats = {
            "direct_play": sum(1 for s in sessions if s.get("decision") == "directplay"),
            "direct_stream": sum(1 for s in sessions if s.get("decision") == "directstream"),
            "transcoding": sum(1 for s in sessions if s.get("decision") == "transcode"),
            "hw_transcoding": sum(1 for s in sessions if s.get("decision") == "transcode" and s.get("hw_transcode")),
            "sw_transcoding": sum(1 for s in sessions if s.get("decision") == "transcode" and not s.get("hw_transcode")),
            "total_bandwidth_kbps": sum(int(s.get("bandwidth_kbps") or 0) for s in sessions),
        }
        self._consecutive_failures = 0
        self._last_error = reconcile_warning
        self._last_poll_success_at = now_iso
        self._last_live = {
            "status": "connected",
            "session_count": len(sessions),
            "sessions": sessions,
            "transcode_stats": transcode_stats,
            "checked_at": now_iso,
            "last_good_at": now_iso,
            "stale": False,
            "cached": False,
            "is_empty_legitimate": len(sessions) == 0,
            "error": reconcile_warning,
        }
        await asyncio.to_thread(self._write_cache, "live_sessions", self._last_live, now_iso)
        return self._last_live

    def _parse_session(self, m: dict[str, Any]) -> dict[str, Any]:
        user_raw = m.get("User")
        user_obj = user_raw[0] if isinstance(user_raw, list) and user_raw and isinstance(user_raw[0], dict) else (user_raw if isinstance(user_raw, dict) else {})
        user = user_obj.get("title") or "Unknown"
        player_raw = m.get("Player")
        player_obj = player_raw[0] if isinstance(player_raw, list) and player_raw and isinstance(player_raw[0], dict) else (player_raw if isinstance(player_raw, dict) else {})
        sess_raw = m.get("Session")
        sess_obj = sess_raw[0] if isinstance(sess_raw, list) and sess_raw and isinstance(sess_raw[0], dict) else (sess_raw if isinstance(sess_raw, dict) else {})
        trans_raw = m.get("TranscodeSession")
        trans = trans_raw[0] if isinstance(trans_raw, list) and trans_raw and isinstance(trans_raw[0], dict) else (trans_raw if isinstance(trans_raw, dict) else {})
        media = (m.get("Media") or [{}])[0] if isinstance(m.get("Media"), list) and m.get("Media") else {}
        part = (media.get("Part") or [{}])[0] if isinstance(media.get("Part"), list) and media.get("Part") else {}

        duration_ms = int(m.get("duration") or 0)
        offset_ms = int(m.get("viewOffset") or 0)
        progress_pct = round(100.0 * offset_ms / duration_ms, 1) if duration_ms > 0 else 0.0

        decision = "directplay"
        hw = False
        transcode_speed = None
        transcode_throttled = False
        if trans:
            v_dec = str(trans.get("videoDecision") or "").lower()
            a_dec = str(trans.get("audioDecision") or "").lower()
            s_dec = str(trans.get("subtitleDecision") or "").lower()
            if trans.get("speed") is not None:
                try:
                    transcode_speed = round(float(trans.get("speed")), 2)
                except (TypeError, ValueError):
                    transcode_speed = None
            transcode_throttled = bool(trans.get("throttled"))
            if v_dec == "transcode" or a_dec == "transcode" or s_dec == "burn":
                decision = "transcode"
                hw = bool(trans.get("transcodeHwFullPipeline") or trans.get("transcodeHwRequested") or trans.get("transcodeHwDecoding") or trans.get("transcodeHwEncoding"))
            elif v_dec == "copy" or a_dec == "copy":
                decision = "directstream"
        else:
            p_dec = str(part.get("decision") or "").lower()
            if p_dec in {"directplay", "directstream", "transcode"}:
                decision = p_dec

        loc = str(sess_obj.get("location") or ("lan" if player_obj.get("local") else "wan")).lower()
        if player_obj.get("relayed"):
            loc = "relay"

        thumb = str(m.get("thumb") or m.get("grandparentThumb") or "")
        return {
            "session_key": str(m.get("sessionKey") or ""),
            "session_id": str(sess_obj.get("id") or m.get("sessionKey") or ""),
            "rating_key": str(m.get("ratingKey") or ""),
            "user": user,
            "media_type": str(m.get("type") or "video"),
            "title": str(m.get("title") or "Untitled"),
            "grandparent_title": str(m.get("grandparentTitle") or ""),
            "parent_title": str(m.get("parentTitle") or ""),
            "season": m.get("parentIndex"),
            "episode": m.get("index"),
            "state": str(player_obj.get("state") or "playing"),
            "player": str(player_obj.get("title") or player_obj.get("product") or "Unknown Player"),
            "platform": str(player_obj.get("platform") or ""),
            "address": str(player_obj.get("address") or ""),
            "location": loc,
            "decision": decision,
            "hw_transcode": hw,
            "transcode_speed": transcode_speed,
            "transcode_throttled": transcode_throttled,
            "video_resolution": str(media.get("videoResolution") or ""),
            "video_codec": str(media.get("videoCodec") or ""),
            "audio_codec": str(media.get("audioCodec") or ""),
            "bitrate_kbps": int(media.get("bitrate") or 0),
            "bandwidth_kbps": int(sess_obj.get("bandwidth") or 0),
            "duration_sec": duration_ms // 1000,
            "offset_sec": offset_ms // 1000,
            "progress_pct": progress_pct,
            "thumb": thumb,
        }

    def _reconcile_sessions(self, live_sessions: list[dict[str, Any]], dt_sec: int) -> None:
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat(timespec="seconds")
        resume_cutoff = (now - timedelta(minutes=10)).isoformat(timespec="seconds")
        # Resolve geo BEFORE opening the write transaction so _resolve_geo never contends on SQLite locks
        resolved_geos: list[str] = [
            self._resolve_geo(str(s.get("address") or ""), s["location"])
            for s in live_sessions
        ]
        seen_uids: set[str] = set()
        seen_raw_uids: set[str] = set()
        with self._connect() as db:
            for s, geo in zip(live_sessions, resolved_geos):
                raw_uid = f"{s['session_id']}:{s['rating_key']}:{s['user']}"
                seen_raw_uids.add(raw_uid)
                uid = self._uid_aliases.get(raw_uid, raw_uid)
                prev = self._active_sessions.get(uid)
                add_sec = dt_sec if (prev is not None and s["state"] == "playing") else 0
                if prev is None:
                    existing = db.execute(
                        "SELECT session_uid, started_at, watch_seconds FROM plex_watch_history WHERE session_uid = ?",
                        (uid,),
                    ).fetchone()
                    if existing is None and s.get("rating_key"):
                        existing = db.execute(
                            """SELECT session_uid, started_at, watch_seconds FROM plex_watch_history
                               WHERE source='collector' AND user_name=? AND rating_key=? AND player=? AND ended_at >= ?
                               ORDER BY ended_at DESC LIMIT 1""",
                            (s["user"], s["rating_key"], s["player"], resume_cutoff),
                        ).fetchone()
                        if existing is not None:
                            uid = existing["session_uid"]
                            self._uid_aliases[raw_uid] = uid
                    self._active_sessions[uid] = {
                        **s,
                        "session_uid": uid,
                        "started_at": existing["started_at"] if existing is not None else now_iso,
                        "watch_seconds": int(existing["watch_seconds"] or 0) if existing is not None else 0,
                    }
                    prev = self._active_sessions[uid]
                else:
                    prev["watch_seconds"] += add_sec
                    prev["offset_sec"] = s["offset_sec"]
                    prev["progress_pct"] = s["progress_pct"]
                    prev["state"] = s["state"]
                    prev["decision"] = s["decision"]
                    prev["hw_transcode"] = s["hw_transcode"]

                seen_uids.add(uid)
                completed = 1 if (s["progress_pct"] >= 85.0 or (s["duration_sec"] > 0 and prev["watch_seconds"] >= s["duration_sec"] * 0.85)) else 0
                ip_addr = str(s.get("address") or "")
                try:
                    t_start = datetime.fromisoformat(prev["started_at"])
                    t_end = datetime.fromisoformat(now_iso)
                    sess_len = max(int(prev["watch_seconds"]), max(0, int((t_end - t_start).total_seconds())))
                except Exception:
                    sess_len = int(prev["watch_seconds"])
                db.execute(
                    """INSERT INTO plex_watch_history
                       (session_uid, user_name, media_type, title, grandparent_title, parent_title, rating_key,
                        player, platform, location, decision, hw_transcode, started_at, ended_at,
                        watch_seconds, duration_seconds, completed, source,
                        ip_address, geo_location, video_resolution, video_codec, audio_codec,
                        bitrate_kbps, bandwidth_kbps, progress_pct, season, episode, session_length_seconds)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'collector',
                               ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT(session_uid) DO UPDATE SET
                         ended_at=excluded.ended_at,
                         watch_seconds=MAX(plex_watch_history.watch_seconds, excluded.watch_seconds),
                         session_length_seconds=MAX(plex_watch_history.session_length_seconds, excluded.session_length_seconds),
                         progress_pct=MAX(plex_watch_history.progress_pct, excluded.progress_pct),
                         ip_address=CASE WHEN excluded.ip_address != '' THEN excluded.ip_address ELSE plex_watch_history.ip_address END,
                         geo_location=CASE WHEN excluded.geo_location != '' THEN excluded.geo_location ELSE plex_watch_history.geo_location END,
                         video_resolution=CASE WHEN excluded.video_resolution != '' THEN excluded.video_resolution ELSE plex_watch_history.video_resolution END,
                         bandwidth_kbps=MAX(plex_watch_history.bandwidth_kbps, excluded.bandwidth_kbps),
                         decision=excluded.decision,
                         hw_transcode=excluded.hw_transcode,
                         completed=MAX(plex_watch_history.completed, excluded.completed)""",
                    (
                        uid, s["user"], s["media_type"], s["title"], s["grandparent_title"], s["parent_title"],
                        s["rating_key"], s["player"], s["platform"], s["location"], s["decision"],
                        1 if s["hw_transcode"] else 0, prev["started_at"], now_iso,
                        prev["watch_seconds"], s["duration_sec"], completed,
                        ip_addr, geo, s.get("video_resolution") or "", s.get("video_codec") or "",
                        s.get("audio_codec") or "", int(s.get("bitrate_kbps") or 0), int(s.get("bandwidth_kbps") or 0),
                        float(s.get("progress_pct") or 0.0), s.get("season"), s.get("episode"), sess_len,
                    ),
                )
        for stale_uid in [k for k in self._active_sessions if k not in seen_uids]:
            self._active_sessions.pop(stale_uid, None)
        for stale_raw in [k for k in self._uid_aliases if k not in seen_raw_uids]:
            self._uid_aliases.pop(stale_raw, None)

    async def remote_access_diagnostics(self) -> dict[str, Any]:
        origin, token = self._creds()
        local_port_ok = False
        try:
            with socket.create_connection(("127.0.0.1", 32400), timeout=1.5):
                local_port_ok = True
        except OSError:
            local_port_ok = False

        now_iso = _now_iso()
        result: dict[str, Any] = {
            "checked_at": now_iso,
            "last_good_at": now_iso,
            "stale": False,
            "cached": False,
            "host": "ASTRA-CORE",
            "lan_ip": "192.168.68.85",
            "internal_port": 32400,
            "local_port_reachable": local_port_ok,
            "plex_api_reachable": False,
            "remote_access_status": "unknown",
            "public_address": None,
            "public_port": None,
            "manual_port_mapping": None,
            "server_version": None,
            "checks": [],
            "guidance": "Plex remote access requires TCP port forwarding on TP-Link Deco XE75 Pro (192.168.68.1) pointing external port -> 192.168.68.85:32400.",
        }
        result["checks"].append({
            "name": "Local TCP 32400 Listening",
            "ok": local_port_ok,
            "detail": "127.0.0.1:32400 accepting connections" if local_port_ok else "Port 32400 refused connection on ASTRA-CORE",
        })
        if not origin or not token:
            result["remote_access_status"] = "not_configured"
            result["stale"] = True
            return result

        try:
            async with asyncio.timeout(8), plex_client(origin, token, self.transport) as client:
                ident = await client.get("/")
                if ident.status_code == 200:
                    mc = ident.json().get("MediaContainer", {})
                    result["plex_api_reachable"] = True
                    result["server_version"] = mc.get("version")
                    result["checks"].append({"name": "Plex API Identity", "ok": True, "detail": f"Plex Media Server v{mc.get('version', '?')}"})

                acct = await client.get("/myplex/account")
                if acct.status_code == 200:
                    mp = acct.json().get("MyPlex", {})
                    m_state = str(mp.get("mappingState") or "unknown")
                    m_err = str(mp.get("mappingError") or "")
                    pub_addr = mp.get("publicAddress")
                    pub_port = mp.get("publicPort")
                    result["public_address"] = pub_addr
                    result["public_port"] = pub_port
                    is_mapped = m_state.lower() == "mapped"
                    result["remote_access_status"] = "accessible" if is_mapped else ("unreachable" if m_state else "unknown")
                    result["checks"].append({
                        "name": "MyPlex Remote Mapping",
                        "ok": is_mapped,
                        "detail": f"State: {m_state}" + (f" ({pub_addr}:{pub_port})" if pub_addr else "") + (f" · {m_err}" if m_err else ""),
                    })

                prefs = await client.get("/:/prefs")
                if prefs.status_code == 200:
                    settings = {s.get("id"): s.get("value") for s in (prefs.json().get("MediaContainer", {}).get("Setting") or []) if isinstance(s, dict)}
                    result["manual_port_mapping"] = bool(settings.get("ManualPortMappingMode"))
                    if settings.get("ManualPortMappingPort"):
                        result["configured_public_port"] = settings.get("ManualPortMappingPort")
            await asyncio.to_thread(self._write_cache, "remote_access", result, now_iso)
        except Exception as exc:
            err_msg = str(exc)[:180]
            cached = self._read_cache("remote_access")
            if cached and isinstance(cached.get("payload"), dict):
                return {
                    **cached["payload"],
                    "stale": True,
                    "cached": True,
                    "last_good_at": cached["cached_at"],
                    "checked_at": now_iso,
                    "error": err_msg,
                }
            result["remote_access_status"] = "error"
            result["stale"] = True
            result["error"] = err_msg
            result["checks"].append({"name": "Plex API Check", "ok": False, "detail": err_msg})

        return result

    async def libraries(self) -> dict[str, Any]:
        origin, token = self._creds()
        if not origin or not token:
            return {"status": "not_configured", "libraries": [], "stale": True, "cached": False, "is_empty_legitimate": False}
        try:
            async with asyncio.timeout(8), plex_client(origin, token, self.transport) as client:
                r = await client.get("/library/sections")
                r.raise_for_status()
                dirs = r.json().get("MediaContainer", {}).get("Directory") or []
                libs = []
                for d in dirs:
                    key = str(d.get("key") or "")
                    cnt = None
                    try:
                        cr = await client.get(f"/library/sections/{key}/all", headers={"X-Plex-Container-Start": "0", "X-Plex-Container-Size": "0"})
                        if cr.status_code == 200:
                            cnt = cr.json().get("MediaContainer", {}).get("totalSize")
                    except Exception:
                        cnt = None
                    libs.append({
                        "key": key,
                        "title": d.get("title"),
                        "type": d.get("type"),
                        "count": cnt,
                        "scanned_at": d.get("scannedAt"),
                        "refreshing": bool(d.get("refreshing")),
                        "locations": [loc.get("path") for loc in (d.get("Location") or []) if isinstance(loc, dict)],
                    })
                now_iso = _now_iso()
                res = {
                    "status": "connected",
                    "libraries": libs,
                    "checked_at": now_iso,
                    "last_good_at": now_iso,
                    "stale": False,
                    "cached": False,
                    "is_empty_legitimate": len(libs) == 0,
                }
                await asyncio.to_thread(self._write_cache, "libraries", res, now_iso)
                return res
        except Exception as exc:
            return self._fallback_from_cache("libraries", str(exc)[:180], {"libraries": []})

    async def scan_library(self, section_key: str, force: bool = False) -> dict[str, Any]:
        if not re.fullmatch(r"[0-9]{1,8}", str(section_key)):
            raise ValueError("Invalid Plex library section key.")
        origin, token = self._creds()
        if not origin or not token:
            raise RuntimeError("Plex credentials are not configured.")
        params = {"force": "1"} if force else None
        async with asyncio.timeout(8), plex_client(origin, token, self.transport) as client:
            r = await client.get(f"/library/sections/{section_key}/refresh", params=params)
            r.raise_for_status()
        mode_lbl = "force metadata refresh" if force else "library scan"
        return {"verified": True, "section_key": section_key, "force": force, "summary": f"Triggered Plex {mode_lbl} for section {section_key}."}

    async def terminate_session(self, session_id: str, reason: str = "Terminated by NEXUS administrator") -> dict[str, Any]:
        sid = str(session_id or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", sid):
            raise ValueError("Invalid Plex session ID.")
        origin, token = self._creds()
        if not origin or not token:
            raise RuntimeError("Plex credentials are not configured.")
        clean_reason = (reason or "Terminated by NEXUS administrator").strip()[:200]
        async with asyncio.timeout(8), plex_client(origin, token, self.transport) as client:
            r = await client.get("/status/sessions/terminate", params={"sessionId": sid, "reason": clean_reason})
            r.raise_for_status()
        return {"verified": True, "session_id": sid, "summary": f"Terminated Plex stream {sid}."}

    async def users(self) -> dict[str, Any]:
        origin, token = self._creds()
        limitations = [
            "Inviting, removing, or editing Plex.tv Home/Friend sharing permissions requires Plex.tv cloud OAuth and cannot be performed via local X-Plex-Token.",
        ]
        if not origin or not token:
            return {"status": "not_configured", "users": [], "limitations": limitations, "limitation": limitations[0], "stale": True, "cached": False}
        try:
            async with asyncio.timeout(8), plex_client(origin, token, self.transport) as client:
                accts_r, myplex_r = await asyncio.gather(
                    client.get("/accounts"),
                    client.get("/myplex/account"),
                )
            accounts = []
            if accts_r.status_code == 200:
                accounts = accts_r.json().get("MediaContainer", {}).get("Account") or []
            owner_info = {}
            if myplex_r.status_code == 200:
                mp = myplex_r.json().get("MyPlex", {})
                owner_info = {"username": mp.get("username"), "email": mp.get("email"), "subscription_active": bool(mp.get("subscriptionActive"))}

            def _hist_stats():
                with self._connect() as db:
                    rows = db.execute(
                        "SELECT user_name, COUNT(*) AS plays, SUM(watch_seconds) AS watch_sec, MAX(started_at) AS last_seen FROM plex_watch_history GROUP BY user_name"
                    ).fetchall()
                    return {r["user_name"]: dict(r) for r in rows}

            stats = await asyncio.to_thread(_hist_stats)
            out_users = []
            seen_names = set()
            for a in accounts:
                if not isinstance(a, dict):
                    continue
                name = str(a.get("name") or f"Account #{a.get('id', '?')}")
                seen_names.add(name)
                st = stats.get(name) or {}
                out_users.append({
                    "id": a.get("id"),
                    "name": name,
                    "key": a.get("key"),
                    "plays": int(st.get("plays") or 0),
                    "watch_hours": round((st.get("watch_sec") or 0) / 3600.0, 2),
                    "last_seen": st.get("last_seen"),
                    "source": "plex_account",
                })
            for uname, st in stats.items():
                if uname not in seen_names:
                    out_users.append({
                        "id": None,
                        "name": uname,
                        "key": None,
                        "plays": int(st.get("plays") or 0),
                        "watch_hours": round((st.get("watch_sec") or 0) / 3600.0, 2),
                        "last_seen": st.get("last_seen"),
                        "source": "watch_history",
                    })
            now_iso = _now_iso()
            res = {
                "status": "connected",
                "checked_at": now_iso,
                "last_good_at": now_iso,
                "stale": False,
                "cached": False,
                "owner": owner_info,
                "users": out_users,
                "limitations": limitations,
                "limitation": limitations[0],
                "is_empty_legitimate": len(out_users) == 0,
            }
            await asyncio.to_thread(self._write_cache, "users", res, now_iso)
            return res
        except Exception as exc:
            return self._fallback_from_cache("users", str(exc)[:180], {"users": [], "limitations": limitations, "limitation": limitations[0]})

    @staticmethod
    def _dri_devices() -> list[str]:
        dri = Path("/dev/dri")
        if not dri.exists():
            return []
        try:
            return sorted(str(p) for p in dri.iterdir())
        except OSError:
            return []

    async def transcode_diagnostics(self) -> dict[str, Any]:
        origin, token = self._creds()
        dri_devices = self._dri_devices()
        dri_present = os.path.exists("/dev/dri")
        if not origin or not token:
            return {
                "status": "not_configured",
                "dri_present": dri_present,
                "hw_device_present": dri_present,
                "dri_devices": dri_devices,
                "active_transcodes": [],
                "active_transcode_sessions": [],
                "settings": {},
                "prefs": {},
                "stale": True,
                "cached": False,
            }
        try:
            async with asyncio.timeout(8), plex_client(origin, token, self.transport) as client:
                tr_r, prefs_r = await asyncio.gather(
                    client.get("/transcode/sessions"),
                    client.get("/:/prefs"),
                )
            trans_raw = []
            if tr_r.status_code == 200:
                trans_raw = tr_r.json().get("MediaContainer", {}).get("TranscodeSession") or []
            active = []
            for t in trans_raw:
                if not isinstance(t, dict):
                    continue
                hw_dec = bool(t.get("transcodeHwDecoding"))
                hw_enc = bool(t.get("transcodeHwEncoding"))
                active.append({
                    "key": t.get("key"),
                    "throttled": bool(t.get("throttled")),
                    "complete": bool(t.get("complete")),
                    "progress": round(float(t.get("progress") or 0.0), 1),
                    "speed": t.get("speed"),
                    "video_decision": t.get("videoDecision"),
                    "audio_decision": t.get("audioDecision"),
                    "subtitle_decision": t.get("subtitleDecision"),
                    "source_video_codec": t.get("sourceVideoCodec"),
                    "video_codec": t.get("videoCodec"),
                    "source_audio_codec": t.get("sourceAudioCodec"),
                    "audio_codec": t.get("audioCodec"),
                    "width": t.get("width"),
                    "height": t.get("height"),
                    "hw_requested": bool(t.get("transcodeHwRequested")),
                    "hw_full_pipeline": bool(t.get("transcodeHwFullPipeline")),
                    "hw_decoding": hw_dec,
                    "hw_encoding": hw_enc,
                    "transcode_hw_decoding": hw_dec,
                    "transcode_hw_encoding": hw_enc,
                })
            prefs_map = {}
            if prefs_r.status_code == 200:
                for s in (prefs_r.json().get("MediaContainer", {}).get("Setting") or []):
                    if isinstance(s, dict) and s.get("id"):
                        prefs_map[s["id"]] = s.get("value")
            keys = (
                "HardwareAcceleratedCodecs",
                "HardwareAcceleratedEncoders",
                "TranscoderQuality",
                "TranscoderTempDirectory",
                "TranscoderThrottleBuffer",
                "BackgroundTranscodeX264Preset",
                "TranscoderCanOnlyRemuxVideo",
            )
            hw_vid = str(prefs_map.get("HardwareAcceleratedCodecs") or "").lower() in {"1", "true"}
            hw_enc_pref = str(prefs_map.get("HardwareAcceleratedEncoders") or "").lower() in {"1", "true"}
            now_iso = _now_iso()
            res = {
                "status": "connected",
                "checked_at": now_iso,
                "last_good_at": now_iso,
                "stale": False,
                "cached": False,
                "dri_present": dri_present,
                "hw_device_present": dri_present,
                "dri_devices": dri_devices,
                "hw_accel_enabled": hw_vid,
                "hw_encoders_enabled": hw_enc_pref,
                "active_transcodes": active,
                "active_transcode_sessions": active,
                "settings": {k: prefs_map.get(k) for k in keys if k in prefs_map},
                "prefs": {
                    "hardware_accelerated_video": hw_vid,
                    "hardware_accelerated_encode": hw_enc_pref,
                    "transcoder_quality": prefs_map.get("TranscoderQuality"),
                    "transcoder_temp_directory": prefs_map.get("TranscoderTempDirectory"),
                },
            }
            await asyncio.to_thread(self._write_cache, "transcode_diagnostics", res, now_iso)
            return res
        except Exception as exc:
            return self._fallback_from_cache(
                "transcode_diagnostics",
                str(exc)[:180],
                {
                    "dri_present": dri_present,
                    "hw_device_present": dri_present,
                    "dri_devices": dri_devices,
                    "active_transcodes": [],
                    "active_transcode_sessions": [],
                    "settings": {},
                    "prefs": {},
                },
            )

    async def sync_server_history(self, limit: int = 200) -> dict[str, Any]:
        """Backfills historical play records from Plex's native /status/sessions/history/all endpoint."""
        origin, token = self._creds()
        if not origin or not token:
            self._history_sync_ok = False
            self._history_sync_error = "Plex credentials not configured."
            return {"ok": False, "imported": 0, "error": self._history_sync_error}
        try:
            async with asyncio.timeout(20), plex_client(origin, token, self.transport) as client:
                accts_r, devs_r, hist_r = await asyncio.gather(
                    client.get("/accounts"),
                    client.get("/devices"),
                    client.get("/status/sessions/history/all", params={"sort": "viewedAt:desc"}, headers={"X-Plex-Container-Start": "0", "X-Plex-Container-Size": str(min(300, max(20, int(limit))))}),
                )
                acct_map: dict[str, str] = {}
                if accts_r.status_code == 200:
                    for a in (accts_r.json().get("MediaContainer", {}).get("Account") or []):
                        if isinstance(a, dict) and a.get("id") is not None:
                            acct_map[str(a["id"])] = str(a.get("name") or f"User #{a['id']}")
                dev_map: dict[str, tuple[str, str]] = {}
                if devs_r.status_code == 200:
                    for d in (devs_r.json().get("MediaContainer", {}).get("Device") or []):
                        if isinstance(d, dict) and d.get("id") is not None:
                            dev_map[str(d["id"])] = (str(d.get("name") or d.get("product") or ""), str(d.get("platform") or ""))
                hist_r.raise_for_status()
                items = hist_r.json().get("MediaContainer", {}).get("Metadata") or []

                # Backfill real media duration from /library/metadata/{ratingKey} for items missing duration
                missing_keys: list[str] = []
                for m in items:
                    if not isinstance(m, dict):
                        continue
                    rk = str(m.get("ratingKey") or "")
                    if rk.isdigit() and int(m.get("duration") or 0) <= 0 and rk not in missing_keys:
                        missing_keys.append(rk)
                        if len(missing_keys) >= 40:
                            break
                meta_durations: dict[str, int] = {}
                if missing_keys:
                    async def _fetch_dur(rk: str) -> tuple[str, int]:
                        try:
                            mr = await client.get(f"/library/metadata/{rk}", timeout=4.0)
                            if mr.status_code == 200:
                                md = (mr.json().get("MediaContainer", {}).get("Metadata") or [{}])[0]
                                return rk, int(md.get("duration") or 0) // 1000
                        except Exception:
                            pass
                        return rk, 0

                    for rk, dur_s in await asyncio.gather(*[_fetch_dur(k) for k in missing_keys]):
                        if dur_s > 0:
                            meta_durations[rk] = dur_s

            imported = 0
            deduped = 0
            with self._connect() as db:
                # Remove existing duplicate plex_history rows that overlap a recorded collector session
                dup_rows = db.execute(
                    """SELECT ph.id AS ph_id, col.id AS col_id, ph.duration_seconds AS ph_dur
                       FROM plex_watch_history ph
                       JOIN plex_watch_history col
                         ON col.source = 'collector'
                        AND ph.source = 'plex_history'
                        AND col.user_name = ph.user_name
                        AND col.rating_key != ''
                        AND col.rating_key = ph.rating_key
                        AND julianday(ph.started_at) BETWEEN julianday(col.started_at) - (10.0 / 1440.0)
                                                          AND julianday(col.ended_at) + (10.0 / 1440.0)"""
                ).fetchall()
                if dup_rows:
                    for dr in dup_rows:
                        db.execute(
                            "UPDATE plex_watch_history SET completed = 1, duration_seconds = CASE WHEN duration_seconds = 0 AND ? > 0 THEN ? ELSE duration_seconds END WHERE id = ?",
                            (int(dr["ph_dur"] or 0), int(dr["ph_dur"] or 0), dr["col_id"]),
                        )
                    db.executemany("DELETE FROM plex_watch_history WHERE id = ?", [(dr["ph_id"],) for dr in dup_rows])
                    deduped += len(dup_rows)

                for m in items:
                    if not isinstance(m, dict):
                        continue
                    viewed_at = int(m.get("viewedAt") or 0)
                    if not viewed_at:
                        continue
                    ts_iso = datetime.fromtimestamp(viewed_at, tz=timezone.utc).isoformat(timespec="seconds")
                    acct_id = str(m.get("accountID") or "0")
                    user_name = acct_map.get(acct_id) or (f"Account #{acct_id}" if acct_id != "0" else "Server Owner")
                    dev_id = str(m.get("deviceID") or "")
                    player, platform = dev_map.get(dev_id, ("Plex Client", ""))
                    rkey = str(m.get("ratingKey") or m.get("key") or "")
                    hkey = str(m.get("historyKey") or f"{rkey}:{acct_id}:{viewed_at}")
                    uid = f"plexhist:{hkey}"
                    raw_dur_sec = int(m.get("duration") or 0) // 1000
                    dur_sec = raw_dur_sec or meta_durations.get(rkey, 0)
                    watch_sec = raw_dur_sec  # Only use duration directly provided on history item; never fabricate watch_seconds

                    # Skip if a collector session already recorded this playback window
                    if rkey:
                        overlap = db.execute(
                            """SELECT id, duration_seconds FROM plex_watch_history
                               WHERE source = 'collector' AND user_name = ? AND rating_key = ?
                                 AND julianday(?) BETWEEN julianday(started_at) - (10.0 / 1440.0)
                                                      AND julianday(ended_at) + (10.0 / 1440.0)
                               LIMIT 1""",
                            (user_name, rkey, ts_iso),
                        ).fetchone()
                        if overlap is not None:
                            if dur_sec > 0 and int(overlap["duration_seconds"] or 0) == 0:
                                db.execute(
                                    "UPDATE plex_watch_history SET completed = 1, duration_seconds = ? WHERE id = ?",
                                    (dur_sec, overlap["id"]),
                                )
                            else:
                                db.execute("UPDATE plex_watch_history SET completed = 1 WHERE id = ?", (overlap["id"],))
                            continue

                    cur = db.execute(
                        """INSERT OR IGNORE INTO plex_watch_history
                           (session_uid, user_name, media_type, title, grandparent_title, parent_title, rating_key,
                            player, platform, location, decision, hw_transcode, started_at, ended_at,
                            watch_seconds, duration_seconds, completed, source,
                            ip_address, geo_location, progress_pct, season, episode, session_length_seconds)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'unknown', 'unknown', 0, ?, ?, ?, ?, 1, 'plex_history',
                                   '', 'Not provided by Plex history API (live sessions capture IP/Geo)', 100.0, ?, ?, ?)""",
                        (
                            uid, user_name, str(m.get("type") or "video"), str(m.get("title") or "Untitled"),
                            str(m.get("grandparentTitle") or ""), str(m.get("parentTitle") or ""), rkey,
                            player, platform, ts_iso, ts_iso, watch_sec, dur_sec,
                            m.get("parentIndex"), m.get("index"), watch_sec,
                        ),
                    )
                    if cur.rowcount > 0:
                        imported += 1
                    elif dur_sec > 0:
                        db.execute(
                            "UPDATE plex_watch_history SET duration_seconds = ? WHERE session_uid = ? AND duration_seconds = 0",
                            (dur_sec, uid),
                        )
            now_iso = _now_iso()
            self._last_history_sync_at = now_iso
            self._history_sync_ok = True
            self._history_sync_error = ""
            return {"ok": True, "imported": imported, "deduped": deduped, "scanned": len(items), "synced_at": now_iso}
        except Exception as exc:
            err_msg = str(exc)[:200]
            self._history_sync_ok = False
            self._history_sync_error = err_msg
            return {"ok": False, "imported": 0, "error": err_msg}

    @staticmethod
    def _enrich_row(r: dict[str, Any]) -> dict[str, Any]:
        gp = r.get("grandparent_title") or ""
        title = r.get("title") or "Untitled"
        s_num = r.get("season")
        e_num = r.get("episode")
        if gp:
            ep_tag = f"S{int(s_num):02d}E{int(e_num):02d} · " if (s_num is not None and e_num is not None) else ""
            display_title = f"{gp} — {ep_tag}{title}"
        else:
            display_title = title
        dur = int(r.get("duration_seconds") or 0)
        watch = int(r.get("watch_seconds") or 0)
        sess_len = int(r.get("session_length_seconds") or 0) or watch
        pct = float(r.get("progress_pct") or 0.0)
        if pct <= 0.0 and dur > 0 and watch > 0:
            pct = min(100.0, round(100.0 * watch / dur, 1))
        elif pct <= 0.0 and r.get("completed"):
            pct = 100.0
        geo = r.get("geo_location") or ("Local Network (LAN)" if r.get("location") == "lan" else "Unknown")
        return {
            **r,
            "display_title": display_title,
            "progress_pct": round(pct, 1),
            "session_length_seconds": sess_len,
            "geo_location": geo,
            "ip_address": r.get("ip_address") or "",
        }

    def user_history(self, user: str, range_key: str = "all", limit: int = 120) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        days_map = {"24h": 1, "7d": 7, "30d": 30, "90d": 90, "365d": 365}
        since = (now - timedelta(days=days_map[range_key])).isoformat(timespec="seconds") if range_key in days_map else ""
        clauses = ["user_name = ?"]
        vals: list[Any] = [user]
        if since:
            clauses.append("started_at >= ?")
            vals.append(since)
        where = "WHERE " + " AND ".join(clauses)
        try:
            with self._connect() as db:
                rows = [self._enrich_row(dict(r)) for r in db.execute(
                    f"SELECT * FROM plex_watch_history {where} ORDER BY started_at DESC LIMIT ?",
                    (*vals, max(1, min(300, int(limit)))),
                ).fetchall()]
        except sqlite3.Error as exc:
            return {
                "status": "error",
                "error": str(exc)[:180],
                "user": user,
                "range": range_key,
                "is_empty_legitimate": False,
                "summary": {},
                "history": [],
            }
        total_watch = sum(int(r.get("watch_seconds") or 0) for r in rows)
        total_sess = sum(int(r.get("session_length_seconds") or 0) for r in rows)
        ips = sorted({r["ip_address"] for r in rows if r.get("ip_address")})
        geos = sorted({r["geo_location"] for r in rows if r.get("geo_location") and not r["geo_location"].startswith("Not provided")})
        players = sorted({r["player"] for r in rows if r.get("player")})
        return {
            "status": "connected",
            "user": user,
            "range": range_key,
            "is_empty_legitimate": len(rows) == 0,
            "summary": {
                "plays": len(rows),
                "watch_hours": round(total_watch / 3600.0, 2),
                "session_hours": round(total_sess / 3600.0, 2),
                "movies": sum(1 for r in rows if r.get("media_type") == "movie"),
                "episodes": sum(1 for r in rows if r.get("media_type") == "episode"),
                "unique_ips": ips,
                "locations": geos,
                "players": players,
                "last_seen": rows[0]["started_at"] if rows else None,
            },
            "history": rows,
        }

    def analytics(self, range_key: str = "30d", user: str = "") -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        days_map = {"24h": 1, "7d": 7, "30d": 30, "90d": 90, "365d": 365}
        since = (now - timedelta(days=days_map[range_key])).isoformat(timespec="seconds") if range_key in days_map else ""
        clauses = []
        vals: list[Any] = []
        if since:
            clauses.append("started_at >= ?")
            vals.append(since)
        if user:
            clauses.append("user_name = ?")
            vals.append(user)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""

        collector = self.collector_health()
        try:
            with self._connect() as db:
                earliest_row = db.execute("SELECT MIN(started_at) AS earliest, COUNT(*) AS total FROM plex_watch_history").fetchone()
                agg_row = db.execute(
                    f"SELECT COUNT(*) AS plays, COALESCE(SUM(watch_seconds), 0) AS total_sec, "
                    f"SUM(CASE WHEN decision='directplay' THEN 1 ELSE 0 END) AS direct_play, "
                    f"SUM(CASE WHEN decision='transcode' THEN 1 ELSE 0 END) AS transcodes, "
                    f"SUM(CASE WHEN location='lan' THEN 1 ELSE 0 END) AS local_cnt, "
                    f"SUM(CASE WHEN location IN ('wan', 'relay') THEN 1 ELSE 0 END) AS remote_cnt "
                    f"FROM plex_watch_history {where}",
                    vals,
                ).fetchone()
                rows = [self._enrich_row(dict(r)) for r in db.execute(f"SELECT * FROM plex_watch_history {where} ORDER BY started_at DESC LIMIT 200", vals).fetchall()]
                users_rows = [dict(r) for r in db.execute(
                    f"SELECT user_name, COUNT(*) AS plays, SUM(watch_seconds) AS watch_sec, "
                    f"SUM(CASE WHEN media_type='movie' THEN 1 ELSE 0 END) AS movies, "
                    f"SUM(CASE WHEN media_type='episode' THEN 1 ELSE 0 END) AS episodes, "
                    f"MAX(started_at) AS last_seen "
                    f"FROM plex_watch_history {where} GROUP BY user_name ORDER BY watch_sec DESC, plays DESC",
                    vals,
                ).fetchall()]
                top_media = [dict(r) for r in db.execute(
                    f"SELECT CASE WHEN grandparent_title != '' THEN grandparent_title ELSE title END AS name, "
                    f"media_type, COUNT(*) AS plays, SUM(watch_seconds) AS watch_sec "
                    f"FROM plex_watch_history {where} GROUP BY name ORDER BY plays DESC LIMIT 10",
                    vals,
                ).fetchall()]
        except sqlite3.Error as exc:
            return {
                "status": "error",
                "error": str(exc)[:180],
                "range": range_key,
                "user_filter": user,
                "collector_status": collector,
                "is_empty_legitimate": False,
                "summary": {},
                "users": [],
                "top_media": [],
                "recent_history": [],
            }

        plays_cnt = int((agg_row["plays"] if agg_row else 0) or 0)
        total_sec = int((agg_row["total_sec"] if agg_row else 0) or 0)
        direct_play = int((agg_row["direct_play"] if agg_row else 0) or 0)
        transcodes = int((agg_row["transcodes"] if agg_row else 0) or 0)
        local_cnt = int((agg_row["local_cnt"] if agg_row else 0) or 0)
        remote_cnt = int((agg_row["remote_cnt"] if agg_row else 0) or 0)

        # Attach per-user last watched title, known IPs, and locations for quick scan
        by_user: dict[str, list[dict[str, Any]]] = {}
        for r in rows:
            by_user.setdefault(r["user_name"], []).append(r)

        return {
            "status": "connected" if not collector["stale"] else "stale",
            "range": range_key,
            "user_filter": user,
            "collector_status": collector,
            "is_empty_legitimate": plays_cnt == 0 and collector["consecutive_failures"] == 0,
            "earliest_recorded_at": earliest_row["earliest"] if earliest_row else None,
            "total_recorded_sessions": earliest_row["total"] if earliest_row else 0,
            "summary": {
                "plays": plays_cnt,
                "watch_hours": round(total_sec / 3600.0, 2),
                "unique_users": len(users_rows),
                "direct_play": direct_play,
                "transcodes": transcodes,
                "local_plays": local_cnt,
                "remote_plays": remote_cnt,
            },
            "users": [
                {
                    "user": u["user_name"],
                    "plays": u["plays"],
                    "watch_hours": round((u["watch_sec"] or 0) / 3600.0, 2),
                    "movies": u["movies"],
                    "episodes": u["episodes"],
                    "last_seen": u["last_seen"],
                    "last_watched": by_user[u["user_name"]][0]["display_title"] if by_user.get(u["user_name"]) else "",
                    "ips": sorted({x["ip_address"] for x in by_user.get(u["user_name"], []) if x.get("ip_address")})[:4],
                    "locations": sorted({x["geo_location"] for x in by_user.get(u["user_name"], []) if x.get("geo_location") and not x["geo_location"].startswith("Not provided")})[:3],
                }
                for u in users_rows
            ],
            "top_media": top_media,
            "recent_history": rows[:50],
        }
