#!/usr/bin/env python3
"""
Deterministic zero-token Chief of Staff Live Daily Digest generator.
Probes live public portfolio endpoints, detects underwriting drift on public equities
(investing.calebli.com), checks OpenPHR sitemap/GA4 health, summarizes cross-portfolio KPIs,
and writes:
  - executive-ops/data/daily_digest.json
  - executive-ops/data/daily_digest.js
  - executive-ops/digest/index.html
"""

from __future__ import annotations

import html
import json
import os
import re
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from zoneinfo import ZoneInfo

    PT_TZ = ZoneInfo("America/Los_Angeles")
except Exception:
    PT_TZ = timezone(timedelta(hours=-8))

SCRIPT_DIR = Path(__file__).resolve().parent
EXEC_OPS_DIR = SCRIPT_DIR.parent
DATA_DIR = EXEC_OPS_DIR / "data"
DIGEST_DIR = EXEC_OPS_DIR / "digest"

DIGEST_JSON = DATA_DIR / "daily_digest.json"
DIGEST_JS = DATA_DIR / "daily_digest.js"
DIGEST_HTML = DIGEST_DIR / "index.html"
PUBLIC_OVERVIEW_JSON = DATA_DIR / "public_overview.json"
MUSE_LAYER_JSON = DATA_DIR / "muse_layer.json"

USER_AGENT = "CalebLi-CoS-Digest/1.0"
TICKER_ORDER = ["GRAB", "APX", "PYPL", "UBER", "ADSK"]

FALLBACK_DECKS = {
    "APX": {
        "name": "Appen Limited",
        "currency": "A$",
        "snapshotPriceStr": "A$1.07",
        "snapshotPrice": 1.07,
        "targetPriceStr": "A$2.28",
        "targetPrice": 2.28,
        "stance": "STRONG BUY / LONG",
    },
    "GRAB": {
        "name": "Grab Holdings Ltd.",
        "currency": "$",
        "snapshotPriceStr": "USD$3.41",
        "snapshotPrice": 3.41,
        "targetPriceStr": "USD$4.62",
        "targetPrice": 4.62,
        "stance": "OVERWEIGHT",
    },
    "PYPL": {
        "name": "PayPal Holdings Inc.",
        "currency": "$",
        "snapshotPriceStr": "USD$59.24",
        "snapshotPrice": 59.24,
        "targetPriceStr": "USD$82.00",
        "targetPrice": 82.00,
        "stance": "NEUTRAL",
    },
    "UBER": {
        "name": "Uber Technologies Inc.",
        "currency": "$",
        "snapshotPriceStr": "USD$68.59",
        "snapshotPrice": 68.59,
        "targetPriceStr": "USD$105.00",
        "targetPrice": 105.00,
        "stance": "OVERWEIGHT",
    },
    "ADSK": {
        "name": "Autodesk Inc.",
        "currency": "$",
        "snapshotPriceStr": "USD$261.72",
        "snapshotPrice": 261.72,
        "targetPriceStr": "USD$285.00",
        "targetPrice": 285.00,
        "stance": "BUY / OVERWEIGHT",
    },
}

FORBIDDEN_PATTERNS = [
    re.compile(r"family-finance", re.IGNORECASE),
    re.compile(r"\bOPS-\d{3}\b", re.IGNORECASE),
    re.compile(r"\bmgr-[a-z-]+", re.IGNORECASE),
    re.compile(r"\bsnapshot\.py\b", re.IGNORECASE),
    re.compile(r"\bops_cli\.py\b", re.IGNORECASE),
    re.compile(r"\btsc\s+--noEmit\b", re.IGNORECASE),
    re.compile(r"\bGenentech\b", re.IGNORECASE),
    re.compile(r"\bTopcon\b", re.IGNORECASE),
    re.compile(r"\bVSP\b", re.IGNORECASE),
    re.compile(r"9285257"),
    re.compile(r"\bChase\s+late\s+fee\b", re.IGNORECASE),
    re.compile(r"\bSinnie\b", re.IGNORECASE),
    re.compile(r"SECRET_BALANCE"),
    re.compile(r"2602253354"),
    re.compile(r"C:[\\/]+Users[\\/]", re.IGNORECASE),
    re.compile(r"G:[\\/]+My Drive", re.IGNORECASE),
    re.compile(r"H:[\\/]+My Drive", re.IGNORECASE),
    re.compile(r"x-access-token", re.IGNORECASE),
    re.compile(r"\bghp_[A-Za-z0-9_]+"),
]


def esc(val: object) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def http_get(url: str, extra_headers: dict[str, str] | None = None, timeout: int = 12) -> tuple[int, str, int, str]:
    headers = {"User-Agent": USER_AGENT, "Cache-Control": "no-cache"}
    if extra_headers:
        headers.update(extra_headers)
    last_err = ""
    for attempt in range(2):
        t0 = time.monotonic()
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                ms = int(round((time.monotonic() - t0) * 1000))
                raw = resp.read().decode("utf-8", errors="replace")
                return int(resp.status), raw, ms, ""
        except urllib.error.HTTPError as e:
            ms = int(round((time.monotonic() - t0) * 1000))
            last_err = f"HTTP {e.code}"
            if e.code < 500 or attempt == 1:
                return int(e.code), "", ms, last_err
        except Exception as e:
            ms = int(round((time.monotonic() - t0) * 1000))
            last_err = str(e)
        if attempt == 0:
            time.sleep(1.5)
    return 0, "", 0, last_err


def parse_js_object(js_text: str) -> dict:
    start = js_text.index("{")
    end = js_text.rindex("};") + 1
    return json.loads(js_text[start:end])


