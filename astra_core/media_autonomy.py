"""Continuous media compliance and safe indexer reliability automation for PROJECT AUTONOMY."""
import asyncio
from datetime import datetime, timezone
import json
import re
import time
from uuid import uuid4

from fastapi import Request

from .downloads import _arr_client, _qbit_session
from .infrastructure import FILES_STATUS, files_status, timestamp

HEVC_NAME = "Prefer H.265 / HEVC"
HEVC_REGEX = r"\b(?:x265|h265|h\.265|hevc)\b"
HEVC_SCORE = 100

APPROVED_LIMITS = {
    "radarr": {
        "720p": (2, 15, 30),
        "1080p": (3, 30, 60),
        "2160p": (10, 90, 160),
    },
    "sonarr": {
        "720p": (1, 10, 20),
        "1080p": (2, 15, 30),
        "2160p": (8, 50, 100),
    },
}

APPROVED_QUALITIES = {
    "radarr": {
        "HD-1080p": {"WEB 720p", "Bluray-720p", "WEB 1080p", "Bluray-1080p"},
        "4K-2160p": {"WEB 2160p", "Bluray-2160p"},
    },
    "sonarr": {
        "HD-1080p": {"HDTV-720p", "WEB 720p", "Bluray-720p", "HDTV-1080p", "WEB 1080p", "Bluray-1080p"},
        "4K-2160p": {"WEB 2160p", "Bluray-2160p"},
    },
}

CF_INDEXER_MARKERS = ("extratorrent", "eztv", "uindex", "yts")
MAX_FLARESOLVERR_TIMEOUT = 60
SYNC_COOLDOWN_SECONDS = 1800
SYNC_MAX_ATTEMPTS = 2
MAX_SNAPSHOTS = 50
OVERSIZED_DEFAULT_BYTES = 25 * 1024**3
OVERSIZED_4K_BYTES = 60 * 1024**3


def _tier_for_definition(name):
    low = str(name or "").lower()
    if "2160p" in low or "4k" in low or "uhd" in low:
        return "2160p"
    if "1080p" in low:
        return "1080p"
    if "720p" in low:
        return "720p"
    return None


def _normalize_title(name):
    cleaned = re.sub(r"[^a-z0-9]+", " ", str(name or "").lower()).strip()
    return re.sub(r"\b(1080p|720p|2160p|x265|h265|hevc|x264|h264|web|bluray|hdtv)\b", "", cleaned).strip()


def _profile_allowed_names(profile):
    names = set()
    for item in profile.get("items") or []:
        if not item.get("allowed"):
            continue
        if item.get("name"):
            names.add(str(item["name"]))
        q = item.get("quality") or {}
        if q.get("name"):
            names.add(str(q["name"]))
    return names


def _set_profile_allowed_names(profile, target_names):
    changed = False
    for item in profile.get("items") or []:
        name = item.get("name") or (item.get("quality") or {}).get("name")
        want = str(name) in target_names
        if bool(item.get("allowed")) != want:
            item["allowed"] = want
            changed = True
    return changed


