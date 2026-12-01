window.COS_DAILY_DIGEST = {
  "generatedAtUtc": "2026-12-01T13:26:07Z",
  "digestDatePt": "Dec 1, 2026",
  "scheduleNote": "Automated daily 13:15 UTC (05:15 PST) via GitHub Actions • $0 LLM preflight",
  "summaryKpis": {
    "domainsOk": 5,
    "domainsTotal": 5,
    "openphrSitemapUrls": 106,
    "openphrLatestLastmod": "2026-11-26",
    "openphrGa4Active": true,
    "equitiesTracked": 5,
    "thesisReviewCount": 0,
    "underReviewCount": 1,
    "watchDriftCount": 1,
    "latestEquityDate": "2026-12-01",
    "liveAgentsCount": 6,
    "totalCommits": 1491,
    "commits30d": 75,
    "cacheHitPct": 90.7,
    "totalTokensFormatted": "601.7M"
  },
  "actionAlerts": [
    {
      "severity": "MEDIUM",
      "area": "AI Investing (GRAB)",
      "title": "GRAB Governed at HOLD / UNDER REVIEW (USD$3.80 PT)",
      "detail": "Governed at HOLD / UNDER REVIEW (USD$3.80 PT): $2.85 stop-loss & Atome $1.49B BNPL overhang reflected at $2.88; monitoring for NPL <2% & Q4 GAAP FCF conversion."
    },
    {
      "severity": "MEDIUM",
      "area": "AI Investing (APX)",
      "title": "APX Snapshot Watch — -5.3% vs Model",
      "detail": "Trading -5.3% below A$1.33 model snapshot (+8.6% 30D); monitor relative to target A$2.28."
    },
    {
      "severity": "INFO",
      "area": "OpenPHR & CareHub",
      "title": "Live Sitemap 106 URLs (lastmod 2026-11-26) & Weekly Growth Target",
      "detail": "openphr.org HTTP 200 with GA4=active. Track Search Console indexation lift from 135 -> 148 pages and weekly engaged sessions from 11-15/wk toward 20/wk by end of Dec 2026."
    },
    {
      "severity": "INFO",
      "area": "VC Intelligence",
      "title": "SEC N-PORT Pipeline & Working-Tree Hygiene",
      "detail": "vc.calebli.com HTTP 200; keep quarterly N-PORT ingestion deterministic and reconcile local working-tree diff before next mark refresh."
    }
  ],
  "domainChecks": [
    {
      "id": "openphr",
      "name": "OpenPHR & CareHub",
      "url": "https://openphr.org",
      "statusHttp": 200,
      "ok": true,
      "latencyMs": 314,
      "detail": "Sitemap 106 URLs • latest lastmod 2026-11-26 • GA4 active"
    },
    {
      "id": "public-investing",
      "name": "AI Investing Terminal",
      "url": "https://investing.calebli.com",
      "statusHttp": 200,
      "ok": true,
      "latencyMs": 240,
      "detail": "5 covered equities • live closes through 2026-12-01 • Weekly Sat sync active (audit 2026-11-30)"
    },
    {
      "id": "venture-capital",
      "name": "VC Intelligence",
      "url": "https://vc.calebli.com",
      "statusHttp": 200,
      "ok": true,
      "latencyMs": 256,
      "detail": "Quarterly SEC N-PORT mark analytics live"
    },
    {
      "id": "civic-tools",
      "name": "Bay Area Property Tax & Business Audit",
      "url": "https://calebli.com/bay-area-property-tax/",
      "statusHttp": 200,
      "ok": true,
      "latencyMs": 178,
      "detail": "267 Bay Area ZCTAs (9 counties) Census audit live"
    },
    {
      "id": "personal-website",
      "name": "Personal Website & AI Ops Hub",
      "url": "https://calebli.com/executive-ops/",
      "statusHttp": 200,
      "ok": true,
      "latencyMs": 266,
      "detail": "Root homepage + AI Ops hub HTTP 200 • 6 live agents published"
    }
  ],
  "equityWatch": [
    {
      "ticker": "GRAB",
      "name": "Grab Holdings Ltd.",
      "currency": "$",
      "stance": "HOLD / UNDER REVIEW",
      "snapshotPrice": 2.88,
      "snapshotPriceStr": "USD$2.88",
      "targetPrice": 3.8,
      "targetPriceStr": "USD$3.80",
      "latestDate": "2026-11-30",
      "latestClose": 2.88,
      "latestCloseStr": "$2.88",
      "change1dPct": -2.4,
      "change30dPct": 4.3,
      "ytdPct": -43.3,
      "driftFromSnapshotPct": 0.0,
      "impliedUpsideLivePct": 31.9,
      "digestSignal": "UNDER REVIEW",
      "signalNote": "Governed at HOLD / UNDER REVIEW (USD$3.80 PT): $2.85 stop-loss & Atome $1.49B BNPL overhang reflected at $2.88; monitoring for NPL <2% & Q4 GAAP FCF conversion."
    },
    {
      "ticker": "APX",
      "name": "Appen Limited",
      "currency": "A$",
      "stance": "STRONG BUY / LONG",
      "snapshotPrice": 1.33,
      "snapshotPriceStr": "A$1.33",
      "targetPrice": 2.28,
      "targetPriceStr": "A$2.28",
      "latestDate": "2026-12-01",
      "latestClose": 1.26,
      "latestCloseStr": "A$1.26",
      "change1dPct": -5.3,
      "change30dPct": 8.6,
      "ytdPct": 46.5,
      "driftFromSnapshotPct": -5.3,
      "impliedUpsideLivePct": 81.0,
      "digestSignal": "WATCH DRIFT",
      "signalNote": "Trading -5.3% below A$1.33 model snapshot (+8.6% 30D); monitor relative to target A$2.28."
    },
    {
      "ticker": "PYPL",
      "name": "PayPal Holdings Inc.",
      "currency": "$",
      "stance": "NEUTRAL / VALUE HOLD",
      "snapshotPrice": 58.72,
      "snapshotPriceStr": "USD$58.72",
      "targetPrice": 82.0,
      "targetPriceStr": "USD$82.00",
      "latestDate": "2026-11-30",
      "latestClose": 58.72,
      "latestCloseStr": "$58.72",
      "change1dPct": 0.2,
      "change30dPct": 3.1,
      "ytdPct": 1.6,
      "driftFromSnapshotPct": 0.0,
      "impliedUpsideLivePct": 39.6,
      "digestSignal": "ALIGNED",
      "signalNote": "Live close $58.72 tracks within +0.0% of USD$58.72 model mark (+39.6% implied to target)."
    },
    {
      "ticker": "UBER",
      "name": "Uber Technologies Inc.",
      "currency": "$",
      "stance": "OVERWEIGHT",
      "snapshotPrice": 65.9,
      "snapshotPriceStr": "USD$65.90",
      "targetPrice": 105.0,
      "targetPriceStr": "USD$105.00",
      "latestDate": "2026-11-30",
      "latestClose": 65.9,
      "latestCloseStr": "$65.90",
      "change1dPct": -2.1,
      "change30dPct": 0.2,
      "ytdPct": -20.5,
      "driftFromSnapshotPct": 0.0,
      "impliedUpsideLivePct": 59.3,
      "digestSignal": "ALIGNED",
      "signalNote": "Live close $65.90 tracks within +0.0% of USD$65.90 model mark (+59.3% implied to target)."
    },
    {
      "ticker": "ADSK",
      "name": "Autodesk, Inc.",
      "currency": "$",
      "stance": "BUY / OVERWEIGHT",
      "snapshotPrice": 247.71,
      "snapshotPriceStr": "USD$247.71",
      "targetPrice": 285.0,
      "targetPriceStr": "USD$285.00",
      "latestDate": "2026-11-30",
      "latestClose": 247.71,
      "latestCloseStr": "$247.71",
      "change1dPct": 0.0,
      "change30dPct": 2.5,
      "ytdPct": -13.6,
      "driftFromSnapshotPct": 0.0,
      "impliedUpsideLivePct": 15.1,
      "digestSignal": "ALIGNED",
      "signalNote": "Live close $247.71 tracks within +0.0% of USD$247.71 model mark (+15.1% implied to target)."
    }
  ],
  "recentCommits": [
    {
      "sha": "d5f6b3a",
      "date": "2026-11-30",
      "message": "Sync Chief of Staff Daily Digest with updated stock stances (GRAB HOLD / UNDER REVIEW) and weekly audit",
      "repo": "calebli.com"
    },
    {
      "sha": "d9cd957",
      "date": "2026-11-30",
      "message": "chore: refresh Chief of Staff live daily digest [2026-11-30]",
      "repo": "calebli.com"
    },
    {
      "sha": "8d880d4",
      "date": "2026-11-30",
      "message": "Add Chief of Staff live daily digest, equity drift monitor, and daily GitHub Actions workflow",
      "repo": "calebli.com"
    },
    {
      "sha": "a1e3482",
      "date": "2026-11-29",
      "message": "List live-only agents on front page with click-through Narrative, SOP, and time-series impact metrics",
      "repo": "calebli.com"
    }
  ]
};