def extract_app_js_decks(app_text: str) -> dict[str, dict]:
    parsed: dict[str, dict] = {}
    decks_start = app_text.find("const companyDecks")
    sub = app_text[decks_start:] if decks_start != -1 else app_text

    for ticker, fb in FALLBACK_DECKS.items():
        info = dict(fb)
        key_pat = re.compile(rf'"{re.escape(ticker)}"\s*:\s*\{{([\s\S]{{0,1200}})')
        m = key_pat.search(sub)
        if m:
            block = m.group(1)
            for field, dest in [
                ("name", "name"),
                ("current_price", "snapshotPriceStr"),
                ("target_price", "targetPriceStr"),
                ("stance", "stance"),
            ]:
                fm = re.search(rf'\b{field}\s*:\s*"([^"]+)"', block)
                if fm:
                    info[dest] = fm.group(1).strip()

            pm = re.search(r"([0-9]+(?:\.[0-9]+)?)", info["snapshotPriceStr"])
            if pm:
                info["snapshotPrice"] = float(pm.group(1))
            tm = re.search(r"([0-9]+(?:\.[0-9]+)?)", info["targetPriceStr"])
            if tm:
                info["targetPrice"] = float(tm.group(1))
        parsed[ticker] = info
    return parsed


def sanitize_public_text(text: str) -> str:
    cleaned = re.sub(r"\s*\(?\bOPS-\d{3}\b\)?", "", text or "", flags=re.IGNORECASE)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned


def inspect_openphr_sitemap(sitemap_xml: str) -> tuple[int, str]:
    if not sitemap_xml:
        return 0, "unknown"
    try:
        root = ET.fromstring(sitemap_xml)
    except ET.ParseError:
        return len(re.findall(r"<url\b", sitemap_xml)), "unknown"
    urls = 0
    lastmods: list[str] = []
    for elem in root.iter():
        tag = elem.tag.split("}")[-1]
        if tag == "url":
            urls += 1
        elif tag == "lastmod" and elem.text:
            lastmods.append(elem.text.strip()[:10])
    latest = max(lastmods) if lastmods else "unknown"
    return urls, latest


def build_equity_watch(prices_data: dict, decks: dict[str, dict]) -> list[dict]:
    watch: list[dict] = []
    for ticker in TICKER_ORDER:
        if ticker not in prices_data:
            raise ValueError(f"Missing ticker {ticker} in factual_daily_prices.js")
        series = prices_data[ticker]
        dates: list[str] = series["dates"]
        closes: list[float] = [float(x) for x in series["prices"]]
        if len(dates) < 2 or len(closes) < 2:
            raise ValueError(f"Insufficient price history for {ticker}")

        latest_date = dates[-1]
        latest_close = round(closes[-1], 2)
        prior_close = closes[-2]
        idx_30d = max(0, len(closes) - 22)
        close_30d = closes[idx_30d]
        idx_ytd = next((i for i, d in enumerate(dates) if d.startswith("2026-")), 0)
        close_ytd = closes[idx_ytd]

        chg_1d = round((latest_close - prior_close) / prior_close * 100.0, 1)
        chg_30d = round((latest_close - close_30d) / close_30d * 100.0, 1)
        chg_ytd = round((latest_close - close_ytd) / close_ytd * 100.0, 1)

        deck = decks[ticker]
        snap_price = float(deck["snapshotPrice"])
        target_price = float(deck["targetPrice"])
        drift_pct = round((latest_close - snap_price) / snap_price * 100.0, 1)
        implied_upside_live = round((target_price - latest_close) / latest_close * 100.0, 1)

        stance_up = deck["stance"].upper()
        is_bullish = ("BUY" in stance_up) or ("OVERWEIGHT" in stance_up)

        if "UNDER REVIEW" in stance_up or stance_up.startswith("HOLD"):
            signal = "UNDER REVIEW"
        elif is_bullish and (drift_pct <= -10.0 or chg_ytd <= -25.0):
            signal = "THESIS REVIEW REQUIRED"
        elif drift_pct <= -5.0:
            signal = "WATCH DRIFT"
        else:
            signal = "ALIGNED"

        cur = deck["currency"]
        if ticker == "GRAB" and signal == "UNDER REVIEW":
            note = (
                f"Governed at {deck['stance']} ({deck['targetPriceStr']} PT): $2.85 stop-loss & Atome $1.49B BNPL "
                f"overhang reflected at {cur}{latest_close:.2f}; monitoring for NPL <2% & Q4 GAAP FCF conversion."
            )
        elif signal == "UNDER REVIEW":
            note = f"Governed at {deck['stance']} ({deck['targetPriceStr']} PT); monitoring recovery triggers before re-rating."
        elif ticker == "GRAB" and signal == "THESIS REVIEW REQUIRED":
            note = (
                f"Closed {cur}{latest_close:.2f} ({drift_pct:+.1f}% vs {cur}{snap_price:.2f} mark; "
                f"{chg_ytd:+.1f}% YTD): Q3 Adj. EBITDA beat ($237M) overshadowed by $1.49B Atome BNPL cash deal "
                "— review stance & stop-loss gate."
            )
        elif signal == "THESIS REVIEW REQUIRED":
            note = (
                f"Live close {cur}{latest_close:.2f} drifted {drift_pct:+.1f}% vs {deck['snapshotPriceStr']} model snapshot "
                f"({chg_ytd:+.1f}% YTD); review underwriting stance."
            )
        elif signal == "WATCH DRIFT":
            note = (
                f"Trading {drift_pct:+.1f}% below {deck['snapshotPriceStr']} model snapshot "
                f"({chg_30d:+.1f}% 30D); monitor relative to target {deck['targetPriceStr']}."
            )
        else:
            note = (
                f"Live close {cur}{latest_close:.2f} tracks within {drift_pct:+.1f}% of {deck['snapshotPriceStr']} model mark "
                f"({implied_upside_live:+.1f}% implied to target)."
            )

        watch.append(
            {
                "ticker": ticker,
                "name": deck["name"],
                "currency": cur,
                "stance": deck["stance"],
                "snapshotPrice": snap_price,
                "snapshotPriceStr": deck["snapshotPriceStr"],
                "targetPrice": target_price,
                "targetPriceStr": deck["targetPriceStr"],
                "latestDate": latest_date,
                "latestClose": latest_close,
                "latestCloseStr": f"{cur}{latest_close:.2f}",
                "change1dPct": chg_1d,
                "change30dPct": chg_30d,
                "ytdPct": chg_ytd,
                "driftFromSnapshotPct": drift_pct,
                "impliedUpsideLivePct": implied_upside_live,
                "digestSignal": signal,
                "signalNote": note,
            }
        )
    return watch


