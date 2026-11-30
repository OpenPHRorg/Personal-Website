window.COS_DAILY_DIGEST = {
  "generatedAtUtc": "2026-11-30T13:20:34Z",
  "digestDatePt": "Nov 30, 2026",
  "scheduleNote": "Automated daily 13:15 UTC (05:15 PST) via GitHub Actions • $0 LLM preflight",
  "summaryKpis": {
    "domainsOk": 5,
    "domainsTotal": 5,
    "openphrSitemapUrls": 106,
    "openphrLatestLastmod": "2026-11-26",
    "openphrGa4Active": true,
    "equitiesTracked": 5,
    "thesisReviewCount": 1,
    "watchDriftCount": 1,
    "latestEquityDate": "2026-11-30",
    "liveAgentsCount": 6,
    "totalCommits": 1491,
    "commits30d": 75,
    "cacheHitPct": 90.7,
    "totalTokensFormatted": "601.7M"
  },
  "actionAlerts": [
    {
      "severity": "HIGH",
      "area": "AI Investing (GRAB)",
      "title": "GRAB Underwriting Drift Alert — THESIS REVIEW REQUIRED",
      "detail": "investing.calebli.com/app.js still displays OVERWEIGHT at a frozen USD$3.41 snapshot (Nov 6 post-Q3 pop), while factual_daily_prices.js closed 2026-11-27 at $2.95 (-13.5% vs mark; -41.9% YTD). Downward pressure stems from the $1.49B cash Atome Financial BNPL deal (credit/NPL risk & analyst caution), $750M Malaysia AI JDs, blocked $600M foodpanda Taiwan deal ($60M breakup fee), thin GAAP margins, and ASEAN FX — re-underwrite stance & stop-loss gate."
    },
    {
      "severity": "MEDIUM",
      "area": "AI Investing (ADSK)",
      "title": "ADSK Snapshot Watch — -5.4% vs Model",
      "detail": "Trading -5.4% below USD$261.72 model snapshot (+2.2% 30D); monitor relative to target USD$285.00."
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
      "latencyMs": 173,
      "detail": "Sitemap 106 URLs • latest lastmod 2026-11-26 • GA4 active"
    },
    {
      "id": "public-investing",
      "name": "AI Investing Terminal",
      "url": "https://investing.calebli.com",
      "statusHttp": 200,
      "ok": true,
      "latencyMs": 753,
      "detail": "5 covered equities • live closes through 2026-11-30"
    },
    {
      "id": "venture-capital",
      "name": "VC Intelligence",
      "url": "https://vc.calebli.com",
      "statusHttp": 200,
      "ok": true,
      "latencyMs": 348,
      "detail": "Quarterly SEC N-PORT mark analytics live"
    },
    {
      "id": "civic-tools",
      "name": "Bay Area Property Tax & Business Audit",
      "url": "https://calebli.com/bay-area-property-tax/",
      "statusHttp": 200,
      "ok": true,
      "latencyMs": 184,
      "detail": "267 Bay Area ZCTAs (9 counties) Census audit live"
    },
    {
      "id": "personal-website",
      "name": "Personal Website & AI Ops Hub",
      "url": "https://calebli.com/executive-ops/",
      "statusHttp": 200,
      "ok": true,
      "latencyMs": 449,
      "detail": "Root homepage + AI Ops hub HTTP 200 • 6 live agents published"
    }
  ],
  "equityWatch": [
    {
      "ticker": "GRAB",
      "name": "Grab Holdings Ltd.",
      "currency": "$",
      "stance": "OVERWEIGHT",
      "snapshotPrice": 3.41,
      "snapshotPriceStr": "USD$3.41",
      "targetPrice": 4.62,
      "targetPriceStr": "USD$4.62",
      "latestDate": "2026-11-27",
      "latestClose": 2.95,
      "latestCloseStr": "$2.95",
      "change1dPct": 8.5,
      "change30dPct": 7.3,
      "ytdPct": -41.9,
      "driftFromSnapshotPct": -13.5,
      "impliedUpsideLivePct": 56.6,
      "digestSignal": "THESIS REVIEW REQUIRED",
      "signalNote": "Closed $2.95 (-13.5% vs Nov 6 $3.41 post-Q3 mark; -41.9% YTD): Q3 Adj. EBITDA beat ($237M) overshadowed by $1.49B Atome BNPL cash deal & thin GAAP margin overhang — review OVERWEIGHT stance & stop-loss gate."
    },
    {
      "ticker": "APX",
      "name": "Appen Limited",
      "currency": "A$",
      "stance": "STRONG BUY / LONG",
      "snapshotPrice": 1.07,
      "snapshotPriceStr": "A$1.07",
      "targetPrice": 2.28,
      "targetPriceStr": "A$2.28",
      "latestDate": "2026-11-30",
      "latestClose": 1.33,
      "latestCloseStr": "A$1.33",
      "change1dPct": 3.1,
      "change30dPct": 26.7,
      "ytdPct": 54.7,
      "driftFromSnapshotPct": 24.3,
      "impliedUpsideLivePct": 71.4,
      "digestSignal": "ALIGNED",
      "signalNote": "Live close A$1.33 tracks within +24.3% of A$1.07 model mark (+71.4% implied to target)."
    },
    {
      "ticker": "PYPL",
      "name": "PayPal Holdings Inc.",
      "currency": "$",
      "stance": "NEUTRAL",
      "snapshotPrice": 59.24,
      "snapshotPriceStr": "USD$59.24",
      "targetPrice": 82.0,
      "targetPriceStr": "USD$82.00",
      "latestDate": "2026-11-27",
      "latestClose": 58.63,
      "latestCloseStr": "$58.63",
      "change1dPct": 5.4,
      "change30dPct": 3.7,
      "ytdPct": 1.5,
      "driftFromSnapshotPct": -1.0,
      "impliedUpsideLivePct": 39.9,
      "digestSignal": "ALIGNED",
      "signalNote": "Live close $58.63 tracks within -1.0% of USD$59.24 model mark (+39.9% implied to target)."
    },
    {
      "ticker": "UBER",
      "name": "Uber Technologies Inc.",
      "currency": "$",
      "stance": "OVERWEIGHT",
      "snapshotPrice": 68.59,
      "snapshotPriceStr": "USD$68.59",
      "targetPrice": 105.0,
      "targetPriceStr": "USD$105.00",
      "latestDate": "2026-11-27",
      "latestClose": 67.28,
      "latestCloseStr": "$67.28",
      "change1dPct": 4.9,
      "change30dPct": 3.1,
      "ytdPct": -18.8,
      "driftFromSnapshotPct": -1.9,
      "impliedUpsideLivePct": 56.1,
      "digestSignal": "ALIGNED",
      "signalNote": "Live close $67.28 tracks within -1.9% of USD$68.59 model mark (+56.1% implied to target)."
    },
    {
      "ticker": "ADSK",
      "name": "Autodesk, Inc.",
      "currency": "$",
      "stance": "BUY / OVERWEIGHT",
      "snapshotPrice": 261.72,
      "snapshotPriceStr": "USD$261.72",
      "targetPrice": 285.0,
      "targetPriceStr": "USD$285.00",
      "latestDate": "2026-11-27",
      "latestClose": 247.6,
      "latestCloseStr": "$247.60",
      "change1dPct": 2.2,
      "change30dPct": 2.2,
      "ytdPct": -13.6,
      "driftFromSnapshotPct": -5.4,
      "impliedUpsideLivePct": 15.1,
      "digestSignal": "WATCH DRIFT",
      "signalNote": "Trading -5.4% below USD$261.72 model snapshot (+2.2% 30D); monitor relative to target USD$285.00."
    }
  ],
  "recentCommits": [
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
    },
    {
      "sha": "4023e52",
      "date": "2026-11-29",
      "message": "Add Muse Agent Layer, verified Impact KPIs, 6 agent case studies, and exportable PDF/PPTX deck",
      "repo": "calebli.com"
    },
    {
      "sha": "b6155b7",
      "date": "2026-11-28",
      "message": "Lead personal site with AI Ops framework, real token telemetry, and compact PR/KPI table",
      "repo": "calebli.com"
    }
  ]
};
