from __future__ import annotations

import argparse
import csv
import io
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
from zoneinfo import ZoneInfo

import matplotlib.pyplot as plt
import pandas as pd
import requests
from bs4 import BeautifulSoup


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
REPORTS_DIR = ROOT / "reports"
REPORT_ASSETS_DIR = REPORTS_DIR / "assets"
STATE_DIR = ROOT / "state"
STATE_PATH = STATE_DIR / "latest_state.json"

PETROLEUM_PAGE_URL = "https://www.eia.gov/petroleum/supply/weekly/"
NATURAL_GAS_PAGE_URL = "https://ir.eia.gov/ngs/ngs.html"
HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; PDS-EIA-Weekly-Watcher/1.0; +https://www.eia.gov/)"
}

PETROLEUM_SELECTED_PRODUCTS = [
    "Commercial (Excluding SPR)",
    "Total Motor Gasoline",
    "Distillate Fuel Oil",
    "Kerosene-Type Jet Fuel",
    "Propane/Propylene",
]

PETROLEUM_KEY_METRICS = [
    ("Crude Oil Production", "Domestic Production"),
    ("Refiner Inputs and Utilization", "Crude Oil Inputs"),
    ("Refiner Inputs and Utilization", "Percent Utilization"),
]

METRIC_FRIENDLY_LABELS = {
    "Crude Oil Production - Domestic Production": "U.S. crude oil production",
    "Refiner Inputs and Utilization - Crude Oil Inputs": "Refinery crude oil inputs",
    "Refiner Inputs and Utilization - Percent Utilization": "Refinery utilization rate",
}

METRIC_UNITS = {
    "Crude Oil Production - Domestic Production": "thousand barrels per day",
    "Refiner Inputs and Utilization - Crude Oil Inputs": "thousand barrels per day",
    "Refiner Inputs and Utilization - Percent Utilization": "percent of operable capacity",
}

NATURAL_GAS_SELECTED_REGIONS = [
    "East",
    "Midwest",
    "Mountain",
    "Pacific",
    "South Central",
    "Total",
]

CHART_STOCKS_PATH = REPORT_ASSETS_DIR / "petroleum_current_previous_yearago.png"
CHART_GAS_PATH = REPORT_ASSETS_DIR / "natural_gas_current_previous_yearago.png"


@dataclass
class ReleaseInfo:
    dataset: str
    week_ending: date
    release_date: date
    next_release_date: date | None
    page_url: str
    artifacts: dict[str, str]

    @property
    def release_slug(self) -> str:
        return self.release_date.isoformat()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Download and summarize the latest weekly EIA petroleum and natural gas updates."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-download the current release and rebuild outputs even if it matches the saved state.",
    )
    parser.add_argument(
        "--skip-download",
        action="store_true",
        help="Skip network downloads and rebuild outputs from the most recent local raw files.",
    )
    return parser.parse_args()


def ensure_directories() -> None:
    for directory in [RAW_DIR, PROCESSED_DIR, REPORTS_DIR, REPORT_ASSETS_DIR, STATE_DIR]:
        directory.mkdir(parents=True, exist_ok=True)


def create_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(HTTP_HEADERS)
    return session


def fetch_text(session: requests.Session, url: str, timeout: int = 45) -> str:
    response = session.get(url, timeout=timeout)
    response.raise_for_status()
    return response.text


def fetch_bytes(session: requests.Session, url: str, timeout: int = 60) -> bytes:
    response = session.get(url, timeout=timeout)
    response.raise_for_status()
    return response.content


def load_state() -> dict[str, Any]:
    if not STATE_PATH.exists():
        return {}
    return json.loads(STATE_PATH.read_text(encoding="utf-8"))


def save_state(state: dict[str, Any]) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")


def parse_human_date(raw_text: str) -> date:
    cleaned = raw_text.strip().replace("Sept.", "Sep.").replace("  ", " ")
    cleaned = cleaned.replace(".", ".")
    for fmt in ("%b. %d, %Y", "%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(cleaned, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Could not parse date from {raw_text!r}")


def normalize_label(text: str) -> str:
    return " ".join(text.replace("\xa0", " ").split()).strip()