def fetch_recent_commits(overview: dict) -> list[dict]:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"

    status, body, _, _ = http_get(
        "https://api.github.com/repos/OpenPHRorg/Personal-Website/commits?per_page=4",
        extra_headers=headers,
        timeout=10,
    )
    if status == 200 and body:
        try:
            raw_commits = json.loads(body)
            out: list[dict] = []
            for item in raw_commits[:4]:
                sha = str(item.get("sha") or "")[:7]
                commit = item.get("commit") or {}
                msg = str(commit.get("message") or "").splitlines()[0]
                msg = sanitize_public_text(msg)[:110]
                author_date = str((commit.get("author") or {}).get("date") or "")[:10]
                if sha and msg:
                    out.append({"sha": sha, "date": author_date, "message": msg, "repo": "calebli.com"})
            if out:
                return out
        except Exception:
            pass

    fallback_date = str(overview.get("exportedAt") or "")[:10] or "2026-11-29"
    return [
        {
            "sha": "live",
            "date": fallback_date,
            "message": "Public portfolio showcase & automated verification pipeline active",
            "repo": "calebli.com",
        }
    ]


def assert_clean_public_text(label: str, text: str) -> None:
    for pat in FORBIDDEN_PATTERNS:
        m = pat.search(text)
        if m:
            raise AssertionError(f"Privacy/lint violation ({pat.pattern}) matched '{m.group(0)}' in {label}")