def analyze_arr_compliance(service, custom_formats, profiles, definitions, titles, exceptions=None):
    """Pure, deterministic compliance check returning planned safe corrections and unsupported drift."""
    exceptions = exceptions or set()
    corrections = []
    unsupported = []

    hevc_cf = next((cf for cf in custom_formats if cf.get("name") == HEVC_NAME), None)
    if hevc_cf is None:
        unsupported.append({"service": service, "kind": "missing_custom_format", "detail": f"{HEVC_NAME} custom format is missing."})
    else:
        specs = hevc_cf.get("specifications") or []
        needs_cf_fix = False
        updated_cf = json.loads(json.dumps(hevc_cf))
        for spec in updated_cf.get("specifications") or []:
            if spec.get("negate") is not False or spec.get("required") is not False:
                spec["negate"] = False
                spec["required"] = False
                needs_cf_fix = True
            fields = spec.get("fields")
            if isinstance(fields, dict) and "value" in fields:
                if fields["value"] != HEVC_REGEX:
                    fields["value"] = HEVC_REGEX
                    needs_cf_fix = True
            elif isinstance(fields, list):
                for f in fields:
                    if isinstance(f, dict) and f.get("name") == "value" and f.get("value") != HEVC_REGEX:
                        f["value"] = HEVC_REGEX
                        needs_cf_fix = True
        if not specs:
            unsupported.append({"service": service, "kind": "invalid_custom_format", "detail": f"{HEVC_NAME} has no specifications."})
        elif needs_cf_fix:
            corrections.append({
                "service": service,
                "kind": "custom_format",
                "target": f"customformat/{hevc_cf['id']}",
                "before": hevc_cf,
                "after": updated_cf,
                "summary": f"Corrected {HEVC_NAME} regex/flags in {service.title()}.",
            })

    by_name = {p.get("name"): p for p in profiles if isinstance(p, dict)}
    hd_profile = by_name.get("HD-1080p")
    uhd_profile = by_name.get("4K-2160p")
    any_profile = by_name.get("Any")

    for prof_name in ("HD-1080p", "4K-2160p"):
        prof = by_name.get(prof_name)
        if prof is None:
            unsupported.append({"service": service, "kind": "missing_profile", "detail": f"Required profile {prof_name} missing in {service.title()}."})
            continue
        updated = json.loads(json.dumps(prof))
        changed = False
        if updated.get("upgradeAllowed") is not False:
            updated["upgradeAllowed"] = False
            changed = True
        if int(updated.get("minFormatScore") or 0) != 0:
            updated["minFormatScore"] = 0
            changed = True
        if hevc_cf is not None:
            found_fmt = False
            for fmt in updated.get("formatItems") or []:
                if fmt.get("format") == hevc_cf.get("id") or fmt.get("name") == HEVC_NAME:
                    found_fmt = True
                    if int(fmt.get("score") or 0) != HEVC_SCORE:
                        fmt["score"] = HEVC_SCORE
                        changed = True
            if not found_fmt:
                updated.setdefault("formatItems", []).append({"format": hevc_cf["id"], "name": HEVC_NAME, "score": HEVC_SCORE})
                changed = True
        want_qualities = APPROVED_QUALITIES[service][prof_name]
        if _set_profile_allowed_names(updated, want_qualities):
            changed = True
        if changed:
            corrections.append({
                "service": service,
                "kind": "quality_profile",
                "target": f"qualityprofile/{prof['id']}",
                "before": prof,
                "after": updated,
                "summary": f"Restored {prof_name} rules (no upgrades, HEVC +{HEVC_SCORE}, approved qualities) in {service.title()}.",
            })

    for qdef in definitions:
        qname = (qdef.get("quality") or {}).get("name") or qdef.get("title") or ""
        tier = _tier_for_definition(qname)
        if not tier:
            continue
        min_s, pref_s, max_s = APPROVED_LIMITS[service][tier]
        if (qdef.get("minSize") != min_s or qdef.get("preferredSize") != pref_s or qdef.get("maxSize") != max_s):
            updated = json.loads(json.dumps(qdef))
            updated["minSize"] = min_s
            updated["preferredSize"] = pref_s
            updated["maxSize"] = max_s
            corrections.append({
                "service": service,
                "kind": "quality_definition",
                "target": f"qualitydefinition/{qdef['id']}",
                "before": qdef,
                "after": updated,
                "summary": f"Restored {qname} ({tier}) size limits ({min_s}/{pref_s}/{max_s} MB/min) in {service.title()}.",
            })

    if hd_profile and any_profile:
        any_id = any_profile.get("id")
        hd_id = hd_profile.get("id")
        drift_ids = [
            int(t["id"]) for t in titles
            if t.get("id") and t.get("qualityProfileId") == any_id and int(t["id"]) not in exceptions
        ]
        if drift_ids:
            corrections.append({
                "service": service,
                "kind": "profile_migration",
                "target": "movie/editor" if service == "radarr" else "series/editor",
                "before": {"ids": drift_ids, "qualityProfileId": any_id},
                "after": {"ids": drift_ids, "qualityProfileId": hd_id},
                "summary": f"Migrated {len(drift_ids)} {service.title()} title(s) from Any to HD-1080p (exceptions and 4K preserved).",
            })

    return corrections, unsupported


