#!/usr/bin/env python3
"""
Deterministic zero-token generator for Caleb Li's StarCraft Terran Command Center HUD
at calebli.com/command/.

Reads public sanitized telemetry only (zero private domains, zero task IDs, zero NDA names):
  - executive-ops/data/public_overview.json
  - executive-ops/data/muse_layer.json
  - optional local runs.jsonl (graceful fallback if unavailable in CI)

Outputs synchronized JSON + JS globals:
  - command/data/tactical_ops.json
  - command/data/tactical_ops.js
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
COMMAND_DIR = SCRIPT_DIR.parent
SITE_ROOT = COMMAND_DIR.parent
DATA_DIR = COMMAND_DIR / "data"

PUBLIC_OVERVIEW_PATH = SITE_ROOT / "executive-ops" / "data" / "public_overview.json"
MUSE_LAYER_PATH = SITE_ROOT / "executive-ops" / "data" / "muse_layer.json"
LOCAL_RUNS_LOG = Path(
    "C:/Users/caleb/.gemini/config/plugins/executive-ops/skills/executive-ops/resources/logs/runs.jsonl"
)

ALLOWED_PUBLIC_PODS = {
    "openphr",
    "public-investing",
    "venture-capital",
    "personal-website",
    "civic-tools",
    "vivid-vision-advisory",
}

POD_BLUEPRINTS = [
    {
        "id": "openphr",
        "codename": "MEDBAY ALPHA",
        "sectorLabel": "SECTOR 01",
        "structureClass": "Bio-Clinical Science Facility",
        "iconType": "medbay",
        "sectorCoords": {"x": 21, "y": 24},
        "status": "ONLINE",
        "accent": "emerald",
        "agentSlug": "openphr-carehub",
        "primaryLoop": "PAGES-CI-SHIELDS",
        "recommendedOrderId": "DIR-MONITOR",
        "summary": "Clinical navigation, CMS hospital price transparency, and 5-gate automated QA across 295+ static pages.",
    },
    {
        "id": "public-investing",
        "codename": "ORBITAL SENSOR",
        "sectorLabel": "SECTOR 02",
        "structureClass": "Comsat Equity Radar Station",
        "iconType": "comsat",
        "sectorCoords": {"x": 76, "y": 22},
        "status": "ACTIVE",
        "accent": "cyan",
        "agentSlug": "ai-investing",
        "primaryLoop": "EQUITY-WEEKLY-SYNC",
        "recommendedOrderId": "DIR-ALPHA",
        "summary": "Automated public equities due diligence, weekly model regime sync, and Python financial statement audit gates.",
    },
    {
        "id": "venture-capital",
        "codename": "DEEP-SPACE RELAY",
        "sectorLabel": "SECTOR 03",
        "structureClass": "N-PORT Telemetry Array",
        "iconType": "relay",
        "sectorCoords": {"x": 82, "y": 62},
        "status": "ACTIVE",
        "accent": "blue",
        "agentSlug": "vc-intelligence",
        "primaryLoop": "PAGES-CI-SHIELDS",
        "recommendedOrderId": "DIR-DELTA",
        "summary": "Deterministic SEC N-PORT institutional mutual fund mark ingestion tracking late-stage private company valuations.",
    },
    {
        "id": "personal-website",
        "codename": "COMMAND NEXUS",
        "sectorLabel": "SECTOR 04",
        "structureClass": "Executive AI Ops Citadel",
        "iconType": "command",
        "sectorCoords": {"x": 50, "y": 50},
        "status": "ONLINE",
        "accent": "emerald",
        "agentSlug": "digital-platform-ai-ops",
        "primaryLoop": "COS-DAILY-SWEEP",
        "recommendedOrderId": "DIR-ECHO",
        "summary": "Central governance hub, Builder-Advisor showcase, encrypted daily digest, and client-side ChaCha20-HMAC vault.",
    },
    {
        "id": "civic-tools",
        "codename": "PLANETARY SCANNER",
        "sectorLabel": "SECTOR 05",
        "structureClass": "Municipal Census Foundry",
        "iconType": "scanner",
        "sectorCoords": {"x": 20, "y": 72},
        "status": "ACTIVE",
        "accent": "amber",
        "agentSlug": "civic-analytics",
        "primaryLoop": "PAGES-CI-SHIELDS",
        "recommendedOrderId": "DIR-CHARLIE",
        "summary": "Bay Area property tax and business payroll audits across 267 ZIP codes powered by Census ACS and ZBP APIs.",
    },
    {
        "id": "vivid-vision-advisory",
        "codename": "GHOST OPS (NDA)",
        "sectorLabel": "SECTOR 06",
        "structureClass": "Cloaked Strategy Silo",
        "iconType": "ghost",
        "sectorCoords": {"x": 52, "y": 84},
        "status": "NDA CLOAKED",
        "accent": "violet",
        "agentSlug": None,
        "primaryLoop": "EXEC-OPS-SPRINT",
        "recommendedOrderId": "DIR-BRAVO",
        "summary": "Confidential ophthalmic VR perimetry commercialization, partnerships, and strategic advisory behind NDA firewall.",
    },
]

ACTIVE_LOOPS = [
    {
        "id": "COS-DAILY-SWEEP",
        "name": "Chief of Staff Live Daily Digest",
        "podId": "personal-website",
        "type": "CRON",
        "status": "ONLINE",
        "schedule": "Daily 05:15 PST (13:15 UTC)",
        "costTier": "$0 Deterministic • GitHub Actions",
        "detail": "Probes 5 live web properties, checks equity underwriting drift, and seals X25519 + ChaCha20-HMAC encrypted briefing.",
    },
    {
        "id": "EQUITY-WEEKLY-SYNC",
        "name": "Public Equities Model & Regime Sync",
        "podId": "public-investing",
        "type": "CRON",
        "status": "ONLINE",
        "schedule": "Weekly Saturday",
        "costTier": "$0 Deterministic • GitHub Actions",
        "detail": "Refreshes covered equity model metrics, regime analytics, and runs automated financial audit assertions.",
    },
    {
        "id": "MUSE-INBOX-WATCH",
        "name": "Muse (Lotus) Personal Chief of Staff",
        "podId": "personal-website",
        "type": "ACTIVE",
        "status": "ACTIVE",
        "schedule": "Daily Sweep • 2h Watch • Weekly Check-In",
        "costTier": "Approval-Gated • Tiers 0–3",
        "detail": "3 mailboxes • 46–75 filings/day (archive-only) • ~36 active commitments • 0 unapproved external sends.",
    },
    {
        "id": "EXEC-OPS-SPRINT",
        "name": "4-Tier Build & Verify Dispatch Engine",
        "podId": "personal-website",
        "type": "ON-DEMAND",
        "status": "STANDBY",
        "schedule": "Cap: Max 2 Cycles / Day",
        "costTier": "96.2% High-Speed • 3.8% Frontier",
        "detail": "Zero-token preflight -> 1 frontier triage call -> bounded builder edits -> independent QA sign-off.",
    },
    {
        "id": "PAGES-CI-SHIELDS",
        "name": "Zero-Recurrence CI Shield Gates",
        "podId": "openphr",
        "type": "CI",
        "status": "ONLINE",
        "schedule": "On Every Push to main",
        "costTier": "$0 Automated Verification",
        "detail": "13 automated quality, clinical, SEO, N-PORT schema, Census, privacy, and crypto leak checks before live publish.",
    },
]

RECOMMENDATIONS = [
    {
        "id": "DIR-ALPHA",
        "priority": "ALPHA",
        "podId": "public-investing",
        "title": "Automate Q4 2026 Earnings Ingestion & Schema Regression Suite",
        "rationale": "Highest engineering ROI because the Saturday weekly sync already runs autonomously — adding automated Q4 actuals and strict model schema assertions hardens every future run.",
        "estimatedCycles": "1 cycle",
        "computeTier": "High-Speed Build + QA",
        "status": "RECOMMENDED",
        "dispatchPrompt": "Run a bounded execute cycle on public-investing: pull latest remote commits, automate Q4 2026 earnings actuals ingestion and valuation multiple refresh, add a model schema regression test suite, and verify with syntax + financial audit gates.",
    },
    {
        "id": "DIR-BRAVO",
        "priority": "BRAVO",
        "podId": "vivid-vision-advisory",
        "title": "Finalize Biopharma & Clinical Trials Playbook (NDA-Gated)",
        "rationale": "Top strategic priority on the advisory roadmap — consolidate commercialization positioning and partnership readiness inside the confidential workspace with zero public client disclosures.",
        "estimatedCycles": "1 cycle",
        "computeTier": "Strategic Draft (Private)",
        "status": "READY",
        "dispatchPrompt": "Draft the next commercialization playbook and partnership readiness milestone for Vivid Vision Advisory strictly behind NDA confidentiality rules (no confidential partner/investor names exported to public logs).",
    },
    {
        "id": "DIR-CHARLIE",
        "priority": "CHARLIE",
        "podId": "civic-tools",
        "title": "Ship Downloadable CSV Export for County Tax Audit Rankings",
        "rationale": "Low-risk public utility win on the Bay Area Property Tax tool enabling journalists and residents to export county business-to-tax leverage rankings directly.",
        "estimatedCycles": "0.5 cycle",
        "computeTier": "High-Speed Build + QA",
        "status": "QUEUED",
        "dispatchPrompt": "Add a client-side downloadable CSV export button for county-level business-to-tax leverage audit rankings in bay-area-property-tax and verify with the automated Census tracker gate.",
    },
    {
        "id": "DIR-DELTA",
        "priority": "DELTA",
        "podId": "venture-capital",
        "title": "Harmonize Fund UI & Add >15% Valuation Dispersion Alert",
        "rationale": "Standardizes metadata parity across mutual fund valuation dashboards and flags material >15% mark divergence across funds automatically.",
        "estimatedCycles": "1 cycle",
        "computeTier": "High-Speed Build + QA",
        "status": "QUEUED",
        "dispatchPrompt": "Harmonize shared UI layout and metadata parity across the VC Intelligence fund dashboards and add a cross-fund alert flagging >15% valuation mark divergence across quarterly N-PORT filings.",
    },
    {
        "id": "DIR-ECHO",
        "priority": "ECHO",
        "podId": "personal-website",
        "title": "Automate Showcase Telemetry Sync & Velocity Trend Chart",
        "rationale": "Eliminates manual dashboard exports after weekly cycles and visualizes sanitized model-tiering velocity inside the AI Ops hub.",
        "estimatedCycles": "0.5 cycle",
        "computeTier": "High-Speed Build + QA",
        "status": "QUEUED",
        "dispatchPrompt": "Automate zero-token public showcase export syncing after weekly cycles and add a sanitized velocity & model-tiering trend visualization inside executive-ops/.",
    },
    {
        "id": "DIR-MONITOR",
        "priority": "MONITOR",
        "podId": "openphr",
        "title": "Hold Production Green & Run Optional Live Content Audit",
        "rationale": "Core engineering roadmap is 11/11 complete with homepage HTML under 200 KB and 106 flagship sitemap URLs. Next check is weekly Search Console indexation, clicks, and optional delta audit.",
        "estimatedCycles": "0 cycles (Audit)",
        "computeTier": "Zero-Token Live Probe",
        "status": "NOMINAL",
        "dispatchPrompt": "Audit live openphr.org endpoints, sitemap count, Search Console click trends, and confirm any newly requested content deltas before adding new items to the engineering queue.",
    },
]

FALLBACK_RECENT_CYCLES = [
    {"date": "2026-12-05", "podId": "openphr", "mode": "execute", "outcome": "pass", "frontierCalls": 0, "highSpeedCalls": 3, "verifierCalls": 2},
    {"date": "2026-12-05", "podId": "openphr", "mode": "execute", "outcome": "pass", "frontierCalls": 0, "highSpeedCalls": 3, "verifierCalls": 2},
    {"date": "2026-12-05", "podId": "openphr", "mode": "execute", "outcome": "pass", "frontierCalls": 0, "highSpeedCalls": 3, "verifierCalls": 2},
    {"date": "2026-12-05", "podId": "civic-tools", "mode": "execute", "outcome": "pass", "frontierCalls": 1, "highSpeedCalls": 3, "verifierCalls": 2},
    {"date": "2026-12-05", "podId": "venture-capital", "mode": "execute", "outcome": "pass", "frontierCalls": 1, "highSpeedCalls": 3, "verifierCalls": 2},
]


def load_recent_public_cycles() -> list[dict]:
    if not LOCAL_RUNS_LOG.exists():
        return FALLBACK_RECENT_CYCLES
    rows: list[dict] = []
    for raw in LOCAL_RUNS_LOG.read_text(encoding="utf-8", errors="ignore").splitlines():
        raw = raw.strip()
        if not raw:
            continue
        try:
            rec = json.loads(raw)
        except json.JSONDecodeError:
            continue
        projects = [p for p in (rec.get("projects") or []) if p in ALLOWED_PUBLIC_PODS]
        if not projects:
            continue
        calls = rec.get("calls") or {}
        rows.append(
            {
                "date": str(rec.get("localDate") or str(rec.get("timestamp") or "")[:10]),
                "podId": projects[0],
                "mode": str(rec.get("mode") or "plan"),
                "outcome": str(rec.get("outcome") or "pass"),
                "frontierCalls": int(calls.get("pro", 0) or 0),
                "highSpeedCalls": int(calls.get("flash", 0) or 0),
                "verifierCalls": int(calls.get("flash_lite", 0) or 0),
            }
        )
    if not rows:
        return FALLBACK_RECENT_CYCLES
    return list(reversed(rows[-10:]))


def main() -> None:
    overview = json.loads(PUBLIC_OVERVIEW_PATH.read_text(encoding="utf-8"))
    muse = json.loads(MUSE_LAYER_PATH.read_text(encoding="utf-8"))
    kpis = overview.get("kpis") or {}

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Dynamically reflect actual efficiency percentage inside EXEC-OPS-SPRINT loop costTier
    eff = kpis.get("costEfficientSharePct", 96.2)
    fro = kpis.get("frontierSharePct", 3.8)
    loops = []
    for lp in ACTIVE_LOOPS:
        item = dict(lp)
        if item["id"] == "EXEC-OPS-SPRINT":
            item["costTier"] = f"{eff:.1f}% High-Speed • {fro:.1f}% Frontier"
        loops.append(item)

    payload = {
        "meta": {
            "commandTitle": "CHIEF OF STAFF // TACTICAL COMMAND HUD",
            "sector": "CALEBLI.COM — PORTFOLIO SECTOR",
            "generatedAtUtc": generated_at,
            "dailyCycleCap": 2,
            "cyclesRemainingToday": 2,
            "activePodsCount": len(POD_BLUEPRINTS),
            "totalVerifiedCycles": int(kpis.get("verifiedCycles", 0)),
            "musePeriod": str((muse.get("meta") or {}).get("period") or "Sep–Nov 2026"),
        },
        "pods": POD_BLUEPRINTS,
        "activeLoops": loops,
        "recommendations": RECOMMENDATIONS,
        "recentCycles": load_recent_public_cycles(),
    }

    json_text = json.dumps(payload, indent=2)
    out_json = DATA_DIR / "tactical_ops.json"
    out_js = DATA_DIR / "tactical_ops.js"
    out_json.write_text(json_text + "\n", encoding="utf-8")
    out_js.write_text("window.COMMAND_TACTICAL_OPS = " + json_text + ";\n", encoding="utf-8")
    print(
        f"Generated tactical_ops (.json + .js): {len(POD_BLUEPRINTS)} pods, "
        f"{len(loops)} loops, {len(RECOMMENDATIONS)} directives, "
        f"{len(payload['recentCycles'])} recent cycles -> {DATA_DIR}"
    )


if __name__ == "__main__":
    main()