def render_digest_html(digest: dict) -> str:
    alerts_html = "\n".join(
        render_alert_card(a) for a in digest["actionAlerts"]
    )
    domains_rows = "\n".join(
        f"""            <tr class="hover:bg-slate-50/70 transition-colors">
              <td class="py-3.5 px-5 font-medium text-slate-900">
                <div>{esc(d["name"])}</div>
                <a href="{esc(d["url"])}" target="_blank" rel="noopener noreferrer" class="text-xs text-blue-600 hover:underline">{esc(d["url"].replace("https://", ""))} &rarr;</a>
              </td>
              <td class="py-3.5 px-4 whitespace-nowrap tnum">
                <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold {'bg-emerald-50 text-emerald-700 border border-emerald-200' if d['ok'] else 'bg-rose-50 text-rose-700 border border-rose-200'}">
                  <span class="w-1.5 h-1.5 rounded-full {'bg-emerald-600' if d['ok'] else 'bg-rose-600'}"></span>
                  HTTP {d['statusHttp']}
                </span>
              </td>
              <td class="py-3.5 px-4 whitespace-nowrap font-mono text-xs text-slate-600 tnum">{d['latencyMs']} ms</td>
              <td class="py-3.5 px-5 text-xs text-slate-600">{esc(d["detail"])}</td>
            </tr>"""
        for d in digest["domainChecks"]
    )

    equity_rows = "\n".join(
        render_equity_row(eq) for eq in digest["equityWatch"]
    )

    commits_html = "\n".join(
        f"""          <li class="flex items-start justify-between gap-3 py-2.5 border-b border-slate-100 last:border-b-0 text-xs">
            <div>
              <span class="font-mono font-semibold text-blue-700 mr-2">{esc(c["sha"])}</span>
              <span class="text-slate-700">{esc(c["message"])}</span>
            </div>
            <span class="font-mono text-slate-400 whitespace-nowrap tnum">{esc(c["date"])}</span>
          </li>"""
        for c in digest["recentCommits"]
    )

    k = digest["summaryKpis"]
    badge_text = f"Updated Daily • {digest['digestDatePt']}"

    return f"""<!DOCTYPE html>
<html lang="en" class="scroll-smooth scroll-pt-24">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Chief of Staff Live Daily Digest | Caleb Li AI Ops</title>
  <meta name="description" content="Automated daily Tier 0/1 executive digest monitoring live portfolio properties, OpenPHR sitemap health, and equity underwriting drift." />
  <meta name="theme-color" content="#ffffff" />
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><rect width='100' height='100' rx='20' fill='%230f172a'/><text x='50' y='65' font-family='serif' font-size='45' font-weight='bold' fill='white' text-anchor='middle'>CL<tspan fill='%232563eb'>.</tspan></text></svg>" />
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Playfair+Display:ital,wght@0,600;0,700;1,600&display=swap" rel="stylesheet" />
  <script>
    tailwind.config = {{
      theme: {{
        extend: {{
          fontFamily: {{
            sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
            serif: ['Playfair Display', 'Georgia', 'serif'],
          }}
        }}
      }}
    }};
  </script>
  <style>
    body {{
      background-color: #ffffff;
      color: #334155;
      line-height: 1.7;
      -webkit-font-smoothing: antialiased;
    }}
    .tnum {{
      font-variant-numeric: tabular-nums;
    }}
    .glass-card {{
      background: #ffffff;
      border: 1px solid #e2e8f0;
      border-radius: 1rem;
    }}
  </style>
</head>
<body class="antialiased relative overflow-x-hidden">
  <header class="fixed w-full top-0 z-50 bg-white/95 backdrop-blur-md border-b border-slate-200/80">
    <nav class="container mx-auto px-6 py-4 flex justify-between items-center max-w-6xl">
      <div class="flex items-center gap-2.5 text-sm">
        <a href="../../" class="font-serif text-xl font-bold text-slate-900 tracking-wide">CL<span class="text-blue-600">.</span></a>
        <span class="text-slate-300">/</span>
        <a href="../" class="text-xs font-semibold uppercase tracking-widest text-slate-500 hover:text-slate-900">AI Ops</a>
        <span class="text-slate-300">/</span>
        <span class="text-xs font-semibold uppercase tracking-widest text-blue-700">Chief of Staff Daily Digest</span>
      </div>
      <div class="flex items-center gap-2.5">
        <a href="../../#cos-daily-digest" class="px-3.5 py-1.5 text-xs font-semibold text-slate-700 bg-white border border-slate-200 rounded-full hover:border-slate-300 hover:text-slate-900 transition-all">&larr; Front Page</a>
        <a href="../" class="hidden sm:inline-flex px-3.5 py-1.5 text-xs font-semibold text-slate-600 bg-slate-50 border border-slate-200 rounded-full hover:border-slate-300 hover:text-slate-900 transition-all">AI Ops Hub</a>
        <a href="../deck/" class="hidden sm:inline-flex px-3.5 py-1.5 text-xs font-semibold text-white bg-slate-900 rounded-full hover:bg-slate-800 transition-all">8-Slide Deck</a>
      </div>
    </nav>
  </header>

  <main class="container mx-auto px-6 md:px-10 pt-28 pb-20 max-w-6xl space-y-10">
    <!-- Hero -->
    <section class="pb-8 border-b border-slate-200">
      <div class="flex flex-wrap items-center gap-2.5 mb-4">
        <span id="digest-updated-pill" class="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
          <span class="relative flex h-2 w-2">
            <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
            <span class="relative inline-flex rounded-full h-2 w-2 bg-emerald-600"></span>
          </span>
          {esc(badge_text)}
        </span>
        <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">Tier 0 &bull; $0 LLM Token Preflight</span>
        <span id="digest-systems-pill" class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200 tnum">{k["domainsOk"]}/{k["domainsTotal"]} Live Systems HTTP 200</span>
      </div>
      <h1 class="text-3xl md:text-5xl font-serif font-bold text-slate-900 tracking-tight mb-3">Chief of Staff Live Daily Digest</h1>
      <p class="text-base md:text-lg text-slate-600 max-w-3xl">
        Automated daily verification sweep across all public properties, Search Console sitemap health, and equity model drift vs. live market closes (<span id="digest-utc-stamp" class="font-mono text-sm text-slate-500">{esc(digest["generatedAtUtc"])}</span>).
      </p>

      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4 mt-7 tnum">
        <div class="glass-card p-4">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Live Domains</p>
          <p id="kpi-domains" class="text-2xl font-serif font-bold text-slate-900 mt-1">{k["domainsOk"]}/{k["domainsTotal"]} Healthy</p>
          <p class="text-xs text-slate-500 mt-0.5">Direct HTTPS 200 probes</p>
        </div>
        <div class="glass-card p-4">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">OpenPHR Sitemap</p>
          <p id="kpi-sitemap" class="text-2xl font-serif font-bold text-slate-900 mt-1">{k["openphrSitemapUrls"]} URLs</p>
          <p id="kpi-sitemap-sub" class="text-xs text-slate-500 mt-0.5">Latest lastmod {esc(k["openphrLatestLastmod"])}</p>
        </div>
        <div class="glass-card p-4">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Equity Thesis Flags</p>
          <p id="kpi-equity-flags" class="text-2xl font-serif font-bold {'text-rose-700' if k['thesisReviewCount'] > 0 else ('text-amber-700' if k.get('underReviewCount', 0) > 0 else 'text-slate-900')} mt-1">{f"{k['thesisReviewCount']} Review Req." if k['thesisReviewCount'] > 0 else (f"{k.get('underReviewCount', 0)} Under Review" if k.get('underReviewCount', 0) > 0 else "0 Flags")}</p>
          <p id="kpi-equity-sub" class="text-xs text-slate-500 mt-0.5">Out of {k["equitiesTracked"]} covered stocks</p>
        </div>
        <div class="glass-card p-4">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Cadence &amp; Tokens</p>
          <p id="kpi-cadence" class="text-2xl font-serif font-bold text-slate-900 mt-1">Daily 05:15 PT</p>
          <p class="text-xs text-slate-500 mt-0.5">GitHub Actions &bull; {k["liveAgentsCount"]} live agents</p>
        </div>
      </div>
    </section>

    <!-- 1. Priority Triage & Governance Alerts -->
    <section id="digest-alerts" class="space-y-4">
      <div class="flex items-center gap-4">
        <h2 class="text-2xl font-serif font-semibold text-slate-900">1. Priority Triage &amp; Governance Alerts</h2>
        <div class="h-px bg-gradient-to-r from-slate-200 to-transparent flex-grow"></div>
      </div>
      <div id="digest-alerts-list" class="grid grid-cols-1 md:grid-cols-2 gap-4">
{alerts_html}
      </div>
    </section>

    <!-- 2. Equity Underwriting vs Live Market Drift -->
    <section id="digest-equities" class="glass-card overflow-hidden border-t-4 border-t-rose-500">
      <div class="px-6 py-5 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-2">
        <div>
          <span class="text-[11px] font-semibold uppercase tracking-widest text-rose-700">AI Investing Drift Monitor &bull; investing.calebli.com</span>
          <h2 class="text-2xl font-serif font-semibold text-slate-900 mt-0.5">2. Public Equities: Live Market Close vs. Model Underwriting</h2>
          <p class="text-xs text-slate-500 mt-1">Compares daily closing prices from factual_daily_prices.js against static stance marks in app.js to catch stale ratings early.</p>
        </div>
        <span class="text-xs font-medium text-slate-500 tnum">Prices as of {esc(k["latestEquityDate"])}</span>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[780px]">
          <thead>
            <tr class="border-b border-slate-200 bg-white text-[11px] uppercase tracking-wider text-slate-500 font-semibold">
              <th class="py-3 px-5">Ticker &amp; Company</th>
              <th class="py-3 px-4">App Stance</th>
              <th class="py-3 px-4">Snapshot &rarr; Live Close</th>
              <th class="py-3 px-4">1D / 30D / YTD</th>
              <th class="py-3 px-4">Model Target</th>
              <th class="py-3 px-5">Chief of Staff Signal &amp; Drivers</th>
            </tr>
          </thead>
          <tbody id="digest-equities-tbody" class="divide-y divide-slate-100 text-xs">
{equity_rows}
          </tbody>
        </table>
      </div>
    </section>

    <!-- 3. Live Domain & Sitemap Health -->
    <section id="digest-domains" class="glass-card overflow-hidden border-t-4 border-t-emerald-600">
      <div class="px-6 py-5 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-2">
        <div>
          <span class="text-[11px] font-semibold uppercase tracking-widest text-emerald-700">Live Web Verification</span>
          <h2 class="text-2xl font-serif font-semibold text-slate-900 mt-0.5">3. Live Domain, Latency &amp; Sitemap Health</h2>
        </div>
        <span class="text-xs font-medium text-slate-500">Checked directly against production URLs</span>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse min-w-[680px]">
          <thead>
            <tr class="border-b border-slate-200 bg-white text-[11px] uppercase tracking-wider text-slate-500 font-semibold">
              <th class="py-3 px-5">Public Property</th>
              <th class="py-3 px-4">Status</th>
              <th class="py-3 px-4">Latency</th>
              <th class="py-3 px-5">Live Inspection Detail</th>
            </tr>
          </thead>
          <tbody id="digest-domains-tbody" class="divide-y divide-slate-100 text-xs">
{domains_rows}
          </tbody>
        </table>
      </div>
    </section>

    <!-- 4. Portfolio Telemetry & Recent Public Commits -->
    <section id="digest-pulse" class="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <div class="glass-card p-6 lg:col-span-5 space-y-3">
        <span class="text-[11px] font-semibold uppercase tracking-widest text-blue-600">Cross-Portfolio Telemetry</span>
        <h2 class="text-xl font-serif font-semibold text-slate-900">4. AI Ops Footprint</h2>
        <div class="grid grid-cols-2 gap-3 tnum">
          <div class="bg-slate-50 border border-slate-200/80 rounded-xl p-3">
            <p class="text-[11px] text-slate-400 uppercase font-semibold">Total Commits</p>
            <p id="pulse-commits" class="text-lg font-bold text-slate-900">{k["totalCommits"]:,}</p>
            <p id="pulse-commits-30d" class="text-[11px] text-emerald-700">+{k["commits30d"]} (30d)</p>
          </div>
          <div class="bg-slate-50 border border-slate-200/80 rounded-xl p-3">
            <p class="text-[11px] text-slate-400 uppercase font-semibold">Prompt Cache Hit</p>
            <p id="pulse-cache-hit" class="text-lg font-bold text-slate-900">{k["cacheHitPct"]}%</p>
            <p class="text-[11px] text-slate-500">{k["totalTokensFormatted"]} tokens</p>
          </div>
        </div>
        <p class="text-xs text-slate-500 leading-relaxed pt-2 border-t border-slate-100">
          Scheduled daily via GitHub Actions (<code class="font-mono text-[11px] bg-slate-100 px-1.5 py-0.5 rounded">13:15 UTC</code> / <code class="font-mono text-[11px] bg-slate-100 px-1.5 py-0.5 rounded">05:15 PST</code>). Private domains and confidential advisory details are strictly excluded.
        </p>
      </div>

      <div class="glass-card p-6 lg:col-span-7">
        <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
          <h3 class="text-lg font-serif font-semibold text-slate-900">Recent Platform Deployments (Public)</h3>
          <span class="text-xs text-slate-400">OpenPHRorg/Personal-Website</span>
        </div>
        <ul id="digest-commits-list">
{commits_html}
        </ul>
      </div>
    </section>
  </main>

  <footer class="border-t border-slate-200 py-8 bg-slate-50/50">
    <div class="container mx-auto px-6 max-w-6xl flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500">
      <p>&copy; <span id="currentYear"></span> Caleb Li &bull; Chief of Staff Live Daily Digest</p>
      <p class="text-slate-400">Zero-token automated preflight &bull; Privacy firewall enforced</p>
    </div>
  </footer>

  <script src="../data/daily_digest.js"></script>
  <script>
    document.getElementById('currentYear').textContent = new Date().getFullYear();

    (function () {{
      function escJs(v) {{
        return String(v == null ? '' : v)
          .replace(/&/g, '&amp;')
          .replace(/</g, '&lt;')
          .replace(/>/g, '&gt;')
          .replace(/"/g, '&quot;')
          .replace(/'/g, '&#39;');
      }}

      function applyDigest(d) {{
        if (!d || typeof d !== 'object') return;
        const k = d.summaryKpis || {{}};
        const set = (id, val) => {{
          const el = document.getElementById(id);
          if (el && val != null) el.textContent = val;
        }};
        if (d.digestDatePt) set('digest-updated-pill', 'Updated Daily \\u2022 ' + d.digestDatePt);
        if (d.generatedAtUtc) set('digest-utc-stamp', d.generatedAtUtc);
        if (k.domainsOk != null && k.domainsTotal != null) {{
          set('digest-systems-pill', k.domainsOk + '/' + k.domainsTotal + ' Live Systems HTTP 200');
          set('kpi-domains', k.domainsOk + '/' + k.domainsTotal + ' Healthy');
        }}
        if (k.openphrSitemapUrls != null) set('kpi-sitemap', k.openphrSitemapUrls + ' URLs');
        if (k.openphrLatestLastmod) set('kpi-sitemap-sub', 'Latest lastmod ' + k.openphrLatestLastmod);
        if (k.thesisReviewCount != null) {{
          const ur = Number(k.underReviewCount || 0);
          const lbl = Number(k.thesisReviewCount) > 0
            ? k.thesisReviewCount + ' Review Req.'
            : (ur > 0 ? ur + ' Under Review' : '0 Flags');
          set('kpi-equity-flags', lbl);
        }}
        if (k.equitiesTracked != null) set('kpi-equity-sub', 'Out of ' + k.equitiesTracked + ' covered stocks');
        if (k.totalCommits != null) set('pulse-commits', Number(k.totalCommits).toLocaleString('en-US'));
        if (k.commits30d != null) set('pulse-commits-30d', '+' + k.commits30d + ' (30d)');
        if (k.cacheHitPct != null) set('pulse-cache-hit', k.cacheHitPct + '%');
      }}

      if (window.COS_DAILY_DIGEST) applyDigest(window.COS_DAILY_DIGEST);
      if (window.location.protocol === 'http:' || window.location.protocol === 'https:') {{
        fetch('../data/daily_digest.json', {{ cache: 'no-store' }})
          .then((r) => (r.ok ? r.json() : null))
          .then((d) => {{ if (d) applyDigest(d); }})
          .catch(() => {{}});
      }}
    }})();
  </script>
</body>
</html>
"""