def analyze_prowlarr_compliance(proxies, indexers, tags):
    """Inspect Prowlarr FlareSolverr timeout consistency and CF indexer tag assignments."""
    corrections = []
    unsupported = []

    flare_tag = next((t for t in tags if "flaresolverr" in str(t.get("label", "")).lower()), None)
    flare_tag_id = flare_tag.get("id") if flare_tag else None

    for proxy in proxies:
        if "flaresolverr" in str(proxy.get("implementation", "")).lower() or "flaresolverr" in str(proxy.get("name", "")).lower():
            fields = proxy.get("fields") or []
            for field in fields:
                if field.get("name") == "requestTimeout":
                    val = field.get("value")
                    if isinstance(val, (int, float)) and val > MAX_FLARESOLVERR_TIMEOUT:
                        updated = json.loads(json.dumps(proxy))
                        for uf in updated.get("fields") or []:
                            if uf.get("name") == "requestTimeout":
                                uf["value"] = MAX_FLARESOLVERR_TIMEOUT
                        corrections.append({
                            "service": "prowlarr",
                            "kind": "flaresolverr_timeout",
                            "target": f"indexerproxy/{proxy['id']}",
                            "before": proxy,
                            "after": updated,
                            "summary": f"Reduced Prowlarr FlareSolverr requestTimeout from {val}s to {MAX_FLARESOLVERR_TIMEOUT}s.",
                        })

    if flare_tag_id is None:
        unsupported.append({"service": "prowlarr", "kind": "missing_tag", "detail": "FlareSolverr tag not found in Prowlarr."})
    else:
        for idx in indexers:
            if not idx.get("enable", True):
                continue
            name_low = str(idx.get("name", "")).lower()
            if any(m in name_low for m in CF_INDEXER_MARKERS):
                tag_list = list(idx.get("tags") or [])
                if flare_tag_id not in tag_list:
                    updated = json.loads(json.dumps(idx))
                    updated["tags"] = sorted(set(tag_list + [flare_tag_id]))
                    corrections.append({
                        "service": "prowlarr",
                        "kind": "flaresolverr_tag",
                        "target": f"indexer/{idx['id']}",
                        "before": idx,
                        "after": updated,
                        "summary": f"Restored FlareSolverr tag on Prowlarr indexer {idx.get('name')}.",
                    })

    return corrections, unsupported


def analyze_download_candidates(torrents):
    """Identify duplicate, oversized, stalled, and failed transfers without deleting anything."""
    candidates = []
    seen_names = {}
    for t in torrents:
        h = str(t.get("hash", ""))
        name = str(t.get("name", ""))
        state = str(t.get("state", "unknown"))
        size = int(t.get("size") or 0)
        progress = float(t.get("progress") or 0.0)
        dlspeed = int(t.get("dlspeed") or 0)
        norm = _normalize_title(name)
        is_4k = "2160p" in name.lower() or "4k" in name.lower()
        size_limit = OVERSIZED_4K_BYTES if is_4k else OVERSIZED_DEFAULT_BYTES

        if norm:
            if norm in seen_names:
                candidates.append({
                    "hash": h, "name": name, "reason": "duplicate",
                    "detail": f"Matches another transfer ({seen_names[norm][:60]}).",
                })
            else:
                seen_names[norm] = name

        if size > size_limit:
            candidates.append({
                "hash": h, "name": name, "reason": "oversized",
                "detail": f"Transfer size {size / (1024**3):.1f} GiB exceeds {size_limit / (1024**3):.0f} GiB review threshold.",
            })

        if state in ("error", "missingFiles"):
            candidates.append({
                "hash": h, "name": name, "reason": "failed",
                "detail": t.get("error") or f"Transfer state is {state}.",
            })
        elif state == "stalledDL" and dlspeed == 0 and progress < 100.0:
            candidates.append({
                "hash": h, "name": name, "reason": "stalled",
                "detail": f"Stalled at {progress:.1f}% with 0 B/s download speed.",
            })
    return candidates


