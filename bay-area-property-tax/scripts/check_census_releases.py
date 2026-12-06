#!/usr/bin/env python3
"""Validate local Census baseline data and probe upcoming Census release endpoints."""

import argparse
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request

EXPECTED_COUNTIES = [
    "Alameda",
    "Contra Costa",
    "Marin",
    "Napa",
    "San Francisco",
    "San Mateo",
    "Santa Clara",
    "Solano",
    "Sonoma",
]
EXPECTED_YEARS = [2014, 2019, 2021, 2022, 2023, 2024]
EXPECTED_BIZ_YEARS = [2014, 2019, 2021, 2022, 2023]
USER_AGENT = "BayAreaPropertyTaxTracker/1.0"

RELEASE_ENDPOINTS = (
    (
        "2025 ACS 5-Year API",
        "https://api.census.gov/data/2025/acs/acs5?get=NAME&for=us:1",
    ),
    (
        "2025 ACS 5-Year Table Bulk",
        "https://www2.census.gov/programs-surveys/acs/summary_file/2025/table-based-SF/data/5YRData/acsdt5y2025-b25090.dat",
    ),
    (
        "2024 CBP/ZBP API",
        "https://api.census.gov/data/2024/cbp?get=ESTAB&for=us:1",
    ),
    (
        "2024 ZBP Bulk Zip",
        "https://www2.census.gov/programs-surveys/cbp/datasets/2024/zbp24totals.zip",
    ),
)


def validate_baseline(data_path: Path) -> dict:
    """Load and validate the local Bay Area property tax baseline JSON."""
    if not data_path.is_file():
        raise AssertionError(f"Baseline JSON not found: {data_path}")

    with data_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    meta = data.get("meta")
    if not isinstance(meta, dict):
        raise AssertionError("Missing or invalid 'meta' object in baseline JSON")

    zips = data.get("zips")
    counties = data.get("counties")
    if not isinstance(zips, list) or not isinstance(counties, list):
        raise AssertionError("'zips' and 'counties' must be lists in baseline JSON")

    if meta.get("zctaCount") != 267:
        raise AssertionError(f"Expected meta.zctaCount == 267, got {meta.get('zctaCount')!r}")
    if len(zips) != 267:
        raise AssertionError(f"Expected len(data['zips']) == 267, got {len(zips)}")

    meta_counties = meta.get("counties")
    if not isinstance(meta_counties, list) or sorted(meta_counties) != EXPECTED_COUNTIES:
        raise AssertionError(f"Unexpected meta.counties: {meta_counties!r}")
    if len(counties) != 9:
        raise AssertionError(f"Expected len(data['counties']) == 9, got {len(counties)}")

    if meta.get("years") != EXPECTED_YEARS:
        raise AssertionError(f"Expected meta.years == {EXPECTED_YEARS}, got {meta.get('years')!r}")
    if meta.get("bizYears") != EXPECTED_BIZ_YEARS:
        raise AssertionError(
            f"Expected meta.bizYears == {EXPECTED_BIZ_YEARS}, got {meta.get('bizYears')!r}"
        )

    generated_at = meta.get("generatedAt")
    source = meta.get("source")
    if not isinstance(generated_at, str) or not generated_at.strip():
        raise AssertionError("meta.generatedAt must be a non-empty string")
    if not isinstance(source, str) or not source.strip():
        raise AssertionError("meta.source must be a non-empty string")

    zip_95014 = next((entry for entry in zips if entry.get("zip") == "95014"), None)
    if zip_95014 is None:
        raise AssertionError("ZCTA 95014 not found in data['zips']")

    biz_2014 = (zip_95014.get("biz") or {}).get("2014")
    if not isinstance(biz_2014, dict):
        raise AssertionError("ZCTA 95014 missing biz['2014'] record")
    if biz_2014.get("emp") is not None or biz_2014.get("payroll") is not None:
        raise AssertionError(
            "ZCTA 95014 biz['2014'] suppression check failed: "
            f"emp={biz_2014.get('emp')!r}, payroll={biz_2014.get('payroll')!r}"
        )

    return meta


def probe_endpoint(url: str, timeout: float) -> tuple[str, bool]:
    """Probe a single Census endpoint via HEAD (with GET fallback on HTTP 405).

    Returns (status_label, had_probe_error).
    """
    for method in ("HEAD", "GET"):
        req = urllib.request.Request(
            url,
            method=method,
            headers={"User-Agent": USER_AGENT},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", resp.getcode())
                if status == 200:
                    return "available (HTTP 200)", False
                return f"probe error / timeout (HTTP {status})", True
        except urllib.error.HTTPError as exc:
            if exc.code == 405 and method == "HEAD":
                continue
            if exc.code == 404:
                return "not yet released (HTTP 404)", False
            return f"probe error / timeout (HTTP {exc.code} {exc.reason})", True
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            return f"probe error / timeout ({reason})", True

    return "probe error / timeout (request did not complete)", True


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Validate local Bay Area property tax baseline JSON and probe next Census releases."
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="HTTP request timeout in seconds for each Census endpoint probe (default: 5.0)",
    )
    parser.add_argument(
        "--strict-network",
        action="store_true",
        help="Exit with code 1 if any network probe encounters an error or timeout.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    data_path = Path(__file__).resolve().parent.parent / "data" / "bay_area_property_tax.json"

    try:
        meta = validate_baseline(data_path)
    except (AssertionError, json.JSONDecodeError, OSError) as exc:
        print(f"Baseline validation FAILED: {exc}", file=sys.stderr)
        return 1

    print("Baseline validation PASSED:")
    print(f"  generatedAt: {meta['generatedAt']}")
    print(f"  zctaCount:   {meta['zctaCount']}")
    print(f"  counties:    {len(meta['counties'])}")
    print(f"  latest ACS:  {max(meta['years'])}")
    print(f"  latest ZBP:  {max(meta['bizYears'])}")
    print("  95014 2014 suppression: preserved (emp=None, payroll=None)")

    print("\nNext-release Census endpoint probes:")
    any_probe_error = False
    for label, url in RELEASE_ENDPOINTS:
        status_text, had_error = probe_endpoint(url, timeout=args.timeout)
        if had_error:
            any_probe_error = True
        print(f"  {label}: {status_text} [{url}]")

    if args.strict_network and any_probe_error:
        print("\nExiting with code 1 due to --strict-network and probe error(s).", file=sys.stderr)
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
