#!/usr/bin/env python3
"""
Deterministic zero-token Chief of Staff Live Daily Digest generator.
Probes live public portfolio endpoints, detects underwriting drift on public equities
(investing.calebli.com), checks OpenPHR sitemap/GA4 health, summarizes cross-portfolio KPIs,
encrypts the payload with X25519 + ChaCha20-HMAC-SHA256 (wrapped under the AI Ops passcode
in digest_key_wrap.json so GitHub Actions requires zero secrets), and writes:
  - executive-ops/data/protected_digest.json
  - executive-ops/data/protected_digest.js
  - executive-ops/digest/index.html
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import hmac
import html
import json
import os
import re
import struct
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

KEY_WRAP_JSON = DATA_DIR / "digest_key_wrap.json"
PROTECTED_DIGEST_JSON = DATA_DIR / "protected_digest.json"
PROTECTED_DIGEST_JS = DATA_DIR / "protected_digest.js"
DIGEST_HTML = DIGEST_DIR / "index.html"
LEGACY_DIGEST_JSON = DATA_DIR / "daily_digest.json"
LEGACY_DIGEST_JS = DATA_DIR / "daily_digest.js"
PUBLIC_OVERVIEW_JSON = DATA_DIR / "public_overview.json"
MUSE_LAYER_JSON = DATA_DIR / "muse_layer.json"

USER_AGENT = "CalebLi-CoS-Digest/1.0"
TICKER_ORDER = ["GRAB", "APX", "PYPL", "UBER", "ADSK"]

X25519_P = (1 << 255) - 19
X25519_A24 = 121665
X25519_BASEPOINT = (9).to_bytes(32, "little")
ENC_INFO = b"cos-digest-enc-v1\x01"
MAC_INFO = b"cos-digest-mac-v1\x02"
PBKDF2_ITERATIONS = 210000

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
    re.compile(r"C:[\\/]+Users[\\/]", re.IGNORECASE),
    re.compile(r"G:[\\/]+My Drive", re.IGNORECASE),
    re.compile(r"H:[\\/]+My Drive", re.IGNORECASE),
    re.compile(r"x-access-token", re.IGNORECASE),
    re.compile(r"\bghp_[A-Za-z0-9_]+"),
]


def esc(val: object) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _rotl32(v: int, n: int) -> int:
    return ((v << n) | (v >> (32 - n))) & 0xFFFFFFFF


def _qr(st: list[int], a: int, b: int, c: int, d: int) -> None:
    st[a] = (st[a] + st[b]) & 0xFFFFFFFF
    st[d] = _rotl32(st[d] ^ st[a], 16)
    st[c] = (st[c] + st[d]) & 0xFFFFFFFF
    st[b] = _rotl32(st[b] ^ st[c], 12)
    st[a] = (st[a] + st[b]) & 0xFFFFFFFF
    st[d] = _rotl32(st[d] ^ st[a], 8)
    st[c] = (st[c] + st[d]) & 0xFFFFFFFF
    st[b] = _rotl32(st[b] ^ st[c], 7)


def chacha20_block(key: bytes, counter: int, nonce: bytes) -> bytes:
    if len(key) != 32 or len(nonce) != 12:
        raise ValueError("ChaCha20 requires 32-byte key and 12-byte nonce")
    kw = struct.unpack("<8I", key)
    nw = struct.unpack("<3I", nonce)
    init = [
        0x61707865,
        0x3320646E,
        0x79622D32,
        0x6B206574,
        *kw,
        counter & 0xFFFFFFFF,
        *nw,
    ]
    st = list(init)
    for _ in range(10):
        _qr(st, 0, 4, 8, 12)
        _qr(st, 1, 5, 9, 13)
        _qr(st, 2, 6, 10, 14)
        _qr(st, 3, 7, 11, 15)
        _qr(st, 0, 5, 10, 15)
        _qr(st, 1, 6, 11, 12)
        _qr(st, 2, 7, 8, 13)
        _qr(st, 3, 4, 9, 14)
    out = [(st[i] + init[i]) & 0xFFFFFFFF for i in range(16)]
    return struct.pack("<16I", *out)


def chacha20_xor(key: bytes, nonce: bytes, data: bytes) -> bytes:
    out = bytearray(len(data))
    ctr = 1
    for i in range(0, len(data), 64):
        ks = chacha20_block(key, ctr, nonce)
        n = min(64, len(data) - i)
        for j in range(n):
            out[i + j] = data[i + j] ^ ks[j]
        ctr += 1
    return bytes(out)


def _clamp_scalar(k_bytes: bytes) -> int:
    if len(k_bytes) != 32:
        raise ValueError("X25519 scalar must be 32 bytes")
    b = bytearray(k_bytes)
    b[0] &= 248
    b[31] &= 127
    b[31] |= 64
    return int.from_bytes(b, "little")


def x25519(k_bytes: bytes, u_bytes: bytes) -> bytes:
    if len(u_bytes) != 32:
        raise ValueError("X25519 u-coordinate must be 32 bytes")
    k = _clamp_scalar(k_bytes)
    u = int.from_bytes(u_bytes, "little") & ((1 << 255) - 1)
    x_1 = u
    x_2 = 1
    z_2 = 0
    x_3 = u
    z_3 = 1
    swap = 0
    for t in range(254, -1, -1):
        k_t = (k >> t) & 1
        swap ^= k_t
        if swap:
            x_2, x_3 = x_3, x_2
            z_2, z_3 = z_3, z_2
        swap = k_t
        a = (x_2 + z_2) % X25519_P
        aa = (a * a) % X25519_P
        b = (x_2 - z_2) % X25519_P
        bb = (b * b) % X25519_P
        e = (aa - bb) % X25519_P
        c = (x_3 + z_3) % X25519_P
        d = (x_3 - z_3) % X25519_P
        da = (d * a) % X25519_P
        cb = (c * b) % X25519_P
        x_3 = pow(da + cb, 2, X25519_P)
        z_3 = (x_1 * pow(da - cb, 2, X25519_P)) % X25519_P
        x_2 = (aa * bb) % X25519_P
        z_2 = (e * (aa + X25519_A24 * e)) % X25519_P
    if swap:
        x_2, x_3 = x_3, x_2
        z_2, z_3 = z_3, z_2
    res = (x_2 * pow(z_2, X25519_P - 2, X25519_P)) % X25519_P
    return res.to_bytes(32, "little")


def wrap_secret_key(sk: bytes, password: str, iterations: int = PBKDF2_ITERATIONS) -> dict:
    salt = os.urandom(16)
    nonce = os.urandom(12)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations, dklen=64)
    enc_key = dk[:32]
    mac_key = dk[32:64]
    payload = json.dumps({"sk": b64(sk)}, separators=(",", ":")).encode("utf-8")
    ct = chacha20_xor(enc_key, nonce, payload)
    mac = hmac.new(mac_key, salt + nonce + ct, hashlib.sha256).digest()
    return {
        "v": 1,
        "iter": iterations,
        "salt": b64(salt),
        "nonce": b64(nonce),
        "mac": b64(mac),
        "ct": b64(ct),
    }


def generate_key_wrap_file(password: str) -> dict:
    sk_raw = bytearray(os.urandom(32))
    sk_raw[0] &= 248
    sk_raw[31] &= 127
    sk_raw[31] |= 64
    sk = bytes(sk_raw)
    pk = x25519(sk, X25519_BASEPOINT)
    if pk == b"\x00" * 32:
        raise RuntimeError("Generated invalid zero X25519 public key")
    doc = {
        "v": 1,
        "alg": "X25519-PBKDF2-CHACHA20-HMAC-SHA256",
        "createdUtc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "publicKey": b64(pk),
        "wrappedSecretKey": wrap_secret_key(sk, password, PBKDF2_ITERATIONS),
    }
    KEY_WRAP_JSON.write_text(json.dumps(doc, indent=2) + "\n", encoding="utf-8")
    return doc


def encrypt_digest_hybrid(digest: dict, key_wrap_doc: dict, public_meta: dict) -> dict:
    pk = base64.b64decode(key_wrap_doc["publicKey"])
    if len(pk) != 32:
        raise ValueError("Invalid X25519 publicKey length in digest_key_wrap.json")

    for _ in range(5):
        esk = os.urandom(32)
        epk = x25519(esk, X25519_BASEPOINT)
        shared = x25519(esk, pk)
        if epk != b"\x00" * 32 and shared != b"\x00" * 32:
            break
    else:
        raise RuntimeError("Failed to derive non-zero X25519 shared secret")

    prk = hmac.new(epk + pk, shared, hashlib.sha256).digest()
    enc_key = hmac.new(prk, ENC_INFO, hashlib.sha256).digest()
    mac_key = hmac.new(prk, MAC_INFO, hashlib.sha256).digest()

    nonce = os.urandom(12)
    plaintext = json.dumps(digest, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ct = chacha20_xor(enc_key, nonce, plaintext)
    mac = hmac.new(mac_key, epk + nonce + ct, hashlib.sha256).digest()

    return {
        "v": 1,
        "alg": "X25519-CHACHA20-HMAC-SHA256",
        "publicMeta": public_meta,
        "publicKey": key_wrap_doc["publicKey"],
        "keyWrap": key_wrap_doc["wrappedSecretKey"],
        "ephemeralPublicKey": b64(epk),
        "nonce": b64(nonce),
        "mac": b64(mac),
        "ct": b64(ct),
    }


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
    pw_env = os.environ.get("EXEC_OPS_DASHBOARD_PASSWORD", "")
    if pw_env and pw_env in text:
        raise AssertionError(f"Security violation: plaintext passcode matched in {label}")


def render_digest_html(public_meta: dict) -> str:
    badge_text = f"Updated Daily \u2022 {public_meta['digestDatePt']}"

    return f"""<!DOCTYPE html>