def classify_indexer_state(prowlarr_status, prowlarr_health, radarr_health, sonarr_health, shared_obs):
    """Distinguish the 8 required indexer/dependency failure classes."""
    findings = []
    flare_ok = (shared_obs.get("flaresolverr") or {}).get("status") == "operational"
    dns_ok = (shared_obs.get("adguard-dns") or {}).get("status") == "operational"
    qbit_obs = shared_obs.get("qbittorrent") or {}
    vpn_ok = (qbit_obs.get("observations") or {}).get("vpn") != "unhealthy_dependency"

    if not dns_ok and (shared_obs.get("adguard-dns") or {}).get("status") in ("offline", "degraded"):
        findings.append({"class": "dns_failure", "component": "adguard-dns", "detail": "AdGuard DNS resolution failed."})
    if not flare_ok and (shared_obs.get("flaresolverr") or {}).get("status") in ("offline", "degraded"):
        findings.append({"class": "local_dependency_failure", "component": "flaresolverr", "detail": "FlareSolverr local readiness check failed."})
    if not vpn_ok:
        findings.append({"class": "local_dependency_failure", "component": "gluetun", "detail": "Gluetun VPN protection is unhealthy."})

    for row in prowlarr_status or []:
        if isinstance(row, dict) and row.get("disabledTill"):
            findings.append({
                "class": "external_provider_outage",
                "component": "prowlarr",
                "detail": f"Prowlarr indexer disabled until {row.get('disabledTill')} due to upstream failures.",
            })

    for svc_name, items in (("prowlarr", prowlarr_health), ("radarr", radarr_health), ("sonarr", sonarr_health)):
        for h in items or []:
            src = str(h.get("source", "")).lower()
            msg = str(h.get("message", "")).lower()
            if "401" in msg or "403" in msg or "unauthorized" in msg or "apikey" in msg:
                findings.append({"class": "auth_failure", "component": svc_name, "detail": f"{svc_name.title()} reported authentication failure."})
            if "429" in msg or "rate limit" in msg or "too many requests" in msg:
                findings.append({"class": "rate_limited", "component": svc_name, "detail": f"{svc_name.title()} reported upstream rate limiting (HTTP 429)."})
            elif "indexer" in src and ("ignoring" in msg or "disabled" in msg or "cooldown" in msg):
                findings.append({"class": "indexer_cooldown", "component": svc_name, "detail": f"{svc_name.title()} placed an indexer in local backoff cooldown."})
            if "application" in src or "sync" in msg:
                findings.append({"class": "synchronization_failure", "component": svc_name, "detail": f"{svc_name.title()} reported application synchronization failure."})
    return findings