def normalize_number(value: str) -> float | None:
    cleaned = normalize_label(value)
    if cleaned in {"", "– –", "--", "NA", "N/A"}:
        return None
    cleaned = cleaned.replace(",", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def load_cp1252_csv_rows(path: Path) -> list[list[str]]:
    text = path.read_bytes().decode("cp1252")
    return list(csv.reader(io.StringIO(text)))


def discover_petroleum_release(session: requests.Session) -> tuple[ReleaseInfo, str]:
    html = fetch_text(session, PETROLEUM_PAGE_URL)
    soup = BeautifulSoup(html, "html.parser")
    release_box = soup.select_one(".release-dates")
    if release_box is None:
        raise RuntimeError("Could not find the petroleum release banner on the EIA page.")

    release_text = " ".join(release_box.get_text(" ", strip=True).split())
    week_match = re.search(r"Data for week ending ([A-Za-z]{3,}\.? \d{1,2}, \d{4})", release_text)
    release_match = re.search(r"Release Date:\s*([A-Za-z]{3,}\.? \d{1,2}, \d{4})", release_text)
    next_match = re.search(r"Next Release Date:\s*([A-Za-z]{3,}\.? \d{1,2}, \d{4})", release_text)
    if week_match is None or release_match is None:
        raise RuntimeError("Could not parse petroleum week-ending or release date.")

    artifacts = {
        "weekly_page_html": PETROLEUM_PAGE_URL,
        "full_report_pdf": urljoin(PETROLEUM_PAGE_URL, "./pdf/wpsrall.pdf"),
        "highlights_pdf": "https://ir.eia.gov/wpsr/wpsrsummary.pdf",
        "overview_pdf": "https://ir.eia.gov/wpsr/overview.pdf",
        "table1_csv": "https://ir.eia.gov/wpsr/table1.csv",
        "table9_csv": "https://ir.eia.gov/wpsr/table9.csv",
        "table14_csv": "https://ir.eia.gov/wpsr/table14.csv",
    }

    return (
        ReleaseInfo(
            dataset="petroleum",
            week_ending=parse_human_date(week_match.group(1)),
            release_date=parse_human_date(release_match.group(1)),
            next_release_date=parse_human_date(next_match.group(1)) if next_match else None,
            page_url=PETROLEUM_PAGE_URL,
            artifacts=artifacts,
        ),
        html,
    )


def discover_natural_gas_release(session: requests.Session) -> tuple[ReleaseInfo, str]:
    html = fetch_text(session, NATURAL_GAS_PAGE_URL)
    text = " ".join(BeautifulSoup(html, "html.parser").get_text(" ", strip=True).split())

    week_match = re.search(r"week ending ([A-Za-z]{3,} \d{1,2}, \d{4}) \| Released:", text, flags=re.IGNORECASE)
    release_match = re.search(r"Released: ([A-Za-z]{3,} \d{1,2}, \d{4}) at", text)
    next_match = re.search(r"Next Release: ([A-Za-z]{3,} \d{1,2}, \d{4})", text)
    if week_match is None or release_match is None:
        raise RuntimeError("Could not parse natural gas week-ending or release date.")

    artifacts = {
        "weekly_page_html": NATURAL_GAS_PAGE_URL,
        "summary_text": urljoin(NATURAL_GAS_PAGE_URL, "/ngs/wngsr.txt"),
        "storage_csv": urljoin(NATURAL_GAS_PAGE_URL, "/ngs/wngsr.csv"),
        "storage_json": urljoin(NATURAL_GAS_PAGE_URL, "/ngs/wngsr.json"),
        "history_xls": urljoin(NATURAL_GAS_PAGE_URL, "/ngs/ngshistory.xls"),
        "stats_xls": urljoin(NATURAL_GAS_PAGE_URL, "/ngs/ngsstats.xls"),
    }

    return (
        ReleaseInfo(
            dataset="natural_gas",
            week_ending=parse_human_date(week_match.group(1)),
            release_date=parse_human_date(release_match.group(1)),
            next_release_date=parse_human_date(next_match.group(1)) if next_match else None,
            page_url=NATURAL_GAS_PAGE_URL,
            artifacts=artifacts,
        ),
        html,
    )


def release_dir(info: ReleaseInfo) -> Path:
    return RAW_DIR / info.dataset / info.release_slug


def should_refresh(info: ReleaseInfo, state: dict[str, Any], force: bool) -> bool:
    if force:
        return True
    saved = state.get(info.dataset, {})
    return saved.get("release_date") != info.release_date.isoformat()


def artifact_filename(artifact_name: str, artifact_url: str) -> str:
    if artifact_name == "weekly_page_html":
        return "weekly_page.html"
    return artifact_url.rstrip("/").split("/")[-1]


def download_release(
    session: requests.Session, info: ReleaseInfo, page_html: str, refresh: bool
) -> Path:
    target_dir = release_dir(info)
    target_dir.mkdir(parents=True, exist_ok=True)

    if refresh:
        print(f"[{info.dataset}] Downloading release dated {info.release_date.isoformat()} ...")
        (target_dir / "weekly_page.html").write_text(page_html, encoding="utf-8")
        for artifact_name, artifact_url in info.artifacts.items():
            if artifact_name == "weekly_page_html":
                continue
            output_path = target_dir / artifact_filename(artifact_name, artifact_url)
            output_path.write_bytes(fetch_bytes(session, artifact_url))
    else:
        print(f"[{info.dataset}] Current release already downloaded; reusing local files.")

    manifest_path = target_dir / "manifest.json"
    existing_manifest: dict[str, Any] = {}
    if manifest_path.exists():
        existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

    if refresh:
        downloaded_at_utc = datetime.now(timezone.utc).isoformat()
    else:
        downloaded_at_utc = existing_manifest.get("downloaded_at_utc")
        if downloaded_at_utc is None:
            downloaded_at_utc = datetime.fromtimestamp(target_dir.stat().st_mtime, tz=timezone.utc).isoformat()

    manifest = {
        "dataset": info.dataset,
        "week_ending": info.week_ending.isoformat(),
        "release_date": info.release_date.isoformat(),
        "next_release_date": info.next_release_date.isoformat() if info.next_release_date else None,
        "page_url": info.page_url,
        "artifacts": info.artifacts,
        "downloaded_at_utc": downloaded_at_utc,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return target_dir


def latest_release_dir(dataset: str) -> Path:
    candidates = sorted((RAW_DIR / dataset).glob("*"))
    if not candidates:
        raise FileNotFoundError(f"No local raw data found for dataset {dataset!r}.")
    return candidates[-1]


def parse_petroleum_table1(path: Path) -> pd.DataFrame:
    rows = load_cp1252_csv_rows(path)
    header = [
        "product",
        "current_million_barrels",
        "previous_week_million_barrels",
        "difference_million_barrels",
        "percent_change",
        "year_ago_million_barrels",
        "difference_vs_year_ago_million_barrels",
        "percent_change_vs_year_ago",
    ]
    body_rows: list[list[str]] = []
    for row in rows[1:]:
        if row and row[0] == "STUB_1":
            break
        if not row or not normalize_label(row[0]):
            continue
        body_rows.append(row[:8])

    df = pd.DataFrame(body_rows, columns=header)
    for column in header[1:]:
        df[column] = df[column].map(normalize_number)
    df["product"] = df["product"].map(normalize_label)
    return df


def parse_petroleum_table9(path: Path) -> pd.DataFrame:
    rows = load_cp1252_csv_rows(path)
    header = [
        "category",
        "metric",
        "current_week",
        "previous_week",
        "year_ago_week",
        "two_years_ago_week",
        "current_four_week_average",
        "year_ago_four_week_average",
    ]
    df = pd.DataFrame(rows[1:], columns=header)
    df["category"] = df["category"].map(lambda value: normalize_label(value).rstrip())
    df["metric"] = df["metric"].map(lambda value: normalize_label(value).rstrip())
    for column in header[2:]:
        df[column] = df[column].map(normalize_number)
    return df


def parse_natural_gas_storage(path: Path) -> tuple[pd.DataFrame, dict[str, str]]:
    text = path.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    release_line = lines[2] if len(lines) > 2 else ""
    next_release_line = lines[3] if len(lines) > 3 else ""
    metadata = {
        "release_line": release_line,
        "next_release_line": next_release_line,
    }

    rows = list(csv.reader(io.StringIO(text)))
    data_rows: list[dict[str, Any]] = []
    for row in rows[7:]:
        if not row:
            continue
        region = normalize_label(row[0])
        if region.startswith("Note:"):
            break
        if not region:
            continue
        data_rows.append(
            {
                "region": region,
                "current_bcf": normalize_number(row[1]),
                "previous_week_bcf": normalize_number(row[4]),
                "net_change_bcf": normalize_number(row[7]),
                "implied_flow_bcf": normalize_number(row[10]),
                "year_ago_bcf": normalize_number(row[13]),
                "percent_change_vs_year_ago": normalize_number(row[16]),
                "five_year_average_bcf": normalize_number(row[19]),
                "percent_change_vs_five_year_average": normalize_number(row[22]),
            }
        )

    return pd.DataFrame(data_rows), metadata


def extract_petroleum_key_metrics(table9_df: pd.DataFrame) -> pd.DataFrame:
    wanted_pairs = {(category, metric) for category, metric in PETROLEUM_KEY_METRICS}
    mask = table9_df.apply(lambda row: (row["category"], row["metric"]) in wanted_pairs, axis=1)
    metrics_df = table9_df.loc[mask].copy()
    metrics_df["label"] = metrics_df["category"] + " - " + metrics_df["metric"]
    return metrics_df[
        [
            "label",
            "category",
            "metric",
            "current_week",
            "previous_week",
            "year_ago_week",
            "current_four_week_average",
            "year_ago_four_week_average",
        ]
    ].reset_index(drop=True)


def save_petroleum_chart(table1_df: pd.DataFrame) -> None:
    plot_df = table1_df[table1_df["product"].isin(PETROLEUM_SELECTED_PRODUCTS)].copy()
    plot_df = plot_df.sort_values("current_million_barrels", ascending=True)

    plt.style.use("seaborn-v0_8-whitegrid")
    fig, ax = plt.subplots(figsize=(10, 5.2))
    positions = range(len(plot_df))
    ax.barh(
        [position - 0.24 for position in positions],
        plot_df["current_million_barrels"],
        height=0.22,
        label="Current week",
        color="#1f77b4",
    )
    ax.barh(
        positions,
        plot_df["previous_week_million_barrels"],
        height=0.22,
        label="Previous week",
        color="#2ca02c",
    )
    ax.barh(
        [position + 0.24 for position in positions],
        plot_df["year_ago_million_barrels"],
        height=0.22,
        label="Same week one year ago",
        color="#ff7f0e",
    )
    ax.set_yticks(list(positions))
    ax.set_yticklabels(plot_df["product"])
    ax.set_xlabel("Million barrels")
    ax.set_title("Weekly Petroleum Stocks: Current vs Previous Week vs One Year Ago")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHART_STOCKS_PATH, dpi=180, bbox_inches="tight")
    plt.close(fig)


def save_natural_gas_chart(storage_df: pd.DataFrame) -> None:
    plot_df = storage_df[storage_df["region"].isin(NATURAL_GAS_SELECTED_REGIONS)].copy()
    plot_df = plot_df.sort_values("current_bcf", ascending=True)

    plt.style.use("seaborn-v0_8-whitegrid")
    fig, ax = plt.subplots(figsize=(10, 5.2))
    positions = range(len(plot_df))
    ax.barh(
        [position - 0.24 for position in positions],
        plot_df["current_bcf"],
        height=0.22,
        label="Current week",
        color="#2ca02c",
    )
    ax.barh(
        positions,
        plot_df["previous_week_bcf"],
        height=0.22,
        label="Previous week",
        color="#1f77b4",
    )
    ax.barh(
        [position + 0.24 for position in positions],
        plot_df["year_ago_bcf"],
        height=0.22,
        label="Same week one year ago",
        color="#ff7f0e",
    )
    ax.set_yticks(list(positions))
    ax.set_yticklabels(plot_df["region"])
    ax.set_xlabel("Billion cubic feet (Bcf)")
    ax.set_title("Weekly Natural Gas Storage: Current vs Previous Week vs One Year Ago")
    ax.legend()
    fig.tight_layout()
    fig.savefig(CHART_GAS_PATH, dpi=180, bbox_inches="tight")
    plt.close(fig)


def write_processed_outputs(
    petroleum_table1_df: pd.DataFrame,
    petroleum_metrics_df: pd.DataFrame,
    natural_gas_df: pd.DataFrame,
) -> None:
    petroleum_table1_df.to_csv(PROCESSED_DIR / "petroleum_table1_stocks_latest.csv", index=False)
    petroleum_metrics_df.to_csv(PROCESSED_DIR / "petroleum_table9_key_metrics_latest.csv", index=False)
    natural_gas_df.to_csv(PROCESSED_DIR / "natural_gas_storage_latest.csv", index=False)


def format_iso_date(value: date | None) -> str:
    return value.isoformat() if value else "unknown"


def format_report_date(value: date | None) -> str:
    return value.strftime("%B %d, %Y") if value else "Unknown"


def html_table(df: pd.DataFrame, rows: int = 10) -> str:
    preview = df.head(rows).copy()
    for column in preview.columns:
        if pd.api.types.is_numeric_dtype(preview[column]):
            preview[column] = preview[column].map(format_number_for_html)
    return preview.to_html(index=False, classes="dataframe", border=0)


def format_ist_timestamp(value: datetime) -> str:
    ist_time = value.astimezone(ZoneInfo("Asia/Kolkata"))
    return ist_time.strftime("%Y-%m-%d %H:%M:%S IST")


def format_number_for_html(value: Any) -> str:
    if value is None or pd.isna(value):
        return ""
    numeric = float(value)
    if abs(numeric - round(numeric)) < 1e-9:
        return f"{numeric:,.0f}"
    return f"{numeric:,.1f}"


def manifest_download_time(path: Path) -> datetime:
    manifest = json.loads(path.read_text(encoding="utf-8"))
    downloaded = manifest.get("downloaded_at_utc")
    if downloaded:
        return datetime.fromisoformat(downloaded)
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)