<html lang="en" class="scroll-smooth scroll-pt-24">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <meta name="robots" content="noindex, nofollow" />
  <title>Chief of Staff Live Daily Digest (Protected) | Caleb Li AI Ops</title>
  <meta name="description" content="Passcode-protected daily Tier 0/1 executive digest covering live portfolio health, sitemap status, and equity underwriting monitoring." />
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
    @keyframes shake {{
      0%, 100% {{ transform: translateX(0); }}
      20%, 60% {{ transform: translateX(-6px); }}
      40%, 80% {{ transform: translateX(6px); }}
    }}
    .shake {{
      animation: shake 0.32s ease;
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
          <span id="digest-updated-text">{esc(badge_text)}</span>
        </span>
        <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200">
          <svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect><path d="M7 11V7a5 5 0 0110 0v4"></path></svg>
          Passcode Protected &bull; PBKDF2 + X25519
        </span>
        <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-slate-100 text-slate-700 border border-slate-200">Daily 05:15 PT &bull; $0 LLM Preflight</span>
      </div>
      <h1 class="text-3xl md:text-5xl font-serif font-bold text-slate-900 tracking-tight mb-3">Chief of Staff Live Daily Digest</h1>
      <p class="text-base md:text-lg text-slate-600 max-w-3xl">
        Automated daily verification sweep across live properties, sitemap health, and equity underwriting vs. market closes. Encrypted client-side at rest (<span id="digest-utc-stamp" class="font-mono text-sm text-slate-500">{esc(public_meta["generatedAtUtc"])}</span>).
      </p>
    </section>

    <!-- Locked Gate -->
    <section id="digest-locked-card" class="glass-card max-w-md mx-auto p-8 text-center shadow-sm">
      <div class="w-12 h-12 mx-auto mb-4 rounded-xl bg-blue-50 text-blue-600 flex items-center justify-center">
        <svg class="w-6 h-6" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
          <rect x="3" y="11" width="18" height="11" rx="2" ry="2"></rect>
          <path d="M7 11V7a5 5 0 0 1 10 0v4"></path>
        </svg>
      </div>
      <h2 class="text-xl font-serif font-semibold text-slate-900 mb-2">Protected Executive Daily Digest</h2>
      <p class="text-sm text-slate-500 mb-6">
        Enter your AI Ops passcode to decrypt live domain checks, triage alerts, equity underwriting drift, and recent commits in your browser.
      </p>
      <form id="unlock-form" autocomplete="off" class="space-y-3">
        <div class="relative">
          <input id="pw-input" type="password" inputmode="numeric" autocomplete="off" placeholder="Enter passcode" required class="w-full px-4 py-2.5 pr-14 text-sm border border-slate-300 rounded-xl focus:outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100" />
          <button type="button" id="pw-toggle" class="absolute right-3 top-1/2 -translate-y-1/2 text-xs font-medium text-slate-500 hover:text-slate-800 px-1.5 py-1">Show</button>
        </div>
        <button type="submit" id="unlock-btn" class="w-full py-2.5 px-4 bg-slate-900 hover:bg-slate-800 text-white text-sm font-semibold rounded-xl transition-colors disabled:opacity-60">
          Unlock Live Daily Digest
        </button>
      </form>
      <p id="lock-err" class="text-xs text-rose-600 mt-3 min-h-[18px]"></p>
      <p class="text-[11px] text-slate-400 mt-3">Uses your existing AI Ops passcode (X25519 + PBKDF2-SHA256 + ChaCha20-HMAC)</p>
    </section>

    <!-- Unlocked Digest Content -->
    <div id="digest-unlocked-panel" class="hidden space-y-10">
      <div class="flex flex-wrap items-center justify-between gap-4 p-4 rounded-2xl bg-emerald-50/70 border border-emerald-200">
        <div class="flex flex-wrap items-center gap-3">
          <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-700 text-white">
            Unlocked &mdash; Live Chief of Staff Briefing
          </span>
          <span id="digest-unlocked-stamp" class="text-xs text-emerald-900 font-medium tnum">&mdash;</span>
        </div>
        <button id="lock-digest-btn" type="button" class="px-3.5 py-1.5 text-xs font-semibold text-rose-700 bg-white border border-rose-200 hover:bg-rose-50 rounded-full transition-colors">
          Lock Digest
        </button>
      </div>

      <!-- KPI Strip -->
      <div class="grid grid-cols-2 lg:grid-cols-4 gap-4 tnum">
        <div class="glass-card p-4">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Live Domains</p>
          <p id="kpi-domains" class="text-2xl font-serif font-bold text-slate-900 mt-1">&mdash;</p>
          <p class="text-xs text-slate-500 mt-0.5">Direct HTTPS 200 probes</p>
        </div>
        <div class="glass-card p-4">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">OpenPHR Sitemap</p>
          <p id="kpi-sitemap" class="text-2xl font-serif font-bold text-slate-900 mt-1">&mdash;</p>
          <p id="kpi-sitemap-sub" class="text-xs text-slate-500 mt-0.5">&mdash;</p>
        </div>
        <div class="glass-card p-4">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Equity Thesis Flags</p>
          <p id="kpi-equity-flags" class="text-2xl font-serif font-bold text-slate-900 mt-1">&mdash;</p>
          <p id="kpi-equity-sub" class="text-xs text-slate-500 mt-0.5">&mdash;</p>
        </div>
        <div class="glass-card p-4">
          <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400">Cadence &amp; Agents</p>
          <p id="kpi-cadence" class="text-2xl font-serif font-bold text-slate-900 mt-1">Daily 05:15 PT</p>
          <p id="kpi-cadence-sub" class="text-xs text-slate-500 mt-0.5">&mdash;</p>
        </div>
      </div>

      <!-- 1. Priority Triage & Governance Alerts -->
      <section id="digest-alerts" class="space-y-4">
        <div class="flex items-center gap-4">
          <h2 class="text-2xl font-serif font-semibold text-slate-900">1. Priority Triage &amp; Governance Alerts</h2>
          <div class="h-px bg-gradient-to-r from-slate-200 to-transparent flex-grow"></div>
        </div>
        <div id="digest-alerts-list" class="grid grid-cols-1 md:grid-cols-2 gap-4"></div>
      </section>

      <!-- 2. Equity Underwriting vs Live Market Drift -->
      <section id="digest-equities" class="glass-card overflow-hidden border-t-4 border-t-rose-500">
        <div class="px-6 py-5 border-b border-slate-200 bg-slate-50/70 flex flex-wrap items-center justify-between gap-2">
          <div>
            <span class="text-[11px] font-semibold uppercase tracking-widest text-rose-700">AI Investing Drift Monitor &bull; investing.calebli.com</span>
            <h2 class="text-2xl font-serif font-semibold text-slate-900 mt-0.5">2. Public Equities: Live Market Close vs. Model Underwriting</h2>
            <p class="text-xs text-slate-500 mt-1">Compares daily closing prices from factual_daily_prices.js against underwriting marks in app.js.</p>
          </div>
          <span id="digest-equities-date" class="text-xs font-medium text-slate-500 tnum">&mdash;</span>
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
            <tbody id="digest-equities-tbody" class="divide-y divide-slate-100 text-xs"></tbody>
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
            <tbody id="digest-domains-tbody" class="divide-y divide-slate-100 text-xs"></tbody>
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
              <p id="pulse-commits" class="text-lg font-bold text-slate-900">&mdash;</p>
              <p id="pulse-commits-30d" class="text-[11px] text-emerald-700">&mdash;</p>
            </div>
            <div class="bg-slate-50 border border-slate-200/80 rounded-xl p-3">
              <p class="text-[11px] text-slate-400 uppercase font-semibold">Prompt Cache Hit</p>
              <p id="pulse-cache-hit" class="text-lg font-bold text-slate-900">&mdash;</p>
              <p id="pulse-tokens" class="text-[11px] text-slate-500">&mdash;</p>
            </div>
          </div>
          <p class="text-xs text-slate-500 leading-relaxed pt-2 border-t border-slate-100">
            Scheduled daily via GitHub Actions (<code class="font-mono text-[11px] bg-slate-100 px-1.5 py-0.5 rounded">13:15 UTC</code> / <code class="font-mono text-[11px] bg-slate-100 px-1.5 py-0.5 rounded">05:15 PST</code>) without stored repository secrets.
          </p>
        </div>

        <div class="glass-card p-6 lg:col-span-7">
          <div class="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h3 class="text-lg font-serif font-semibold text-slate-900">Recent Platform Deployments (Public)</h3>
            <span class="text-xs text-slate-400">OpenPHRorg/Personal-Website</span>
          </div>
          <ul id="digest-commits-list"></ul>
        </div>
      </section>
    </div>
  </main>

  <footer class="border-t border-slate-200 py-8 bg-slate-50/50">
    <div class="container mx-auto px-6 max-w-6xl flex flex-col sm:flex-row items-center justify-between gap-3 text-xs text-slate-500">
      <p>&copy; <span id="currentYear"></span> Caleb Li &bull; Chief of Staff Live Daily Digest</p>
      <p class="text-slate-400">Zero-token automated preflight &bull; Passcode-protected vault</p>
    </div>
  </footer>

  <script src="../data/protected_digest.js"></script>
  <script>
    (function (global) {{
      const K = new Uint32Array([
        0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,
        0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,
        0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,
        0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,
        0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,
        0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,
        0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,
        0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2
      ]);

      function sha256(msg) {{
        const len = msg.length;
        const bitLenHi = Math.floor((len * 8) / 0x100000000);
        const bitLenLo = (len * 8) >>> 0;
        const padLen = ((len + 9 + 63) & ~63);
        const buf = new Uint8Array(padLen);
        buf.set(msg);
        buf[len] = 0x80;
        const dv = new DataView(buf.buffer);
        dv.setUint32(padLen - 8, bitLenHi, false);
        dv.setUint32(padLen - 4, bitLenLo, false);

        let h0=0x6a09e667, h1=0xbb67ae85, h2=0x3c6ef372, h3=0xa54ff53a;
        let h4=0x510e527f, h5=0x9b05688c, h6=0x1f83d9ab, h7=0x5be0cd19;
        const w = new Uint32Array(64);

        for (let i = 0; i < padLen; i += 64) {{
          for (let t = 0; t < 16; t++) w[t] = dv.getUint32(i + t * 4, false);
          for (let t = 16; t < 64; t++) {{
            const s0 = ((w[t-15] >>> 7) | (w[t-15] << 25)) ^ ((w[t-15] >>> 18) | (w[t-15] << 14)) ^ (w[t-15] >>> 3);
            const s1 = ((w[t-2] >>> 17) | (w[t-2] << 15)) ^ ((w[t-2] >>> 19) | (w[t-2] << 13)) ^ (w[t-2] >>> 10);
            w[t] = (w[t-16] + s0 + w[t-7] + s1) >>> 0;
          }}
          let a=h0, b=h1, c=h2, d=h3, e=h4, f=h5, g=h6, h=h7;
          for (let t = 0; t < 64; t++) {{
            const S1 = ((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7));
            const ch = (e & f) ^ (~e & g);
            const temp1 = (h + S1 + ch + K[t] + w[t]) >>> 0;
            const S0 = ((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10));
            const maj = (a & b) ^ (a & c) ^ (b & c);
            const temp2 = (S0 + maj) >>> 0;
            h=g; g=f; f=e; e=(d + temp1) >>> 0;
            d=c; c=b; b=a; a=(temp1 + temp2) >>> 0;
          }}
          h0=(h0+a)>>>0; h1=(h1+b)>>>0; h2=(h2+c)>>>0; h3=(h3+d)>>>0;
          h4=(h4+e)>>>0; h5=(h5+f)>>>0; h6=(h6+g)>>>0; h7=(h7+h)>>>0;
        }}
        const out = new Uint8Array(32);
        const odv = new DataView(out.buffer);
        odv.setUint32(0,h0,false); odv.setUint32(4,h1,false); odv.setUint32(8,h2,false); odv.setUint32(12,h3,false);
        odv.setUint32(16,h4,false); odv.setUint32(20,h5,false); odv.setUint32(24,h6,false); odv.setUint32(28,h7,false);
        return out;
      }}

      function hmacSha256(key, data) {{
        const k = key.length > 64 ? sha256(key) : key;
        const ipad = new Uint8Array(64 + data.length);
        const opad = new Uint8Array(64 + 32);
        for (let i = 0; i < 64; i++) {{
          const b = i < k.length ? k[i] : 0;
          ipad[i] = b ^ 0x36;
          opad[i] = b ^ 0x5c;
        }}
        ipad.set(data, 64);
        opad.set(sha256(ipad), 64);
        return sha256(opad);
      }}

      function pbkdf2Sha256(passwordBytes, salt, iterations, dkLen) {{
        const blocks = Math.ceil(dkLen / 32);
        const out = new Uint8Array(blocks * 32);
        const blockInput = new Uint8Array(salt.length + 4);
        blockInput.set(salt);
        const dv = new DataView(blockInput.buffer);
        for (let b = 1; b <= blocks; b++) {{
          dv.setUint32(salt.length, b, false);
          let u = hmacSha256(passwordBytes, blockInput);
          const t = new Uint8Array(u);
          for (let i = 1; i < iterations; i++) {{
            u = hmacSha256(passwordBytes, u);
            for (let j = 0; j < 32; j++) t[j] ^= u[j];
          }}
          out.set(t, (b - 1) * 32);
        }}
        return out.subarray(0, dkLen);
      }}

      function rotl(v, n) {{ return ((v << n) | (v >>> (32 - n))) >>> 0; }}
      function qr(s, a, b, c, d) {{
        s[a] = (s[a] + s[b]) >>> 0; s[d] = rotl(s[d] ^ s[a], 16);
        s[c] = (s[c] + s[d]) >>> 0; s[b] = rotl(s[b] ^ s[c], 12);
        s[a] = (s[a] + s[b]) >>> 0; s[d] = rotl(s[d] ^ s[a], 8);
        s[c] = (s[c] + s[d]) >>> 0; s[b] = rotl(s[b] ^ s[c], 7);
      }}

      function chacha20Block(key, counter, nonce) {{
        const kdv = new DataView(key.buffer, key.byteOffset, 32);
        const ndv = new DataView(nonce.buffer, nonce.byteOffset, 12);
        const init = new Uint32Array([
          0x61707865, 0x3320646e, 0x79622d32, 0x6b206574,
          kdv.getUint32(0,true), kdv.getUint32(4,true), kdv.getUint32(8,true), kdv.getUint32(12,true),
          kdv.getUint32(16,true), kdv.getUint32(20,true), kdv.getUint32(24,true), kdv.getUint32(28,true),
          counter >>> 0,
          ndv.getUint32(0,true), ndv.getUint32(4,true), ndv.getUint32(8,true)
        ]);
        const st = new Uint32Array(init);
        for (let i = 0; i < 10; i++) {{
          qr(st,0,4,8,12); qr(st,1,5,9,13); qr(st,2,6,10,14); qr(st,3,7,11,15);
          qr(st,0,5,10,15); qr(st,1,6,11,12); qr(st,2,7,8,13); qr(st,3,4,9,14);
        }}
        const out = new Uint8Array(64);
        const odv = new DataView(out.buffer);
        for (let i = 0; i < 16; i++) odv.setUint32(i * 4, (st[i] + init[i]) >>> 0, true);
        return out;
      }}

      function chacha20Xor(key, nonce, data) {{
        const out = new Uint8Array(data.length);
        for (let i = 0, ctr = 1; i < data.length; i += 64, ctr++) {{
          const ks = chacha20Block(key, ctr, nonce);
          const n = Math.min(64, data.length - i);
          for (let j = 0; j < n; j++) out[i + j] = data[i + j] ^ ks[j];
        }}
        return out;
      }}

      const P = (1n << 255n) - 19n;
      const A24 = 121665n;
      function mod(a) {{ const r = a % P; return r < 0n ? r + P : r; }}
      function modPow(base, exp) {{
        let res = 1n, b = mod(base), e = exp;
        while (e > 0n) {{
          if (e & 1n) res = (res * b) % P;
          b = (b * b) % P;
          e >>= 1n;
        }}
        return res;
      }}
      function bytesToLeBigInt(b) {{
        let x = 0n;
        for (let i = b.length - 1; i >= 0; i--) x = (x << 8n) | BigInt(b[i]);
        return x;
      }}
      function leBigIntToBytes32(x) {{
        const out = new Uint8Array(32);
        let v = x;
        for (let i = 0; i < 32; i++) {{ out[i] = Number(v & 0xffn); v >>= 8n; }}
        return out;
      }}
      function x25519(kBytes, uBytes) {{
        const kb = new Uint8Array(kBytes);
        kb[0] &= 248; kb[31] &= 127; kb[31] |= 64;
        const k = bytesToLeBigInt(kb);
        const u = bytesToLeBigInt(uBytes) & ((1n << 255n) - 1n);
        let x1 = u, x2 = 1n, z2 = 0n, x3 = u, z3 = 1n, swap = 0n;
        for (let t = 254n; t >= 0n; t--) {{
          const kt = (k >> t) & 1n;
          swap ^= kt;
          if (swap) {{
            const tx = x2; x2 = x3; x3 = tx;
            const tz = z2; z2 = z3; z3 = tz;
          }}
          swap = kt;
          const A = mod(x2 + z2), AA = mod(A * A);
          const B = mod(x2 - z2), BB = mod(B * B);
          const E = mod(AA - BB);
          const C = mod(x3 + z3), D = mod(x3 - z3);
          const DA = mod(D * A), CB = mod(C * B);
          x3 = mod((DA + CB) * (DA + CB));
          z3 = mod(x1 * mod((DA - CB) * (DA - CB)));
          x2 = mod(AA * BB);
          z2 = mod(E * mod(AA + A24 * E));
        }}
        if (swap) {{
          const tx = x2; x2 = x3; x3 = tx;
          const tz = z2; z2 = z3; z3 = tz;
        }}
        return leBigIntToBytes32(mod(x2 * modPow(z2, P - 2n)));
      }}

      function ctEqual(a, b) {{
        if (a.length !== b.length) return false;
        let diff = 0;
        for (let i = 0; i < a.length; i++) diff |= (a[i] ^ b[i]);
        return diff === 0;
      }}

      global.__digestCrypto = {{ sha256, hmacSha256, pbkdf2Sha256, chacha20Xor, x25519, ctEqual }};
    }})(typeof window !== "undefined" ? window : globalThis);

    (function () {{
      document.getElementById("currentYear").textContent = new Date().getFullYear();

      const state = {{
        envelope: window.COS_PROTECTED_DIGEST || null,
        data: null
      }};

      function b64ToBytes(str) {{
        const bin = atob(str);
        const arr = new Uint8Array(bin.length);
        for (let i = 0; i < bin.length; i++) arr[i] = bin.charCodeAt(i);
        return arr;
      }}

      function concatBytes() {{
        let total = 0;
        for (let i = 0; i < arguments.length; i++) total += arguments[i].length;
        const out = new Uint8Array(total);
        let off = 0;
        for (let i = 0; i < arguments.length; i++) {{
          out.set(arguments[i], off);
          off += arguments[i].length;
        }}
        return out;
      }}

      function escJs(v) {{
        return String(v == null ? "" : v)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      async function deriveKey(pwBytes, salt, iter) {{
        if (typeof crypto !== "undefined" && crypto.subtle) {{
          try {{
            const baseKey = await crypto.subtle.importKey("raw", pwBytes, "PBKDF2", false, ["deriveBits"]);
            const bits = await crypto.subtle.deriveBits({{ name: "PBKDF2", salt: salt, iterations: iter, hash: "SHA-256" }}, baseKey, 512);
            return new Uint8Array(bits);
          }} catch (_) {{}}
        }}
        return window.__digestCrypto.pbkdf2Sha256(pwBytes, salt, iter, 64);
      }}

      async function decryptProtectedDigest(envelope, password) {{
        if (!envelope || !envelope.ct || !envelope.keyWrap) return null;
        const c = window.__digestCrypto;
        const kw = envelope.keyWrap;
        const salt = b64ToBytes(kw.salt);
        const kwNonce = b64ToBytes(kw.nonce);
        const kwMac = b64ToBytes(kw.mac);
        const kwCt = b64ToBytes(kw.ct);

        const pwBytes = new TextEncoder().encode(password);
        const dk = await deriveKey(pwBytes, salt, Number(kw.iter || 210000));
        const kwEncKey = dk.subarray(0, 32);
        const kwMacKey = dk.subarray(32, 64);

        const expectedKwMac = c.hmacSha256(kwMacKey, concatBytes(salt, kwNonce, kwCt));
        if (!c.ctEqual(kwMac, expectedKwMac)) return null;

        const unwrappedJson = JSON.parse(new TextDecoder().decode(c.chacha20Xor(kwEncKey, kwNonce, kwCt)));
        const skBytes = b64ToBytes(unwrappedJson.sk);
        const pkBytes = b64ToBytes(envelope.publicKey);
        const epkBytes = b64ToBytes(envelope.ephemeralPublicKey);
        const dNonce = b64ToBytes(envelope.nonce);
        const dMac = b64ToBytes(envelope.mac);
        const dCt = b64ToBytes(envelope.ct);

        const shared = c.x25519(skBytes, epkBytes);
        let nonZero = 0;
        for (let i = 0; i < shared.length; i++) nonZero |= shared[i];
        if (nonZero === 0) return null;

        const encText = new TextEncoder();
        const encInfo = concatBytes(encText.encode("cos-digest-enc-v1"), new Uint8Array([1]));
        const macInfo = concatBytes(encText.encode("cos-digest-mac-v1"), new Uint8Array([2]));
        const prk = c.hmacSha256(concatBytes(epkBytes, pkBytes), shared);
        const encKey = c.hmacSha256(prk, encInfo);
        const macKey = c.hmacSha256(prk, macInfo);

        const expectedMac = c.hmacSha256(macKey, concatBytes(epkBytes, dNonce, dCt));
        if (!c.ctEqual(dMac, expectedMac)) return null;

        const pt = c.chacha20Xor(encKey, dNonce, dCt);
        return JSON.parse(new TextDecoder().decode(pt));
      }}

      function applyPublicMeta(meta) {{
        if (!meta || typeof meta !== "object") return;
        const updEl = document.getElementById("digest-updated-text");
        if (updEl && meta.digestDatePt) updEl.textContent = "Updated Daily \u2022 " + meta.digestDatePt;
        const utcEl = document.getElementById("digest-utc-stamp");
        if (utcEl && meta.generatedAtUtc) utcEl.textContent = meta.generatedAtUtc;
      }}

      function renderUnlockedDigest(d) {{
        const k = d.summaryKpis || {{}};
        const set = (id, val) => {{
          const el = document.getElementById(id);
          if (el && val != null) el.textContent = val;
        }};

        set("digest-unlocked-stamp", "Snapshot " + (d.digestDatePt || "") + " \u2022 " + (d.generatedAtUtc || ""));
        set("kpi-domains", (k.domainsOk || 0) + "/" + (k.domainsTotal || 5) + " Healthy");
        set("kpi-sitemap", (k.openphrSitemapUrls || 0) + " URLs");
        set("kpi-sitemap-sub", "Latest lastmod " + (k.openphrLatestLastmod || "unknown"));

        const tr = Number(k.thesisReviewCount || 0);
        const ur = Number(k.underReviewCount || 0);
        const flagsEl = document.getElementById("kpi-equity-flags");
        if (flagsEl) {{
          flagsEl.className = "text-2xl font-serif font-bold mt-1 " + (tr > 0 ? "text-rose-700" : (ur > 0 ? "text-amber-700" : "text-slate-900"));
          flagsEl.textContent = tr > 0 ? (tr + " Review Req.") : (ur > 0 ? (ur + " Under Review") : "0 Flags");
        }}
        set("kpi-equity-sub", "Out of " + (k.equitiesTracked || 5) + " covered stocks");
        set("kpi-cadence-sub", "GitHub Actions \u2022 " + (k.liveAgentsCount || 6) + " live agents");
        set("digest-equities-date", "Prices as of " + (k.latestEquityDate || ""));
        set("pulse-commits", Number(k.totalCommits || 0).toLocaleString("en-US"));
        set("pulse-commits-30d", "+" + Number(k.commits30d || 0) + " (30d)");
        set("pulse-cache-hit", (k.cacheHitPct || 0) + "%");
        set("pulse-tokens", (k.totalTokensFormatted || "0") + " tokens");

        const alertsEl = document.getElementById("digest-alerts-list");
        if (alertsEl) {{
          alertsEl.innerHTML = (d.actionAlerts || []).map(function (a) {{
            const sev = String(a.severity || "INFO");
            const border = sev === "HIGH" ? "border-l-4 border-l-rose-500" : (sev === "MEDIUM" ? "border-l-4 border-l-amber-500" : "border-l-4 border-l-blue-500");
            const pill = sev === "HIGH" ? "bg-rose-50 text-rose-700 border-rose-200" : (sev === "MEDIUM" ? "bg-amber-50 text-amber-800 border-amber-200" : "bg-blue-50 text-blue-700 border-blue-200");
            return '<div class="glass-card p-5 ' + border + '">' +
              '<div class="flex flex-wrap items-center justify-between gap-2 mb-2">' +
              '<span class="px-2.5 py-0.5 rounded-full text-[11px] font-bold border ' + pill + '">' + escJs(sev) + '</span>' +
              '<span class="text-xs font-medium text-slate-400">' + escJs(a.area) + '</span>' +
              '</div>' +
              '<h3 class="text-sm font-semibold text-slate-900 mb-1.5">' + escJs(a.title) + '</h3>' +
              '<p class="text-xs text-slate-600 leading-relaxed">' + escJs(a.detail) + '</p>' +
              '</div>';
          }}).join("");
        }}

        const eqBody = document.getElementById("digest-equities-tbody");
        if (eqBody) {{
          eqBody.innerHTML = (d.equityWatch || []).map(function (eq) {{
            const sig = String(eq.digestSignal || "ALIGNED");
            const sigCls = sig === "THESIS REVIEW REQUIRED"
              ? "bg-rose-50 text-rose-700 border-rose-200"
              : ((sig === "WATCH DRIFT" || sig === "UNDER REVIEW")
                ? "bg-amber-50 text-amber-800 border-amber-200"
                : "bg-emerald-50 text-emerald-700 border-emerald-200");
            const drift = Number(eq.driftFromSnapshotPct || 0);
            const ytd = Number(eq.ytdPct || 0);
            const driftCls = drift <= -10 ? "text-rose-700 font-semibold" : (drift < 0 ? "text-amber-700 font-medium" : "text-emerald-700 font-medium");
            const ytdCls = ytd <= -20 ? "text-rose-700" : (ytd >= 0 ? "text-emerald-700" : "text-slate-600");
            const fmtSigned = (v) => (Number(v) >= 0 ? "+" : "") + Number(v).toFixed(1) + "%";

            return '<tr class="hover:bg-slate-50/70 transition-colors align-top">' +
              '<td class="py-3.5 px-5"><div class="font-bold text-slate-900">' + escJs(eq.ticker) + '</div><div class="text-[11px] text-slate-500">' + escJs(eq.name) + '</div></td>' +
              '<td class="py-3.5 px-4 whitespace-nowrap"><span class="inline-flex px-2 py-0.5 rounded-md text-[11px] font-semibold bg-slate-100 text-slate-800 border border-slate-200">' + escJs(eq.stance) + '</span></td>' +
              '<td class="py-3.5 px-4 whitespace-nowrap tnum"><div class="font-semibold text-slate-900">' + escJs(eq.snapshotPriceStr) + ' &rarr; ' + escJs(eq.latestCloseStr) + '</div><div class="text-[11px] ' + driftCls + '">' + fmtSigned(drift) + ' drift (' + escJs(eq.latestDate) + ')</div></td>' +
              '<td class="py-3.5 px-4 whitespace-nowrap tnum"><div>1D: <span class="font-medium">' + fmtSigned(eq.change1dPct) + '</span></div><div>30D: <span class="font-medium">' + fmtSigned(eq.change30dPct) + '</span></div><div class="' + ytdCls + ' font-semibold">YTD: ' + fmtSigned(ytd) + '</div></td>' +
              '<td class="py-3.5 px-4 whitespace-nowrap tnum"><div class="font-semibold text-slate-900">' + escJs(eq.targetPriceStr) + '</div><div class="text-[11px] text-slate-500">' + fmtSigned(eq.impliedUpsideLivePct) + ' live upside</div></td>' +
              '<td class="py-3.5 px-5 max-w-md"><span class="inline-flex px-2.5 py-0.5 rounded-full text-[11px] font-bold border mb-1.5 ' + sigCls + '">' + escJs(sig) + '</span><p class="text-[11px] text-slate-600 leading-relaxed">' + escJs(eq.signalNote) + '</p></td>' +
              '</tr>';
          }}).join("");
        }}

        const domBody = document.getElementById("digest-domains-tbody");
        if (domBody) {{
          domBody.innerHTML = (d.domainChecks || []).map(function (dom) {{
            const ok = Boolean(dom.ok);
            const pillCls = ok ? "bg-emerald-50 text-emerald-700 border-emerald-200" : "bg-rose-50 text-rose-700 border-rose-200";
            const dotCls = ok ? "bg-emerald-600" : "bg-rose-600";
            const urlDisplay = String(dom.url || "").replace(/^https?:\\/\\//, "");
            return '<tr class="hover:bg-slate-50/70 transition-colors">' +
              '<td class="py-3.5 px-5 font-medium text-slate-900"><div>' + escJs(dom.name) + '</div><a href="' + escJs(dom.url) + '" target="_blank" rel="noopener noreferrer" class="text-xs text-blue-600 hover:underline">' + escJs(urlDisplay) + ' &rarr;</a></td>' +
              '<td class="py-3.5 px-4 whitespace-nowrap tnum"><span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold border ' + pillCls + '"><span class="w-1.5 h-1.5 rounded-full ' + dotCls + '"></span>HTTP ' + escJs(dom.statusHttp) + '</span></td>' +
              '<td class="py-3.5 px-4 whitespace-nowrap font-mono text-xs text-slate-600 tnum">' + escJs(dom.latencyMs) + ' ms</td>' +
              '<td class="py-3.5 px-5 text-xs text-slate-600">' + escJs(dom.detail) + '</td>' +
              '</tr>';
          }}).join("");
        }}

        const commitsEl = document.getElementById("digest-commits-list");
        if (commitsEl) {{
          commitsEl.innerHTML = (d.recentCommits || []).map(function (cm) {{
            return '<li class="flex items-start justify-between gap-3 py-2.5 border-b border-slate-100 last:border-b-0 text-xs">' +
              '<div><span class="font-mono font-semibold text-blue-700 mr-2">' + escJs(cm.sha) + '</span><span class="text-slate-700">' + escJs(cm.message) + '</span></div>' +
              '<span class="font-mono text-slate-400 whitespace-nowrap tnum">' + escJs(cm.date) + '</span>' +
              '</li>';
          }}).join("");
        }}
      }}

      function mountDigest(payload) {{
        state.data = payload;
        document.getElementById("digest-locked-card").classList.add("hidden");
        document.getElementById("digest-unlocked-panel").classList.remove("hidden");
        renderUnlockedDigest(payload);
      }}

      function lockDigest() {{
        state.data = null;
        document.getElementById("digest-alerts-list").innerHTML = "";
        document.getElementById("digest-equities-tbody").innerHTML = "";
        document.getElementById("digest-domains-tbody").innerHTML = "";
        document.getElementById("digest-commits-list").innerHTML = "";
        document.getElementById("kpi-domains").textContent = "\u2014";
        document.getElementById("kpi-sitemap").textContent = "\u2014";
        document.getElementById("kpi-sitemap-sub").textContent = "\u2014";
        document.getElementById("kpi-equity-flags").textContent = "\u2014";
        document.getElementById("kpi-equity-sub").textContent = "\u2014";
        document.getElementById("kpi-cadence-sub").textContent = "\u2014";
        document.getElementById("digest-equities-date").textContent = "\u2014";
        document.getElementById("pulse-commits").textContent = "\u2014";
        document.getElementById("pulse-commits-30d").textContent = "\u2014";
        document.getElementById("pulse-cache-hit").textContent = "\u2014";
        document.getElementById("pulse-tokens").textContent = "\u2014";
        document.getElementById("digest-unlocked-stamp").textContent = "\u2014";
        document.getElementById("pw-input").value = "";
        document.getElementById("lock-err").textContent = "";
        document.getElementById("digest-unlocked-panel").classList.add("hidden");
        document.getElementById("digest-locked-card").classList.remove("hidden");
      }}

      const pwInput = document.getElementById("pw-input");
      const pwToggle = document.getElementById("pw-toggle");
      const lockErr = document.getElementById("lock-err");
      const unlockBtn = document.getElementById("unlock-btn");
      const lockCard = document.getElementById("digest-locked-card");

      pwToggle.addEventListener("click", function () {{
        const show = pwInput.type === "password";
        pwInput.type = show ? "text" : "password";
        pwToggle.textContent = show ? "Hide" : "Show";
      }});

      document.getElementById("unlock-form").addEventListener("submit", function (e) {{
        e.preventDefault();
        const pw = pwInput.value;
        lockErr.textContent = "";
        unlockBtn.disabled = true;
        unlockBtn.textContent = "Decrypting...";
        setTimeout(async function () {{
          try {{
            const payload = await decryptProtectedDigest(state.envelope, pw);
            if (payload && Array.isArray(payload.domainChecks)) {{
              mountDigest(payload);
            }} else {{
              lockErr.textContent = "Incorrect passcode. Please try again.";
              lockCard.classList.remove("shake");
              void lockCard.offsetWidth;
              lockCard.classList.add("shake");
              pwInput.select();
            }}
          }} catch (_) {{
            lockErr.textContent = "Unable to decrypt protected digest.";
          }} finally {{
            unlockBtn.disabled = false;
            unlockBtn.textContent = "Unlock Live Daily Digest";
          }}
        }}, 25);
      }});

      document.getElementById("lock-digest-btn").addEventListener("click", lockDigest);

      if (state.envelope && state.envelope.publicMeta) {{
        applyPublicMeta(state.envelope.publicMeta);
      }}

      if (window.location.protocol === "http:" || window.location.protocol === "https:") {{
        fetch("../data/protected_digest.json", {{ cache: "no-store" }})
          .then((r) => (r.ok ? r.json() : null))
          .then((env) => {{
            if (env && env.ct) {{
              state.envelope = env;
              if (env.publicMeta) applyPublicMeta(env.publicMeta);
            }}
          }})
          .catch(() => {{}});
      }}
    }})();
  </script>
</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Build encrypted Chief of Staff Live Daily Digest.")
    parser.add_argument(
        "--init-keywrap",
        action="store_true",
        help="Generate fresh X25519 keypair and wrap sk using EXEC_OPS_DASHBOARD_PASSWORD env var.",
    )
    args = parser.parse_args()

    if args.init_keywrap:
        pw = os.environ.get("EXEC_OPS_DASHBOARD_PASSWORD", "")
        if not pw:
            raise RuntimeError("EXEC_OPS_DASHBOARD_PASSWORD environment variable is required for --init-keywrap")
        key_wrap_doc = generate_key_wrap_file(pw)
    else:
        if not KEY_WRAP_JSON.exists():
            raise FileNotFoundError(f"Missing {KEY_WRAP_JSON}; run once with --init-keywrap")
        key_wrap_doc = json.loads(KEY_WRAP_JSON.read_text(encoding="utf-8"))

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
                f"Sitemap {sm_count} URLs \u2022 latest lastmod {sm_lastmod} \u2022 GA4 {'active' if ga4_ok else 'missing'}"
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
            "detail": f"{len(equity_watch)} covered equities \u2022 live closes through {latest_equity_date} \u2022 {weekly_sync_note}",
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
                f"Root homepage + AI Ops hub HTTP 200 \u2022 {len(muse['agents'])} live agents published"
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
                    "title": "GRAB Underwriting Drift Alert \u2014 THESIS REVIEW REQUIRED",
                    "detail": eq["signalNote"],
                }
            )
        else:
            action_alerts.append(
                {
                    "severity": "HIGH",
                    "area": f"AI Investing ({eq['ticker']})",
                    "title": f"{eq['ticker']} Underwriting Drift Alert \u2014 THESIS REVIEW REQUIRED",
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
                "title": f"{eq['ticker']} Snapshot Watch \u2014 {eq['driftFromSnapshotPct']:+.1f}% vs Model",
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
        "scheduleNote": "Automated daily 13:15 UTC (05:15 PST) via GitHub Actions \u2022 $0 LLM preflight",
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

    digest_plain_str = json.dumps(digest, indent=2, ensure_ascii=False)
    assert_clean_public_text("digest_plaintext", digest_plain_str)

    public_meta = {
        "digestDatePt": digest_date_pt,
        "generatedAtUtc": generated_at_utc,
        "scheduleNote": "Automated daily 13:15 UTC (05:15 PST) via GitHub Actions \u2022 Passcode Protected",
    }
    envelope = encrypt_digest_hybrid(digest, key_wrap_doc, public_meta)
    env_json_str = json.dumps(envelope, indent=2, ensure_ascii=False)
    env_js_str = "window.COS_PROTECTED_DIGEST = " + env_json_str + ";\n"
    html_str = render_digest_html(public_meta)

    assert_clean_public_text("protected_digest.json", env_json_str)
    assert_clean_public_text("protected_digest.js", env_js_str)
    assert_clean_public_text("digest/index.html", html_str)

    for legacy in (LEGACY_DIGEST_JSON, LEGACY_DIGEST_JS):
        if legacy.exists():
            legacy.unlink()

    DIGEST_DIR.mkdir(parents=True, exist_ok=True)
    PROTECTED_DIGEST_JSON.write_text(env_json_str + "\n", encoding="utf-8")
    PROTECTED_DIGEST_JS.write_text(env_js_str, encoding="utf-8")
    DIGEST_HTML.write_text(html_str, encoding="utf-8")

    print(
        f"GENERATED ENCRYPTED COS DAILY DIGEST ({digest_date_pt}): "
        f"{domains_ok}/{len(domain_checks)} domains checked | "
        f"{len(equity_watch)} equities encrypted (X25519+ChaCha20-HMAC) | 0 privacy leaks"
    )


if __name__ == "__main__":
    main()