def render_alert_card(alert: dict) -> str:
    sev = alert["severity"]
    if sev == "HIGH":
        border = "border-l-4 border-l-rose-500"
        pill = "bg-rose-50 text-rose-700 border-rose-200"
    elif sev == "MEDIUM":
        border = "border-l-4 border-l-amber-500"
        pill = "bg-amber-50 text-amber-800 border-amber-200"
    else:
        border = "border-l-4 border-l-blue-500"
        pill = "bg-blue-50 text-blue-700 border-blue-200"
    return (
        f'      <div class="glass-card p-5 {border}">\n'
        f'        <div class="flex flex-wrap items-center justify-between gap-2 mb-2">\n'
        f'          <span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold border {pill}">{esc(sev)}</span>\n'
        f'          <span class="text-xs font-medium text-slate-400">{esc(alert["area"])}</span>\n'
        f'        </div>\n'
        f'        <h3 class="text-sm font-semibold text-slate-900 mb-1.5">{esc(alert["title"])}</h3>\n'
        f'        <p class="text-xs text-slate-600 leading-relaxed">{esc(alert["detail"])}</p>\n'
        f'      </div>'
    )


def render_equity_row(eq: dict) -> str:
    sig = eq["digestSignal"]
    if sig == "THESIS REVIEW REQUIRED":
        sig_cls = "bg-rose-50 text-rose-700 border-rose-200"
    elif sig in {"WATCH DRIFT", "UNDER REVIEW"}:
        sig_cls = "bg-amber-50 text-amber-800 border-amber-200"
    else:
        sig_cls = "bg-emerald-50 text-emerald-700 border-emerald-200"

    drift_cls = "text-rose-700 font-semibold" if eq["driftFromSnapshotPct"] <= -10 else (
        "text-amber-700 font-medium" if eq["driftFromSnapshotPct"] < 0 else "text-emerald-700 font-medium"
    )
    ytd_cls = "text-rose-700" if eq["ytdPct"] <= -20 else ("text-emerald-700" if eq["ytdPct"] >= 0 else "text-slate-600")

    return f"""            <tr class="hover:bg-slate-50/70 transition-colors align-top">
              <td class="py-3.5 px-5">
                <div class="font-bold text-slate-900">{esc(eq["ticker"])}</div>
                <div class="text-[11px] text-slate-500">{esc(eq["name"])}</div>
              </td>
              <td class="py-3.5 px-4 whitespace-nowrap">
                <span class="inline-flex px-2 py-0.5 rounded-md text-[11px] font-semibold bg-slate-100 text-slate-800 border border-slate-200">{esc(eq["stance"])}</span>
              </td>
              <td class="py-3.5 px-4 whitespace-nowrap tnum">
                <div class="font-semibold text-slate-900">{esc(eq["snapshotPriceStr"])} &rarr; {esc(eq["latestCloseStr"])}</div>
                <div class="text-[11px] {drift_cls}">{eq["driftFromSnapshotPct"]:+.1f}% drift ({esc(eq["latestDate"])})</div>
              </td>
              <td class="py-3.5 px-4 whitespace-nowrap tnum">
                <div>1D: <span class="font-medium">{eq["change1dPct"]:+.1f}%</span></div>
                <div>30D: <span class="font-medium">{eq["change30dPct"]:+.1f}%</span></div>
                <div class="{ytd_cls} font-semibold">YTD: {eq["ytdPct"]:+.1f}%</div>
              </td>
              <td class="py-3.5 px-4 whitespace-nowrap tnum">
                <div class="font-semibold text-slate-900">{esc(eq["targetPriceStr"])}</div>
                <div class="text-[11px] text-slate-500">{eq["impliedUpsideLivePct"]:+.1f}% live upside</div>
              </td>
              <td class="py-3.5 px-5 max-w-md">
                <span class="inline-flex px-2.5 py-0.5 rounded-full text-[11px] font-bold border mb-1.5 {sig_cls}">{esc(sig)}</span>
                <p class="text-[11px] text-slate-600 leading-relaxed">{esc(eq["signalNote"])}</p>
              </td>
            </tr>"""