def make_display_tables(
    petroleum_table1_df: pd.DataFrame,
    petroleum_metrics_df: pd.DataFrame,
    natural_gas_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    petroleum_display_df = petroleum_table1_df.rename(
        columns={
            "product": "Product",
            "current_million_barrels": "Current stock (million barrels)",
            "previous_week_million_barrels": "Previous week (million barrels)",
            "difference_million_barrels": "Weekly change (million barrels)",
            "percent_change": "Weekly change (%)",
            "year_ago_million_barrels": "Year-ago level (million barrels)",
            "difference_vs_year_ago_million_barrels": "Change vs year ago (million barrels)",
            "percent_change_vs_year_ago": "Change vs year ago (%)",
        }
    )
    metrics_source_df = petroleum_metrics_df.copy()
    metrics_source_df["friendly_label"] = metrics_source_df["label"].map(
        lambda value: METRIC_FRIENDLY_LABELS.get(value, value)
    )
    metrics_source_df["unit"] = metrics_source_df["label"].map(
        lambda value: METRIC_UNITS.get(value, "see source release")
    )
    metrics_display_df = metrics_source_df.rename(
        columns={
            "friendly_label": "Metric",
            "unit": "Unit",
            "current_week": "Current week",
            "previous_week": "Previous week",
            "year_ago_week": "Same week one year ago",
            "current_four_week_average": "Current 4-week average",
            "year_ago_four_week_average": "4-week average one year ago",
        }
    )[
        [
            "Metric",
            "Unit",
            "Current week",
            "Previous week",
            "Same week one year ago",
            "Current 4-week average",
            "4-week average one year ago",
        ]
    ]
    gas_display_df = natural_gas_df.rename(
        columns={
            "region": "Region",
            "current_bcf": "Current storage (billion cubic feet)",
            "previous_week_bcf": "Previous week (billion cubic feet)",
            "net_change_bcf": "Weekly net change (billion cubic feet)",
            "year_ago_bcf": "Same week one year ago (billion cubic feet)",
            "percent_change_vs_year_ago": "Change vs year ago (%)",
            "five_year_average_bcf": "Five-year average (billion cubic feet)",
            "percent_change_vs_five_year_average": "Change vs five-year average (%)",
        }
    )[
        [
            "Region",
            "Current storage (billion cubic feet)",
            "Previous week (billion cubic feet)",
            "Weekly net change (billion cubic feet)",
            "Same week one year ago (billion cubic feet)",
            "Five-year average (billion cubic feet)",
            "Change vs year ago (%)",
            "Change vs five-year average (%)",
        ]
    ]
    return petroleum_display_df, metrics_display_df, gas_display_df


def write_html_report(
    petroleum_info: ReleaseInfo,
    natural_gas_info: ReleaseInfo,
    petroleum_table1_df: pd.DataFrame,
    petroleum_metrics_df: pd.DataFrame,
    natural_gas_df: pd.DataFrame,
    ran_at: datetime,
    data_retrieved_at: datetime,
) -> Path:
    selected_petroleum_df = petroleum_table1_df[
        petroleum_table1_df["product"].isin(PETROLEUM_SELECTED_PRODUCTS)
    ].copy()
    selected_gas_df = natural_gas_df[natural_gas_df["region"].isin(NATURAL_GAS_SELECTED_REGIONS)].copy()
    petroleum_display_df, metrics_display_df, gas_display_df = make_display_tables(
        selected_petroleum_df,
        petroleum_metrics_df,
        selected_gas_df,
    )

    report_path = REPORTS_DIR / "eia_weekly_summary.html"
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>EIA Weekly Energy Watcher</title>
  <style>
    :root {{
      --ink: #17324d;
      --blue: #1f77b4;
      --green: #2ca02c;
      --orange: #ff7f0e;
      --surface: #ffffff;
      --muted: #5c6b7a;
      --line: #d7e0e7;
      --bg: linear-gradient(180deg, #eef5fb 0%, #f8fbfd 100%);
    }}
    body {{
      margin: 0;
      font-family: "Avenir Next", "Segoe UI", sans-serif;
      background: var(--bg);
      color: var(--ink);
    }}
    main {{
      max-width: 1120px;
      margin: 0 auto;
      padding: 32px 20px 48px;
    }}
    h1, h2 {{
      margin-bottom: 0.35em;
    }}
    p {{
      line-height: 1.55;
      color: var(--muted);
    }}
    .hero {{
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 20px;
      padding: 24px 28px;
      box-shadow: 0 16px 40px rgba(19, 50, 77, 0.08);
    }}
    .hero-meta {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 14px;
      margin-top: 18px;
    }}
    .hero-pill {{
      background: #f4f8fc;
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 14px 16px;
    }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
      gap: 18px;
      margin: 24px 0;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 18px;
      padding: 18px 20px;
      box-shadow: 0 12px 28px rgba(19, 50, 77, 0.05);
    }}
    .card h3 {{
      margin-top: 0;
      margin-bottom: 0.5em;
    }}
    .label {{
      font-size: 0.84rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }}
    .value {{
      font-size: 1.2rem;
      font-weight: 700;
      color: var(--ink);
      margin-top: 0.2em;
    }}
    .panel {{
      margin-top: 28px;
      background: var(--surface);
      border: 1px solid var(--line);
      border-radius: 20px;
      padding: 22px;
      box-shadow: 0 14px 30px rgba(19, 50, 77, 0.06);
    }}
    .panel img {{
      width: 100%;
      border-radius: 14px;
      border: 1px solid var(--line);
      background: #fff;
    }}
    .panel h2 {{
      margin-top: 0;
    }}
    .table-wrap {{
      overflow-x: auto;
      border: 1px solid var(--line);
      border-radius: 16px;
      background: #fff;
    }}
    .dataframe {{
      width: 100%;
      border-collapse: collapse;
      min-width: 820px;
      font-size: 0.88rem;
    }}
    .dataframe th, .dataframe td {{
      border-bottom: 1px solid var(--line);
      padding: 9px 10px;
      text-align: left;
      white-space: nowrap;
      vertical-align: top;
    }}
    .dataframe thead th {{
      background: #f3f7fb;
    }}
    .dataframe th:first-child,
    .dataframe td:first-child {{
      white-space: normal;
      min-width: 170px;
    }}
    code {{
      background: #eef3f8;
      padding: 2px 6px;
      border-radius: 6px;
    }}
    .caption {{
      margin-top: 0;
      margin-bottom: 16px;
    }}
    .note {{
      font-size: 0.92rem;
      color: var(--muted);
    }}
    footer {{
      margin-top: 28px;
      padding: 16px 4px 0;
      color: var(--muted);
      font-size: 0.92rem;
    }}
  </style>