class MediaAutonomy:
    def __init__(self, store, monitor, vault=None):
        self.store = store
        self.monitor = monitor
        self.vault = vault
        self._lock = asyncio.Lock()
        self._last_sync_at = 0.0
        self._sync_attempts = 0
        self._last_report = {
            "last_run": None,
            "compliance": {},
            "corrections": [],
            "candidates": [],
            "indexer_findings": [],
            "unsupported": [],
            "sync_recovery": {"attempts": 0, "last_attempt": None, "status": "idle"},
        }

    def _exceptions_for(self, service):
        with self.store.connection() as db:
            return {row[0] for row in db.execute("SELECT media_id FROM autonomy_exceptions WHERE service=?", (service,))}

    def _save_snapshot(self, service, kind, payload):
        snap_id = "snap-" + uuid4().hex[:12]
        now = timestamp()
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute(
                "INSERT INTO autonomy_snapshots(snapshot_id,service,kind,created_at,rolled_back_at,payload) VALUES(?,?,?,?,NULL,?)",
                (snap_id, service, kind, now, json.dumps(payload, sort_keys=True)),
            )
            db.execute(
                """DELETE FROM autonomy_snapshots WHERE snapshot_id NOT IN (
                    SELECT snapshot_id FROM autonomy_snapshots ORDER BY created_at DESC LIMIT ?
                )""",
                (MAX_SNAPSHOTS,),
            )
            db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)", (f"autonomy.{kind}", f"{service}:{snap_id}", now))
        return snap_id

    def list_snapshots(self, limit=25):
        with self.store.connection() as db:
            return [
                {
                    "snapshot_id": row["snapshot_id"],
                    "service": row["service"],
                    "kind": row["kind"],
                    "created_at": row["created_at"],
                    "rolled_back_at": row["rolled_back_at"],
                }
                for row in db.execute(
                    "SELECT snapshot_id,service,kind,created_at,rolled_back_at FROM autonomy_snapshots ORDER BY created_at DESC LIMIT ?",
                    (max(1, min(int(limit), 50)),),
                ).fetchall()
            ]

    def status(self):
        return {**self._last_report, "snapshots": self.list_snapshots(15)}

    async def _apply_arr_correction(self, client, url, corr):
        target = corr["target"]
        if corr["kind"] == "profile_migration":
            endpoint = "/api/v3/movie/editor" if corr["service"] == "radarr" else "/api/v3/series/editor"
            id_key = "movieIds" if corr["service"] == "radarr" else "seriesIds"
            res = await client.put(url + endpoint, json={id_key: corr["after"]["ids"], "qualityProfileId": corr["after"]["qualityProfileId"]})
            res.raise_for_status()
            return
        res = await client.put(url + "/api/v3/" + target, json=corr["after"])
        res.raise_for_status()

    async def _apply_prowlarr_correction(self, client, url, corr):
        res = await client.put(url + "/api/v1/" + corr["target"], json=corr["after"])
        res.raise_for_status()

    async def audit_and_remediate(self, dry_run=False):
        if self._lock.locked():
            return self.status()
        async with self._lock:
            corrections_applied = []
            unsupported = []
            compliance = {}
            candidates = []
            radarr_health = []
            sonarr_health = []
            prowlarr_health = []
            prowlarr_status = []

            for service in ("radarr", "sonarr"):
                client, url, err = await _arr_client(service, self.vault)
                if err:
                    compliance[service] = {"status": "unavailable", "message": err}
                    unsupported.append({"service": service, "kind": "service_unavailable", "detail": err})
                    continue
                try:
                    async with client:
                        cf_res, prof_res, def_res, lib_res, health_res = await asyncio.gather(
                            client.get(url + "/api/v3/customformat"),
                            client.get(url + "/api/v3/qualityprofile"),
                            client.get(url + "/api/v3/qualitydefinition"),
                            client.get(url + ("/api/v3/movie" if service == "radarr" else "/api/v3/series")),
                            client.get(url + "/api/v3/health"),
                        )
                        for r in (cf_res, prof_res, def_res, lib_res, health_res):
                            r.raise_for_status()
                        cfs = cf_res.json()
                        profs = prof_res.json()
                        defs = def_res.json()
                        lib = lib_res.json()
                        health = health_res.json()
                        if service == "radarr":
                            radarr_health = health
                        else:
                            sonarr_health = health
                        exceptions = await asyncio.to_thread(self._exceptions_for, service)
                        planned, unsup = analyze_arr_compliance(service, cfs, profs, defs, lib, exceptions)
                        unsupported.extend(unsup)
                        for corr in planned:
                            if not dry_run:
                                snap_id = await asyncio.to_thread(self._save_snapshot, service, corr["kind"], {"target": corr["target"], "before": corr["before"]})
                                await self._apply_arr_correction(client, url, corr)
                                corrections_applied.append({"service": service, "kind": corr["kind"], "summary": corr["summary"], "snapshot_id": snap_id})
                            else:
                                corrections_applied.append({"service": service, "kind": corr["kind"], "summary": corr["summary"], "dry_run": True})
                        compliance[service] = {
                            "status": "compliant" if not planned and not unsup else "corrected" if not dry_run and not unsup else "drift_detected",
                            "titles_checked": len(lib),
                            "corrections": len(planned),
                            "unsupported": len(unsup),
                        }
                except Exception as exc:
                    compliance[service] = {"status": "error", "message": f"{service.title()} compliance check failed."}
                    unsupported.append({"service": service, "kind": "check_error", "detail": f"{service.title()} API error during compliance check."})

            # Prowlarr check & timeout/tag correction
            p_client, p_url, p_err = await _arr_client_prowlarr(self.vault)
            if p_err:
                compliance["prowlarr"] = {"status": "unavailable", "message": p_err}
                unsupported.append({"service": "prowlarr", "kind": "service_unavailable", "detail": p_err})
            else:
                try:
                    async with p_client:
                        px_res, idx_res, tag_res, st_res, hl_res = await asyncio.gather(
                            p_client.get(p_url + "/api/v1/indexerproxy"),
                            p_client.get(p_url + "/api/v1/indexer"),
                            p_client.get(p_url + "/api/v1/tag"),
                            p_client.get(p_url + "/api/v1/indexerstatus"),
                            p_client.get(p_url + "/api/v1/health"),
                        )
                        for r in (px_res, idx_res, tag_res, st_res, hl_res):
                            r.raise_for_status()
                        prowlarr_status = st_res.json()
                        prowlarr_health = hl_res.json()
                        planned_p, unsup_p = analyze_prowlarr_compliance(px_res.json(), idx_res.json(), tag_res.json())
                        unsupported.extend(unsup_p)
                        for corr in planned_p:
                            if not dry_run:
                                snap_id = await asyncio.to_thread(self._save_snapshot, "prowlarr", corr["kind"], {"target": corr["target"], "before": corr["before"]})
                                await self._apply_prowlarr_correction(p_client, p_url, corr)
                                corrections_applied.append({"service": "prowlarr", "kind": corr["kind"], "summary": corr["summary"], "snapshot_id": snap_id})
                            else:
                                corrections_applied.append({"service": "prowlarr", "kind": corr["kind"], "summary": corr["summary"], "dry_run": True})
                        compliance["prowlarr"] = {
                            "status": "compliant" if not planned_p and not unsup_p else "corrected" if not dry_run and not unsup_p else "drift_detected",
                            "corrections": len(planned_p),
                            "unsupported": len(unsup_p),
                        }
                except Exception:
                    compliance["prowlarr"] = {"status": "error", "message": "Prowlarr compliance check failed."}
                    unsupported.append({"service": "prowlarr", "kind": "check_error", "detail": "Prowlarr API error during compliance check."})

            # qBittorrent read-only candidate scan (never deletes anything)
            q_client, q_url, _, q_err = await _qbit_session(self.vault)
            if not q_err and q_client is not None:
                try:
                    async with q_client:
                        t_res = await q_client.get(q_url + "/api/v2/torrents/info", params={"filter": "all"})
                        if t_res.status_code == 200:
                            candidates = analyze_download_candidates(t_res.json()[:100])
                except Exception:
                    pass

            shared_obs = dict(self.monitor.rows) if self.monitor else {}
            indexer_findings = classify_indexer_state(prowlarr_status, prowlarr_health, radarr_health, sonarr_health, shared_obs)

            # Bounded, dependency-gated Prowlarr ApplicationIndexerSync recovery
            sync_classes = {f["class"] for f in indexer_findings}
            deps_healthy = (
                (shared_obs.get("flaresolverr") or {}).get("status") == "operational"
                and (shared_obs.get("adguard-dns") or {}).get("status") == "operational"
                and compliance.get("prowlarr", {}).get("status") in ("compliant", "corrected")
            )
            needs_sync = bool(sync_classes & {"indexer_cooldown", "synchronization_failure"}) and not (sync_classes & {"rate_limited", "auth_failure", "dns_failure", "local_dependency_failure"})
            now_mono = time.monotonic()
            if not needs_sync:
                self._sync_attempts = 0
                sync_status = "idle"
            elif not deps_healthy:
                sync_status = "blocked_by_dependency"
            elif self._sync_attempts >= SYNC_MAX_ATTEMPTS:
                sync_status = "exhausted"
                unsupported.append({"service": "prowlarr", "kind": "sync_exhausted", "detail": "Bounded Prowlarr indexer sync attempts exhausted; manual review required."})
            elif now_mono - self._last_sync_at < SYNC_COOLDOWN_SECONDS:
                sync_status = "cooldown"
            elif not dry_run and not p_err:
                p_client2, p_url2, p_err2 = await _arr_client_prowlarr(self.vault)
                if not p_err2:
                    try:
                        async with p_client2:
                            cmd_res = await p_client2.post(p_url2 + "/api/v1/command", json={"name": "ApplicationIndexerSync", "forceSync": True})
                            cmd_res.raise_for_status()
                        self._last_sync_at = now_mono
                        self._sync_attempts += 1
                        sync_status = "triggered"
                        corrections_applied.append({"service": "prowlarr", "kind": "indexer_sync", "summary": "Triggered bounded ApplicationIndexerSync after verifying FlareSolverr & DNS health."})
                    except Exception:
                        sync_status = "failed"
                else:
                    sync_status = "unavailable"
            else:
                sync_status = "ready_dry_run"

            self._last_report = {
                "last_run": timestamp(),
                "compliance": compliance,
                "corrections": corrections_applied,
                "candidates": candidates,
                "indexer_findings": indexer_findings,
                "unsupported": unsupported,
                "sync_recovery": {"attempts": self._sync_attempts, "status": sync_status},
            }
            return self.status()

    async def rollback(self, snapshot_id):
        with self.store.connection() as db:
            row = db.execute("SELECT * FROM autonomy_snapshots WHERE snapshot_id=?", (snapshot_id,)).fetchone()
        if not row:
            return False, "Snapshot not found."
        service = row["service"]
        kind = row["kind"]
        data = json.loads(row["payload"])
        target = data["target"]
        before = data["before"]

        if service == "prowlarr":
            client, url, err = await _arr_client_prowlarr(self.vault)
            if err:
                return False, err
            async with client:
                res = await client.put(url + "/api/v1/" + target, json=before)
                res.raise_for_status()
        else:
            client, url, err = await _arr_client(service, self.vault)
            if err:
                return False, err
            async with client:
                if kind == "profile_migration":
                    endpoint = "/api/v3/movie/editor" if service == "radarr" else "/api/v3/series/editor"
                    id_key = "movieIds" if service == "radarr" else "seriesIds"
                    res = await client.put(url + endpoint, json={id_key: before["ids"], "qualityProfileId": before["qualityProfileId"]})
                else:
                    res = await client.put(url + "/api/v3/" + target, json=before)
                res.raise_for_status()

        now = timestamp()
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("UPDATE autonomy_snapshots SET rolled_back_at=? WHERE snapshot_id=?", (now, snapshot_id))
            db.execute("INSERT INTO audit(action,target,modified) VALUES(?,?,?)", ("autonomy.rollback", f"{service}:{snapshot_id}", now))
        return True, f"Rolled back {service} ({kind}) from {snapshot_id}."


