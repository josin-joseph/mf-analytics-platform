"""Fetch current and historical NAV series from the mfapi.in public API."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import requests


ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw"
SUMMARY = ROOT / "reports" / "live_nav_fetch_summary.csv"
DEFAULT_SCHEMES = {
    "HDFC_Top_100_Direct": "125497",
    "SBI_Bluechip": "119551",
    "ICICI_Bluechip": "120503",
    "Nippon_Large_Cap": "118632",
    "Axis_Bluechip": "119092",
    "Kotak_Bluechip": "120841",
}


def fetch_scheme(session: requests.Session, label: str, scheme_code: str) -> dict[str, object]:
    """Fetch and save one mfapi.in scheme NAV history and metadata."""
    url = f"https://api.mfapi.in/mf/{scheme_code}"
    response = session.get(url, timeout=30)
    response.raise_for_status()
    payload = response.json()
    records = payload.get("data")
    if not isinstance(records, list) or not records:
        raise ValueError(f"API response for {scheme_code} has no NAV records")

    frame = pd.DataFrame(records)
    required = {"date", "nav"}
    if not required.issubset(frame.columns):
        raise ValueError(f"API response for {scheme_code} is missing {required - set(frame.columns)}")
    frame["amfi_code"] = str(scheme_code)
    frame["date"] = pd.to_datetime(frame["date"], format="%d-%m-%Y", errors="coerce")
    frame["nav"] = pd.to_numeric(frame["nav"], errors="coerce")
    frame = frame[["amfi_code", "date", "nav"]].dropna(subset=["date", "nav"])
    frame["date"] = frame["date"].dt.strftime("%Y-%m-%d")

    RAW.mkdir(parents=True, exist_ok=True)
    output = RAW / f"live_nav_{scheme_code}.csv"
    frame.to_csv(output, index=False)
    print(f"{label} ({scheme_code}): {len(frame):,} NAV rows -> {output.relative_to(ROOT)}")
    metadata = payload.get("meta") or {}
    api_name = str(metadata.get("scheme_name", ""))
    api_fund_house = str(metadata.get("fund_house", ""))
    normalized_api_name = api_name.casefold()
    normalized_label = label.replace("_", " ").casefold()
    # Compare key words from the requested scheme label with mfapi's authoritative name.
    name_matches = all(word in normalized_api_name for word in normalized_label.split())
    print(f"  API reports: {api_fund_house} | {api_name}")
    if not name_matches:
        print("  WARNING: requested label and API scheme name do not match")
    return {
        "requested_label": label.replace("_", " "),
        "amfi_code": str(scheme_code),
        "api_fund_house": api_fund_house,
        "api_scheme_name": api_name,
        "nav_rows": len(frame),
        "first_nav_date": frame["date"].min(),
        "last_nav_date": frame["date"].max(),
        "name_match": name_matches,
        "raw_csv": output.relative_to(ROOT).as_posix(),
    }


def main() -> None:
    """Fetch the requested scheme series and write a fetch summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codes", nargs="*", help="Optional AMFI scheme codes; defaults to the six Day 1 schemes")
    args = parser.parse_args()

    schemes = DEFAULT_SCHEMES
    if args.codes:
        schemes = {f"scheme_{code}": str(code) for code in args.codes}

    with requests.Session() as session:
        session.headers.update({"User-Agent": "MF-Analytics-Capstone/1.0"})
        results = [fetch_scheme(session, label, code) for label, code in schemes.items()]

    SUMMARY.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(results).to_csv(SUMMARY, index=False)
    mismatches = [row for row in results if not row["name_match"]]
    if mismatches:
        report = ROOT / "reports" / "data_quality_summary.md"
        with report.open("a", encoding="utf-8") as handle:
            handle.write("\n## Live NAV API metadata check\n")
            handle.write(
                "- mfapi.in returned scheme names that differ from several requested labels/codes. "
                "Use `reports/live_nav_fetch_summary.csv` to map each requested label to the API's actual metadata; "
                "do not rely on the filename label as the scheme identity.\n"
            )
            for row in mismatches:
                handle.write(
                    f"- Code `{row['amfi_code']}` requested as `{row['requested_label']}`; "
                    f"API reports `{row['api_fund_house']} — {row['api_scheme_name']}`.\n"
                )
    print(f"Wrote {SUMMARY.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