</head>
<body>
  <main>
    <section class="hero">
      <h1>EIA Weekly Energy Watcher</h1>
      <p>
        This page gives a quick, readable summary of the latest official U.S. Energy Information Administration weekly
        petroleum and natural gas releases. It highlights when the data was published, what changed this week, and the
        latest cleaned tables behind the charts.
      </p>
      <section class="hero-meta">
        <div class="hero-pill">
          <div class="label">Report refreshed at (IST)</div>
          <div class="value">{format_ist_timestamp(ran_at)}</div>
        </div>
        <div class="hero-pill">
          <div class="label">Latest source data downloaded at (IST)</div>
          <div class="value">{format_ist_timestamp(data_retrieved_at)}</div>
        </div>
      </section>
    </section>

    <section class="grid">
      <article class="card">
        <h3>Petroleum weekly release</h3>
        <div class="label">Data week ending</div>
        <div class="value">{format_report_date(petroleum_info.week_ending)}</div>
        <div class="label" style="margin-top: 12px;">Published by EIA</div>
        <div class="value">{format_report_date(petroleum_info.release_date)}</div>
        <div class="label" style="margin-top: 12px;">Next expected release</div>
        <div class="value">{format_report_date(petroleum_info.next_release_date)}</div>
      </article>
      <article class="card">
        <h3>Natural gas weekly release</h3>
        <div class="label">Data week ending</div>
        <div class="value">{format_report_date(natural_gas_info.week_ending)}</div>
        <div class="label" style="margin-top: 12px;">Published by EIA</div>
        <div class="value">{format_report_date(natural_gas_info.release_date)}</div>
        <div class="label" style="margin-top: 12px;">Next expected release</div>
        <div class="value">{format_report_date(natural_gas_info.next_release_date)}</div>
      </article>
      <article class="card">
        <h3>What happens behind the scenes</h3>
        <p>
          A small watcher script checks the official EIA release pages, downloads new files only when a fresh weekly
          release appears, and then rebuilds this summary automatically.
        </p>
      </article>
    </section>

    <section class="panel">
      <h2>Petroleum stocks: this week, last week, and last year</h2>
      <p class="caption">
        This chart helps you quickly compare the latest petroleum stock levels with last week and with the same
        reporting week one year ago.
      </p>
      <img src="assets/{CHART_STOCKS_PATH.name}" alt="Petroleum weekly stocks chart">
    </section>

    <section class="panel">
      <h2>Natural gas storage: this week, last week, and last year</h2>
      <p class="caption">
        This chart shows how current natural gas storage compares with last week and with the same week one year ago
        across the major reporting regions.
      </p>
      <img src="assets/{CHART_GAS_PATH.name}" alt="Natural gas storage chart">
    </section>

    <section class="panel">
      <h2>Petroleum stocks table</h2>
      <p class="caption">
        This table summarizes major petroleum product groups from the latest weekly petroleum release. Each stock or
        change value is measured in <strong>million barrels</strong>.
      </p>
      <p class="note">Tip: on a smaller screen, you may need to scroll horizontally to see all columns.</p>
      <div class="table-wrap">
        {html_table(petroleum_display_df)}
      </div>
    </section>

    <section class="panel">
      <h2>Selected petroleum operating indicators</h2>
      <p class="caption">
        These are a few high-signal operating indicators from the broader petroleum report. The
        <strong>Unit</strong> column stays visible because not every metric uses the same scale.
      </p>
      <p class="note">This section mixes production, refinery input, and refinery utilization metrics, so the unit column matters.</p>
      <div class="table-wrap">
        {html_table(metrics_display_df)}
      </div>
    </section>

    <section class="panel">
      <h2>Natural gas storage table</h2>
      <p class="caption">
        This table summarizes the latest natural gas storage release by reporting region. All storage values are shown
        in <strong>billion cubic feet</strong>.
      </p>
      <p class="note">You can read down the table region by region, or scan across to compare the current week with last week and last year.</p>
      <div class="table-wrap">
        {html_table(gas_display_df)}
      </div>
    </section>
    <footer>
      Source: official weekly releases published by the U.S. Energy Information Administration (EIA).
    </footer>
  </main>