def main() -> None:
    now_utc = datetime.now(timezone.utc)
    now_pt = now_utc.astimezone(PT_TZ)
    digest_date_pt = now_pt.strftime("%b %d, %Y").replace(" 0", " ")
    generated_at_utc = now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")

    overview = json.loads(PUBLIC_OVERVIEW_JSON.read_text(encoding="utf-8"))
    muse = json.loads(MUSE_LAYER_JSON.read_text(encoding="utf-8"))

    # 1. Probe live public properties
    domain_checks: list[dict] = []

    st_oph, body_oph, ms_oph, err_oph = http_get("https://openphr.org/")
    st_sm, xml_sm, _, _ = http_get("https://openphr.org/sitemap.xml")
    sm_count, sm_lastmod = inspect_openphr_sitemap(xml_sm if st_sm == 200 else "")
    ga4_ok = bool(re.search(r"G-[A-Z0-9]{6,}", body_oph)) if body_oph else False
    domain_checks.append(
        {
            "id": "openphr",
            "name": "OpenPHR & CareHub",
            "url": "https://openphr.org",
            "statusHttp": st_oph,
            "ok": st_oph == 200,
            "latencyMs": ms_oph,
            "detail": (
                f"Sitemap {sm_count} URLs • latest lastmod {sm_lastmod} • GA4 {'active' if ga4_ok else 'missing'}"
                if st_oph == 200
                else f"Probe failed: {err_oph}"
            ),
        }
    )

    st_inv, _, ms_inv, err_inv = http_get("https://investing.calebli.com/")
    st_px, prices_js, _, err_px = http_get("https://investing.calebli.com/data/factual_daily_prices.js")
    st_app, app_js, _, err_app = http_get("https://investing.calebli.com/app.js")
    st_aud, audit_raw, _, _ = http_get("https://investing.calebli.com/data/weekly_underwriting_audit.json")
    if st_px != 200 or st_app != 200:
        raise RuntimeError(f"Failed fetching investing data: prices={st_px} ({err_px}), app={st_app} ({err_app})")

    weekly_sync_note = "Weekly Sat sync active"
    if st_aud == 200 and audit_raw:
        try:
            audit_json = json.loads(audit_raw)
            if audit_json.get("latestMarketDate"):
                weekly_sync_note = f"Weekly Sat sync active (audit {audit_json['latestMarketDate']})"
        except Exception:
            pass

    prices_data = parse_js_object(prices_js)
    decks = extract_app_js_decks(app_js)
    equity_watch = build_equity_watch(prices_data, decks)
    latest_equity_date = max(e["latestDate"] for e in equity_watch)

    domain_checks.append(
        {
            "id": "public-investing",
            "name": "AI Investing Terminal",
            "url": "https://investing.calebli.com",
            "statusHttp": st_inv,
            "ok": st_inv == 200,
            "latencyMs": ms_inv,
            "detail": f"{len(equity_watch)} covered equities • live closes through {latest_equity_date} • {weekly_sync_note}",
        }
    )

    st_vc, _, ms_vc, err_vc = http_get("https://vc.calebli.com/")
    domain_checks.append(
        {
            "id": "venture-capital",
            "name": "VC Intelligence",
            "url": "https://vc.calebli.com",
            "statusHttp": st_vc,
            "ok": st_vc == 200,
            "latencyMs": ms_vc,
            "detail": "Quarterly SEC N-PORT mark analytics live" if st_vc == 200 else f"Probe failed: {err_vc}",
        }
    )

    st_civ, _, ms_civ, err_civ = http_get("https://calebli.com/bay-area-property-tax/")
    domain_checks.append(
        {
            "id": "civic-tools",
            "name": "Bay Area Property Tax & Business Audit",
            "url": "https://calebli.com/bay-area-property-tax/",
            "statusHttp": st_civ,
            "ok": st_civ == 200,
            "latencyMs": ms_civ,
            "detail": "267 Bay Area ZCTAs (9 counties) Census audit live" if st_civ == 200 else f"Probe failed: {err_civ}",
        }
    )

    st_root, _, ms_root, err_root = http_get("https://calebli.com/")
    st_ops, _, ms_ops, err_ops = http_get("https://calebli.com/executive-ops/")
    both_ok = (st_root == 200) and (st_ops == 200)
    domain_checks.append(
        {
            "id": "personal-website",
            "name": "Personal Website & AI Ops Hub",
            "url": "https://calebli.com/executive-ops/",
            "statusHttp": st_ops if not both_ok and st_ops != 200 else st_root,
            "ok": both_ok,
            "latencyMs": ms_root + ms_ops,
            "detail": (
                f"Root homepage + AI Ops hub HTTP 200 • {len(muse['agents'])} live agents published"
                if both_ok
                else f"Probe issue: root={st_root} ({err_root}), ops={st_ops} ({err_ops})"
            ),
        }
    )

    # 2. Action Alerts
    action_alerts: list[dict] = []
    for d in domain_checks:
        if not d["ok"]:
            action_alerts.append(
                {
                    "severity": "HIGH",
                    "area": d["name"],
                    "title": f"Endpoint Degradation: HTTP {d['statusHttp']}",
                    "detail": f"Live daily check on {d['url']} returned status {d['statusHttp']} ({d['detail']}).",
                }
            )

    review_equities = [e for e in equity_watch if e["digestSignal"] == "THESIS REVIEW REQUIRED"]
    under_review_equities = [e for e in equity_watch if e["digestSignal"] == "UNDER REVIEW"]
    watch_equities = [e for e in equity_watch if e["digestSignal"] == "WATCH DRIFT"]

    for eq in review_equities:
        if eq["ticker"] == "GRAB":
            action_alerts.append(
                {
                    "severity": "HIGH",
                    "area": "AI Investing (GRAB)",
                    "title": "GRAB Underwriting Drift Alert — THESIS REVIEW REQUIRED",
                    "detail": eq["signalNote"],
                }
            )
        else:
            action_alerts.append(
                {
                    "severity": "HIGH",
                    "area": f"AI Investing ({eq['ticker']})",
                    "title": f"{eq['ticker']} Underwriting Drift Alert — THESIS REVIEW REQUIRED",
                    "detail": eq["signalNote"],
                }
            )

    for eq in under_review_equities:
        action_alerts.append(
            {
                "severity": "MEDIUM",
                "area": f"AI Investing ({eq['ticker']})",
                "title": f"{eq['ticker']} Governed at {eq['stance']} ({eq['targetPriceStr']} PT)",
                "detail": eq["signalNote"],
            }
        )

    for eq in watch_equities:
        action_alerts.append(
            {
                "severity": "MEDIUM",
                "area": f"AI Investing ({eq['ticker']})",
                "title": f"{eq['ticker']} Snapshot Watch — {eq['driftFromSnapshotPct']:+.1f}% vs Model",
                "detail": eq["signalNote"],
            }
        )

    action_alerts.append(
        {
            "severity": "MEDIUM" if (not ga4_ok or sm_count > 150) else "INFO",
            "area": "OpenPHR & CareHub",
            "title": f"Live Sitemap {sm_count} URLs (lastmod {sm_lastmod}) & Weekly Growth Target",
            "detail": (
                f"openphr.org HTTP {st_oph} with GA4={'active' if ga4_ok else 'missing'}. "
                "Track Search Console indexation lift from 135 -> 148 pages and weekly engaged sessions from 11-15/wk toward 20/wk by end of Dec 2026."
            ),
        }
    )

    action_alerts.append(
        {
            "severity": "INFO",
            "area": "VC Intelligence",
            "title": "SEC N-PORT Pipeline & Working-Tree Hygiene",
            "detail": f"vc.calebli.com HTTP {st_vc}; keep quarterly N-PORT ingestion deterministic and reconcile local working-tree diff before next mark refresh.",
        }
    )

    recent_commits = fetch_recent_commits(overview)
    tok = overview.get("tokenTelemetry") or {}
    eng = overview.get("engineeringTotals") or {}
    tot_tokens = float(tok.get("totalTokens") or 0)
    tot_fmt = f"{tot_tokens / 1e6:.1f}M" if tot_tokens >= 1e6 else str(int(tot_tokens))

    domains_ok = sum(1 for d in domain_checks if d["ok"])
    digest = {
        "generatedAtUtc": generated_at_utc,
        "digestDatePt": digest_date_pt,
        "scheduleNote": "Automated daily 13:15 UTC (05:15 PST) via GitHub Actions • $0 LLM preflight",
        "summaryKpis": {
            "domainsOk": domains_ok,
            "domainsTotal": len(domain_checks),
            "openphrSitemapUrls": sm_count,
            "openphrLatestLastmod": sm_lastmod,
            "openphrGa4Active": ga4_ok,
            "equitiesTracked": len(equity_watch),
            "thesisReviewCount": len(review_equities),
            "underReviewCount": len(under_review_equities),
            "watchDriftCount": len(watch_equities),
            "latestEquityDate": latest_equity_date,
            "liveAgentsCount": sum(1 for a in muse.get("agents", []) if a.get("live") is True),
            "totalCommits": int(eng.get("totalCommits") or 0),
            "commits30d": int(eng.get("commits30d") or 0),
            "cacheHitPct": float(tok.get("cacheHitPct") or 0),
            "totalTokensFormatted": tot_fmt,
        },
        "actionAlerts": action_alerts,
        "domainChecks": domain_checks,
        "equityWatch": equity_watch,
        "recentCommits": recent_commits,
    }

    json_str = json.dumps(digest, indent=2, ensure_ascii=False)
    js_str = "window.COS_DAILY_DIGEST = " + json_str + ";\n"
    html_str = render_digest_html(digest)

    assert_clean_public_text("daily_digest.json", json_str)
    assert_clean_public_text("daily_digest.js", js_str)
    assert_clean_public_text("digest/index.html", html_str)

    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    DIGEST_JSON.write_text(json_str + "\n", encoding="utf-8")
    DIGEST_JS.write_text(js_str, encoding="utf-8")
    DIGEST_HTML.write_text(html_str, encoding="utf-8")

    grab = next(e for e in equity_watch if e["ticker"] == "GRAB")
    print(
        f"GENERATED COS DAILY DIGEST ({digest_date_pt}): "
        f"{domains_ok}/{len(domain_checks)} domains HTTP 200 | "
        f"OpenPHR sitemap={sm_count} URLs (lastmod {sm_lastmod}) | "
        f"GRAB={grab['latestCloseStr']} ({grab['driftFromSnapshotPct']:+.1f}% vs {grab['snapshotPriceStr']}, {grab['digestSignal']}) | "
        f"0 privacy leaks"
    )


if __name__ == "__main__":
    main()