async def _arr_client_prowlarr(vault):
    import os
    from .infrastructure import configured_endpoint
    import httpx
    url, token = configured_endpoint("prowlarr", 9696)
    if not url:
        return None, None, "Prowlarr endpoint is not configured."
    if vault:
        try:
            cred = await asyncio.to_thread(vault.resolve, "prowlarr")
            if cred and cred.get("token"):
                token = cred["token"]
        except Exception:
            pass
    if not token:
        return None, None, "Add Prowlarr credentials in NEXUS Credential Vault."
    client = httpx.AsyncClient(timeout=12, follow_redirects=False, trust_env=False, headers={"X-Api-Key": token})
    return client, url, None


def install(app, store, monitor, vault, require, response, ApiError):
    autonomy = MediaAutonomy(store, monitor, vault)
    app.state.media_autonomy = autonomy

    @app.get("/nexus-admin/autonomy")
    async def autonomy_status(request: Request):
        await require(request)
        return response(autonomy.status())

    @app.post("/nexus-admin/autonomy/run")
    async def autonomy_run(request: Request, dry_run: bool = False):
        await require(request)
        return response(await autonomy.audit_and_remediate(dry_run=dry_run))

    @app.post("/nexus-admin/autonomy/rollback/{snapshot_id}")
    async def autonomy_rollback(request: Request, snapshot_id: str):
        await require(request)
        if not re.fullmatch(r"snap-[a-f0-9]{12}", snapshot_id):
            raise ApiError(404, "unknown_snapshot", "Snapshot not found.")
        ok, msg = await autonomy.rollback(snapshot_id)
        if not ok:
            raise ApiError(400, "rollback_failed", msg)
        return response({"ok": True, "message": msg})