</body>
</html>
"""
    report_path.write_text(html, encoding="utf-8")
    return report_path


def summarize_release(info: ReleaseInfo) -> dict[str, Any]:
    return {
        "release_date": info.release_date.isoformat(),
        "week_ending": info.week_ending.isoformat(),
        "next_release_date": info.next_release_date.isoformat() if info.next_release_date else None,
    }


def main() -> None:
    args = parse_args()
    ensure_directories()
    state = load_state()
    session = create_session()

    if args.skip_download:
        print("Skipping network downloads and rebuilding outputs from local raw files.")
        petroleum_dir = latest_release_dir("petroleum")
        natural_gas_dir = latest_release_dir("natural_gas")

        petroleum_manifest = json.loads((petroleum_dir / "manifest.json").read_text(encoding="utf-8"))
        natural_gas_manifest = json.loads((natural_gas_dir / "manifest.json").read_text(encoding="utf-8"))

        petroleum_info = ReleaseInfo(
            dataset="petroleum",
            week_ending=date.fromisoformat(petroleum_manifest["week_ending"]),
            release_date=date.fromisoformat(petroleum_manifest["release_date"]),
            next_release_date=date.fromisoformat(petroleum_manifest["next_release_date"])
            if petroleum_manifest["next_release_date"]
            else None,
            page_url=petroleum_manifest["page_url"],
            artifacts=petroleum_manifest["artifacts"],
        )
        natural_gas_info = ReleaseInfo(
            dataset="natural_gas",
            week_ending=date.fromisoformat(natural_gas_manifest["week_ending"]),
            release_date=date.fromisoformat(natural_gas_manifest["release_date"]),
            next_release_date=date.fromisoformat(natural_gas_manifest["next_release_date"])
            if natural_gas_manifest["next_release_date"]
            else None,
            page_url=natural_gas_manifest["page_url"],
            artifacts=natural_gas_manifest["artifacts"],
        )
    else:
        petroleum_info, petroleum_html = discover_petroleum_release(session)
        natural_gas_info, natural_gas_html = discover_natural_gas_release(session)

        petroleum_dir = download_release(
            session=session,
            info=petroleum_info,
            page_html=petroleum_html,
            refresh=should_refresh(petroleum_info, state, args.force),
        )
        natural_gas_dir = download_release(
            session=session,
            info=natural_gas_info,
            page_html=natural_gas_html,
            refresh=should_refresh(natural_gas_info, state, args.force),
        )

    petroleum_table1_df = parse_petroleum_table1(petroleum_dir / "table1.csv")
    petroleum_table9_df = parse_petroleum_table9(petroleum_dir / "table9.csv")
    petroleum_metrics_df = extract_petroleum_key_metrics(petroleum_table9_df)
    natural_gas_df, _ = parse_natural_gas_storage(natural_gas_dir / "wngsr.csv")

    write_processed_outputs(petroleum_table1_df, petroleum_metrics_df, natural_gas_df)
    save_petroleum_chart(petroleum_table1_df)
    save_natural_gas_chart(natural_gas_df)
    petroleum_downloaded_at = manifest_download_time(petroleum_dir / "manifest.json")
    natural_gas_downloaded_at = manifest_download_time(natural_gas_dir / "manifest.json")
    data_retrieved_at = max(petroleum_downloaded_at, natural_gas_downloaded_at)
    report_path = write_html_report(
        petroleum_info=petroleum_info,
        natural_gas_info=natural_gas_info,
        petroleum_table1_df=petroleum_table1_df,
        petroleum_metrics_df=petroleum_metrics_df,
        natural_gas_df=natural_gas_df,
        ran_at=datetime.now(timezone.utc),
        data_retrieved_at=data_retrieved_at,
    )

    state["petroleum"] = summarize_release(petroleum_info)
    state["natural_gas"] = summarize_release(natural_gas_info)
    save_state(state)

    print("\nOutputs ready:")
    print(f"- Report: {report_path}")
    print(f"- Processed petroleum stocks: {PROCESSED_DIR / 'petroleum_table1_stocks_latest.csv'}")
    print(f"- Processed petroleum metrics: {PROCESSED_DIR / 'petroleum_table9_key_metrics_latest.csv'}")
    print(f"- Processed natural gas storage: {PROCESSED_DIR / 'natural_gas_storage_latest.csv'}")
    print(f"- State file: {STATE_PATH}")


if __name__ == "__main__":
    main()
