window.COMMAND_TACTICAL_OPS = {
  "meta": {
    "commandTitle": "CHIEF OF STAFF // TACTICAL COMMAND HUD",
    "sector": "CALEBLI.COM \u2014 PORTFOLIO SECTOR",
    "generatedAtUtc": "2026-12-20T18:40:21Z",
    "dailyCycleCap": 2,
    "cyclesRemainingToday": 2,
    "activePodsCount": 6,
    "totalVerifiedCycles": 16,
    "musePeriod": "Sep\u2013Nov 2026"
  },
  "pods": [
    {
      "id": "openphr",
      "codename": "MEDBAY ALPHA",
      "sectorLabel": "SECTOR 01",
      "structureClass": "Bio-Clinical Science Facility",
      "iconType": "medbay",
      "sectorCoords": {
        "x": 21,
        "y": 24
      },
      "status": "ONLINE",
      "accent": "emerald",
      "agentSlug": "openphr-carehub",
      "primaryLoop": "PAGES-CI-SHIELDS",
      "recommendedOrderId": "DIR-MONITOR",
      "summary": "Clinical navigation, CMS hospital price transparency, and 5-gate automated QA across 295+ static pages."
    },
    {
      "id": "public-investing",
      "codename": "ORBITAL SENSOR",
      "sectorLabel": "SECTOR 02",
      "structureClass": "Comsat Equity Radar Station",
      "iconType": "comsat",
      "sectorCoords": {
        "x": 76,
        "y": 22
      },
      "status": "ACTIVE",
      "accent": "cyan",
      "agentSlug": "ai-investing",
      "primaryLoop": "EQUITY-WEEKLY-SYNC",
      "recommendedOrderId": "DIR-ALPHA",
      "summary": "Automated public equities due diligence, weekly model regime sync, and Python financial statement audit gates."
    },
    {
      "id": "venture-capital",
      "codename": "DEEP-SPACE RELAY",
      "sectorLabel": "SECTOR 03",
      "structureClass": "N-PORT Telemetry Array",
      "iconType": "relay",
      "sectorCoords": {
        "x": 82,
        "y": 62
      },
      "status": "ACTIVE",
      "accent": "blue",
      "agentSlug": "vc-intelligence",
      "primaryLoop": "PAGES-CI-SHIELDS",
      "recommendedOrderId": "DIR-DELTA",
      "summary": "Deterministic SEC N-PORT institutional mutual fund mark ingestion tracking late-stage private company valuations."
    },
    {
      "id": "personal-website",
      "codename": "COMMAND NEXUS",
      "sectorLabel": "SECTOR 04",
      "structureClass": "Executive AI Ops Citadel",
      "iconType": "command",
      "sectorCoords": {
        "x": 50,
        "y": 50
      },
      "status": "ONLINE",
      "accent": "emerald",
      "agentSlug": "digital-platform-ai-ops",
      "primaryLoop": "COS-DAILY-SWEEP",
      "recommendedOrderId": "DIR-ECHO",
      "summary": "Central governance hub, Builder-Advisor showcase, encrypted daily digest, and client-side ChaCha20-HMAC vault."
    },
    {
      "id": "civic-tools",
      "codename": "PLANETARY SCANNER",
      "sectorLabel": "SECTOR 05",
      "structureClass": "Municipal Census Foundry",
      "iconType": "scanner",
      "sectorCoords": {
        "x": 20,
        "y": 72
      },
      "status": "ACTIVE",
      "accent": "amber",
      "agentSlug": "civic-analytics",
      "primaryLoop": "PAGES-CI-SHIELDS",
      "recommendedOrderId": "DIR-CHARLIE",
      "summary": "Bay Area property tax and business payroll audits across 267 ZIP codes powered by Census ACS and ZBP APIs."
    },
    {
      "id": "vivid-vision-advisory",
      "codename": "GHOST OPS (NDA)",
      "sectorLabel": "SECTOR 06",
      "structureClass": "Cloaked Strategy Silo",
      "iconType": "ghost",
      "sectorCoords": {
        "x": 52,
        "y": 84
      },
      "status": "NDA CLOAKED",
      "accent": "violet",
      "agentSlug": null,
      "primaryLoop": "EXEC-OPS-SPRINT",
      "recommendedOrderId": "DIR-BRAVO",
      "summary": "Confidential ophthalmic VR perimetry commercialization, partnerships, and strategic advisory behind NDA firewall."
    }
  ],
  "activeLoops": [
    {
      "id": "COS-DAILY-SWEEP",
      "name": "Chief of Staff Live Daily Digest",
      "podId": "personal-website",
      "type": "CRON",
      "status": "ONLINE",
      "schedule": "Daily 05:15 PST (13:15 UTC)",
      "costTier": "$0 Deterministic \u2022 GitHub Actions",
      "detail": "Probes 5 live web properties, checks equity underwriting drift, and seals X25519 + ChaCha20-HMAC encrypted briefing."
    },
    {
      "id": "EQUITY-WEEKLY-SYNC",
      "name": "Public Equities Model & Regime Sync",
      "podId": "public-investing",
      "type": "CRON",
      "status": "ONLINE",
      "schedule": "Weekly Saturday",
      "costTier": "$0 Deterministic \u2022 GitHub Actions",
      "detail": "Refreshes covered equity model metrics, regime analytics, and runs automated financial audit assertions."
    },
    {
      "id": "MUSE-INBOX-WATCH",
      "name": "Muse (Lotus) Personal Chief of Staff",
      "podId": "personal-website",
      "type": "ACTIVE",
      "status": "ACTIVE",
      "schedule": "Daily Sweep \u2022 2h Watch \u2022 Weekly Check-In",
      "costTier": "Approval-Gated \u2022 Tiers 0\u20133",
      "detail": "3 mailboxes \u2022 46\u201375 filings/day (archive-only) \u2022 ~36 active commitments \u2022 0 unapproved external sends."
    },
    {
      "id": "EXEC-OPS-SPRINT",
      "name": "4-Tier Build & Verify Dispatch Engine",
      "podId": "personal-website",
      "type": "ON-DEMAND",
      "status": "STANDBY",
      "schedule": "Cap: Max 2 Cycles / Day",
      "costTier": "96.2% High-Speed \u2022 3.8% Frontier",
      "detail": "Zero-token preflight -> 1 frontier triage call -> bounded builder edits -> independent QA sign-off."
    },
    {
      "id": "PAGES-CI-SHIELDS",
      "name": "Zero-Recurrence CI Shield Gates",
      "podId": "openphr",
      "type": "CI",
      "status": "ONLINE",
      "schedule": "On Every Push to main",
      "costTier": "$0 Automated Verification",
      "detail": "13 automated quality, clinical, SEO, N-PORT schema, Census, privacy, and crypto leak checks before live publish."
    }
  ],
  "recommendations": [
    {
      "id": "DIR-ALPHA",
      "priority": "ALPHA",
      "podId": "public-investing",
      "title": "Automate Q4 2026 Earnings Ingestion & Schema Regression Suite",
      "rationale": "Highest engineering ROI because the Saturday weekly sync already runs autonomously \u2014 adding automated Q4 actuals and strict model schema assertions hardens every future run.",
      "estimatedCycles": "1 cycle",
      "computeTier": "High-Speed Build + QA",
      "status": "RECOMMENDED",
      "dispatchPrompt": "Run a bounded execute cycle on public-investing: pull latest remote commits, automate Q4 2026 earnings actuals ingestion and valuation multiple refresh, add a model schema regression test suite, and verify with syntax + financial audit gates."
    },
    {
      "id": "DIR-BRAVO",
      "priority": "BRAVO",
      "podId": "vivid-vision-advisory",
      "title": "Finalize Biopharma & Clinical Trials Playbook (NDA-Gated)",
      "rationale": "Top strategic priority on the advisory roadmap \u2014 consolidate commercialization positioning and partnership readiness inside the confidential workspace with zero public client disclosures.",
      "estimatedCycles": "1 cycle",
      "computeTier": "Strategic Draft (Private)",
      "status": "READY",
      "dispatchPrompt": "Draft the next commercialization playbook and partnership readiness milestone for Vivid Vision Advisory strictly behind NDA confidentiality rules (no confidential partner/investor names exported to public logs)."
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
      "dispatchPrompt": "Add a client-side downloadable CSV export button for county-level business-to-tax leverage audit rankings in bay-area-property-tax and verify with the automated Census tracker gate."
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
      "dispatchPrompt": "Harmonize shared UI layout and metadata parity across the VC Intelligence fund dashboards and add a cross-fund alert flagging >15% valuation mark divergence across quarterly N-PORT filings."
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
      "dispatchPrompt": "Automate zero-token public showcase export syncing after weekly cycles and add a sanitized velocity & model-tiering trend visualization inside executive-ops/."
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
      "dispatchPrompt": "Audit live openphr.org endpoints, sitemap count, Search Console click trends, and confirm any newly requested content deltas before adding new items to the engineering queue."
    }
  ],
  "recentCycles": [
    {
      "date": "2026-12-05",
      "podId": "openphr",
      "mode": "execute",
      "outcome": "pass",
      "frontierCalls": 0,
      "highSpeedCalls": 3,
      "verifierCalls": 2
    },
    {
      "date": "2026-12-05",
      "podId": "openphr",
      "mode": "execute",
      "outcome": "fail",
      "frontierCalls": 0,
      "highSpeedCalls": 3,
      "verifierCalls": 2
    },
    {
      "date": "2026-12-05",
      "podId": "openphr",
      "mode": "execute",
      "outcome": "pass",
      "frontierCalls": 0,
      "highSpeedCalls": 3,
      "verifierCalls": 2
    },
    {
      "date": "2026-12-05",
      "podId": "openphr",
      "mode": "execute",
      "outcome": "pass",
      "frontierCalls": 0,
      "highSpeedCalls": 3,
      "verifierCalls": 2
    },
    {
      "date": "2026-12-05",
      "podId": "civic-tools",
      "mode": "execute",
      "outcome": "pass",
      "frontierCalls": 1,
      "highSpeedCalls": 3,
      "verifierCalls": 2
    },
    {
      "date": "2026-12-05",
      "podId": "venture-capital",
      "mode": "execute",
      "outcome": "pass",
      "frontierCalls": 1,
      "highSpeedCalls": 3,
      "verifierCalls": 2
    },
    {
      "date": "2026-11-29",
      "podId": "personal-website",
      "mode": "execute",
      "outcome": "fail",
      "frontierCalls": 0,
      "highSpeedCalls": 3,
      "verifierCalls": 2
    },
    {
      "date": "2026-11-27",
      "podId": "personal-website",
      "mode": "execute",
      "outcome": "pass",
      "frontierCalls": 0,
      "highSpeedCalls": 3,
      "verifierCalls": 2
    },
    {
      "date": "2026-11-26",
      "podId": "openphr",
      "mode": "execute",
      "outcome": "pass",
      "frontierCalls": 0,
      "highSpeedCalls": 3,
      "verifierCalls": 2
    },
    {
      "date": "2026-11-26",
      "podId": "openphr",
      "mode": "execute",
      "outcome": "fail",
      "frontierCalls": 0,
      "highSpeedCalls": 3,
      "verifierCalls": 2
    }
  ]
};
