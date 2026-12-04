"""Build the 18-page capstone report from checked project outputs."""

from __future__ import annotations

from pathlib import Path
import textwrap

import matplotlib.image as mpimg
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "Final_Report.pdf"
NAV = ROOT / "data" / "processed" / "02_nav_history.csv"
MASTER = ROOT / "data" / "processed" / "01_fund_master.csv"
AUM = ROOT / "data" / "processed" / "03_aum_by_fund_house.csv"
SIP = ROOT / "data" / "processed" / "04_monthly_sip_inflows.csv"
FOLIO = ROOT / "data" / "processed" / "06_industry_folio_count.csv"
TX = ROOT / "data" / "processed" / "08_investor_transactions.csv"

NAV_CHARTS = ROOT / "reports" / "eda_charts"
DASH = ROOT / "dashboard" / "pages"
BLUE = "#123B66"
GREEN = "#00A884"
INK = "#1C2B39"
MUTED = "#5B6B79"
PALE = "#EAF1F7"


def frame(title: str, kicker: str = "BLUESTOCK FINTECH  /  MUTUAL FUND ANALYTICS") -> tuple[plt.Figure, plt.Axes]:
    """Create a landscape report page with a consistent header and footer."""
    fig, ax = plt.subplots(figsize=(11, 8.5))
    fig.subplots_adjust(left=0.075, right=0.925, top=0.87, bottom=0.11)
    ax.axis("off")
    fig.text(0.075, 0.94, kicker, fontsize=8, color=GREEN, weight="bold")
    fig.text(0.075, 0.89, title, fontsize=21, color=BLUE, weight="bold")
    fig.add_artist(plt.Line2D([0.075, 0.925], [0.865, 0.865], color=GREEN, linewidth=1.6))
    fig.text(0.075, 0.045, "Mutual Fund Analytics Capstone  |  December 2026", fontsize=8, color=MUTED)
    return fig, ax


def paragraph(ax: plt.Axes, text: str, x: float, y: float, width: int = 104, size: float = 11.2,
              color: str = INK, line_gap: float = 0.038, weight: str = "normal") -> float:
    """Draw a wrapped paragraph in axes coordinates and return its ending y."""
    lines = textwrap.wrap(text, width=width, break_long_words=False, break_on_hyphens=False)
    ax.text(x, y, "\n".join(lines), transform=ax.transAxes, va="top", ha="left",
            fontsize=size, color=color, weight=weight, linespacing=1.34)
    return y - line_gap * len(lines)


def bullet_block(ax: plt.Axes, items: list[str], x: float, y: float, width: int = 99,
                 size: float = 10.8, gap: float = 0.02) -> float:
    """Draw a compact list of wrapped bullet statements."""
    for item in items:
        y = paragraph(ax, "•  " + item, x, y, width=width, size=size, line_gap=0.035)
        y -= gap
    return y


def image_page(pdf: PdfPages, title: str, paths: list[Path], captions: list[str], note: str = "") -> None:
    """Add chart images with captions and an interpretation note."""
    fig, ax = frame(title)
    ax.set_position([0.075, 0.16, 0.85, 0.65])
    if len(paths) == 1:
        ax.imshow(mpimg.imread(paths[0]))
        ax.set_title(captions[0], fontsize=11, color=INK, pad=8)
    else:
        ax.axis("off")
        for i, (path, caption) in enumerate(zip(paths, captions)):
            sub = fig.add_axes([0.085 + i * 0.43, 0.25, 0.405, 0.46])
            sub.imshow(mpimg.imread(path))
            sub.set_title(caption, fontsize=10, color=INK, pad=6)
            sub.axis("off")
    if note:
        fig.text(0.08, 0.13, note, fontsize=8.3, color=MUTED, wrap=True)
    pdf.savefig(fig, dpi=150)
    plt.close(fig)


def text_page(pdf: PdfPages, title: str, sections: list[tuple[str, str | list[str]]], note: str = "") -> None:
    """Add a formatted text page with section headings and evidence."""
    fig, ax = frame(title)
    y = 0.96
    for heading, body in sections:
        ax.text(0.0, y, heading, transform=ax.transAxes, va="top", fontsize=13.3,
                color=GREEN, weight="bold")
        y -= 0.06
        if isinstance(body, list):
            y = bullet_block(ax, body, 0.015, y, width=104, size=10.7)
        else:
            y = paragraph(ax, body, 0.015, y, width=105, size=10.8)
        y -= 0.045
    if note:
        fig.text(0.075, 0.115, note, fontsize=8.2, color=MUTED, wrap=True)
    pdf.savefig(fig, dpi=150)
    plt.close(fig)


def cover(pdf: PdfPages) -> None:
    """Create the report's branded cover page."""
    fig, ax = plt.subplots(figsize=(11, 8.5))
    fig.patch.set_facecolor(BLUE)
    ax.set_facecolor(BLUE)
    ax.axis("off")
    # Decorative editable vector curves suggest NAV paths without implying results.
    ax.plot([0.06, 0.20, 0.35, 0.49, 0.63, 0.78, 0.94],
            [0.24, 0.30, 0.27, 0.43, 0.48, 0.57, 0.69], transform=ax.transAxes,
            color=GREEN, linewidth=3, alpha=0.85)
    ax.plot([0.06, 0.20, 0.35, 0.49, 0.63, 0.78, 0.94],
            [0.18, 0.23, 0.32, 0.29, 0.38, 0.41, 0.52], transform=ax.transAxes,
            color="#86B8E2", linewidth=1.6, alpha=0.7)
    ax.text(0.075, 0.83, "BLUESTOCK FINTECH  /  INDIVIDUAL CAPSTONE", transform=ax.transAxes,
            color="#84D7C2", fontsize=10, weight="bold")
    ax.text(0.075, 0.62, "Mutual Fund\nAnalytics Platform", transform=ax.transAxes,
            color="white", fontsize=33, weight="bold", linespacing=1.12)
    ax.text(0.08, 0.48, "Data pipeline, fund performance and investor analytics", transform=ax.transAxes,
            color="#DCE8F2", fontsize=15)
    ax.text(0.08, 0.10, "Final report  |  December 2026", transform=ax.transAxes,
            color="#DCE8F2", fontsize=10)
    pdf.savefig(fig, dpi=150)
    plt.close(fig)


def chart_page(pdf: PdfPages, title: str, path: Path, caption: str, body: str) -> None:
    """Add one chart image with a caption and explanatory paragraph."""
    fig, ax = frame(title)
    image_ax = fig.add_axes([0.09, 0.35, 0.82, 0.46])
    image_ax.imshow(mpimg.imread(path))
    image_ax.axis("off")
    fig.text(0.09, 0.29, caption, fontsize=10, color=BLUE, weight="bold")
    text_ax = fig.add_axes([0.09, 0.14, 0.82, 0.12])
    text_ax.axis("off")
    paragraph(text_ax, body, 0.0, 1.0, width=125, size=9.8, line_gap=0.2)
    pdf.savefig(fig, dpi=150)
    plt.close(fig)


def main() -> None:
    """Assemble the report from processed inputs and saved analytics exhibits."""
    OUT.parent.mkdir(parents=True, exist_ok=True)
    master = pd.read_csv(MASTER)
    nav = pd.read_csv(NAV, parse_dates=["date"])
    aum = pd.read_csv(AUM)
    sip = pd.read_csv(SIP)
    folio = pd.read_csv(FOLIO)
    tx = pd.read_csv(TX)
    score = pd.read_csv(ROOT / "reports" / "fund_scorecard.csv")
    risk = pd.read_csv(ROOT / "reports" / "var_cvar_report.csv")
    cohorts = pd.read_csv(ROOT / "reports" / "investor_cohorts.csv")
    continuity = pd.read_csv(ROOT / "reports" / "sip_continuity.csv")
    hhi = pd.read_csv(ROOT / "reports" / "equity_sector_hhi.csv")

    latest_aum = aum.sort_values("date").groupby("fund_house", as_index=False).tail(1)
    top_score = score.sort_values("fund_score_0_100", ascending=False).iloc[0]
    worst_var = risk.sort_values("var_95_return_pct").iloc[0]
    latest_sip = sip.sort_values("month").iloc[-1]
    latest_folio = folio.sort_values("month").iloc[-1]
    aum_total = latest_aum["aum_lakh_crore"].sum()
    eligible = len(continuity)
    at_risk = int(continuity["at_risk"].astype(bool).sum())
    state_count = tx["state"].nunique()

    with PdfPages(OUT) as pdf:
        cover(pdf)
        text_page(pdf, "Executive summary", [
            ("What the platform does", "This capstone builds a repeatable mutual fund analytics workflow: ten supplied datasets are cleaned, loaded into SQLite, explored in notebooks, analyzed with return and risk measures, and presented through an interactive four-page dashboard."),
            ("Selected scale indicators", [
                f"40 schemes across {master['fund_house'].nunique()} fund houses in the supplied scheme master.",
                f"NAV history: {nav['amfi_code'].nunique()} schemes from {nav['date'].min():%d %b %Y} to {nav['date'].max():%d %b %Y}.",
                f"Latest supplied December 2025 SIP inflow: ₹{latest_sip['sip_inflow_crore']:,.0f} crore; folios: {latest_folio['total_folios_crore']:.2f} crore.",
                f"Top composite score: {top_score['scheme_name']} at {top_score['fund_score_0_100']:.2f}/100 under the defined ranking method.",
            ]),
            ("Interpretation", "The outputs are useful as a capstone analytics demonstration. They do not represent a verified investment recommendation. Several datasets have different coverage windows; the transaction sample is synthetic/demo data and benchmark observations require source review."),
        ])
        text_page(pdf, "Project objectives and coverage", [
            ("Objective", "Create an end-to-end, joinable analytics project for Indian mutual funds using the user-supplied CSVs and public mfapi.in NAV exports."),
            ("Inputs", [
                "Fund master, NAV history, AMC AUM, monthly SIP inflows, category inflows, industry folios, scheme performance, investor transactions, portfolio holdings and benchmark indices.",
                "Six mfapi.in scheme NAV extracts are stored under data/raw/ and retain the requested scheme code as a key.",
                f"The transaction sample contains {len(tx):,} rows across {tx['investor_id'].nunique():,} investors and {state_count} states, covering {tx['transaction_date'].min()} through {tx['transaction_date'].max()}.",
            ]),
            ("Different time windows", "NAV covers January 2022 through May 2026. AMC AUM and SIP series run through December 2025. Category inflows cover April 2024 through March 2025. Investor transactions run from January 2024 through May 2025. Each chart and comparison uses the dates available for its source."),
        ])
        text_page(pdf, "Data sources and definitions", [
            ("Supplied files", [
                "The ten numbered CSVs in data/raw/ are the primary source material provided for the capstone.",
                "mfapi.in is used by live_nav_fetch.py for six scheme endpoints. The raw API extracts are separate from the supplied NAV history used in the analytics notebooks.",
                "The project brief supplied industry KPI anchors, including ₹81 lakh crore total AUM and 1,908 schemes; those are contextual anchors rather than values derived from the ten-AMC subset.",
            ]),
            ("Unit conventions", "AUM and SIP are reported in crore or lakh crore as stored by the sources. NAV is rupees per unit. Investor transaction amounts are INR. Returns and expense ratios use percentage points in their source/output columns. The detailed SQLite column definitions and source mapping are documented in data_dictionary.md."),
            ("Join keys", "AMFI scheme codes identify fund-level data. Date fields are parsed or normalized to ISO calendar dates. Transaction-level investor identifiers are used only for cohort and continuity calculations."),
        ])
        text_page(pdf, "ETL design", [
            ("Extract", "The ingestion script profiles all ten supplied CSVs. The mfapi.in fetcher requests scheme JSON, validates the data array and required date/NAV fields, and writes normalized CSV snapshots."),
            ("Transform", [
                "Normalize scheme codes and parse dates; sort NAV by scheme and date; remove duplicate records; convert numeric measures; reject nonpositive NAV values.",
                "Expand each scheme's observed date range to calendar days and carry forward its most recent NAV. The is_imputed marker distinguishes carried-forward dates from source observations.",
                "Standardize transaction type labels and validate positive amounts; parse performance measures and record quality notes.",
            ]),
            ("Load", "day2_pipeline.py rebuilds bluestock_mf.db from the cleaned data using SQLAlchemy. It defines dimensions and facts in schema.sql, loads table frames, checks expected row counts, and runs SQLite foreign-key validation."),
        ])
        text_page(pdf, "Relational model", [
            ("Star schema", [
                "Dimensions: fund, date, fund house, category, benchmark and stock.",
                "Facts: NAV, AUM, SIP, category inflows, folio count, scheme performance, transactions, holdings and benchmark levels.",
                "Fund facts link by AMFI code; date facts link by normalized observation date. Other dimensions connect through their descriptive keys.",
            ]),
            ("Database checks", "The Day 2 pipeline checks every loaded table's row count against its prepared frame and runs PRAGMA foreign_key_check. reports/day2_load_summary.md records table totals and cleaning notes. The database is rebuilt from processed CSVs, so the CSVs remain the portable source for downstream BI."),
            ("Reproducibility", "run_pipeline.py provides a single local entry point. Optional live API refresh is controlled by a flag, while the offline run uses the supplied raw files and stored outputs."),
        ])
        chart_page(pdf, "EDA: NAV trends across 40 schemes", NAV_CHARTS / "01_nav_all_40_schemes.png",
                   "Daily NAV, January 2022 to May 2026", "The plot shows all scheme histories on their native NAV scales, so absolute levels should not be compared across funds. The companion indexed chart rebases each scheme to its first observation for relative movement. Imputed calendar dates are carried forward from the last observed NAV.")
        image_page(pdf, "EDA: AUM and SIP", [NAV_CHARTS / "03_aum_grouped_by_house_year.png", NAV_CHARTS / "05_sip_inflow_monthly.png"],
                   ["AMC AUM by year", "Monthly SIP inflow"], f"Latest AMC observations sum to ₹{aum_total:.2f} lakh crore across the ten houses in the supplied table. SBI is reported at ₹12.5 lakh crore. SIP reaches ₹{latest_sip['sip_inflow_crore']:,.0f} crore in December 2025. The brief's ₹81 lakh crore industry AUM anchor covers a broader industry scope.")
        image_page(pdf, "EDA: category flows and folios", [NAV_CHARTS / "07_category_inflow_heatmap.png", NAV_CHARTS / "15_folio_count_growth.png"],
                   ["Category net inflow heatmap", "Industry folio count"], "Category inflows are available for April 2024 through March 2025. Folio counts rise from approximately 13.26 crore in January 2022 to 26.12 crore in December 2025. These series have different units and source definitions.")
        image_page(pdf, "EDA: investor profile and geography", [NAV_CHARTS / "09_investor_age_distribution.png", NAV_CHARTS / "13_sip_amount_by_state.png"],
                   ["Demo transaction age distribution", "Demo SIP transaction value by state"], "These views describe the supplied 5,000-investor demonstration sample. Do not interpret them as representative population estimates or actual Bluestock customer behavior.")
        image_page(pdf, "EDA: cross-fund and portfolio structure", [NAV_CHARTS / "17_nav_return_correlation_10_funds.png", NAV_CHARTS / "18_sector_allocation_donut.png"],
                   ["Daily return correlations for selected schemes", "Equal-scheme aggregate sector weights"], "Sector weights normalize each included equity scheme and aggregate schemes equally. This is not an AUM-weighted portfolio allocation. Correlation reflects the available daily return window and the selected ten schemes.")
        text_page(pdf, "Performance analytics method", [
            ("Daily returns", "For each scheme, daily return equals NAV_t divided by NAV_(t−1), minus 1. Returns are computed from observed NAV values; forward-filled dates are excluded from return calculations to avoid artificial zero-return observations on non-trading days."),
            ("Risk-adjusted returns", [
                "Sharpe = (annualized portfolio return less 6.5% risk-free proxy) divided by annualized return volatility, using 252 trading days.",
                "Sortino replaces total return volatility with downside deviation from negative observations.",
                "Alpha and beta use OLS of fund daily returns against supplied NIFTY 100 daily returns. Alpha is annualized by multiplying the intercept by 252.",
                "Maximum drawdown measures the most severe fall from a running NAV peak. Tracking error annualizes the standard deviation of active returns.",
            ]),
            ("Scorecard", "The 0–100 composite ranks 3-year return (30%), Sharpe (25%), alpha (20%), inverse expense ratio (15%) and inverse maximum drawdown severity (10%). It is a relative ranking across these 40 source schemes and is sensitive to the peer set and supplied benchmark series."),
        ])
        image_page(pdf, "Performance: scorecard and benchmark", [ROOT / "reports" / "benchmark_comparison_top5.png", ROOT / "reports" / "daily_return_distribution.png"],
                   ["Top five fund comparison with supplied indices", "Daily return distributions"], f"The highest score is {top_score['scheme_name']} at {top_score['fund_score_0_100']:.2f}/100. NAV history is shorter than five years, so five-year NAV CAGR is unavailable. Supplied NIFTY 50 returns move in the opposite direction to NIFTY 100 over the trailing three-year window; source-check this series before drawing benchmark conclusions.")
        chart_page(pdf, "Advanced risk: historical VaR and rolling Sharpe", ROOT / "reports" / "rolling_sharpe_chart.png",
                   "90-day rolling Sharpe for five key schemes", f"Across 40 schemes, the most negative historical 95% VaR is {worst_var['var_95_return_pct']:.2f}% per observed day for {worst_var['scheme_name']}; the mean return in the tail is {worst_var['cvar_95_return_pct']:.2f}%. These are historical sample estimates, not forecasts or maximum-loss bounds.")
        text_page(pdf, "Advanced analytics: investor cohorts", [
            ("Cohort results", [
                f"The {int(cohorts.sort_values('total_invested_crore').iloc[-1]['cohort_year'])} first-transaction cohort accounts for ₹{cohorts['total_invested_crore'].max():.2f} crore in observed SIP and lump-sum transactions; this cohort contains {int(cohorts.sort_values('total_invested_crore').iloc[-1]['investor_count']):,} investors.",
                "The 2025 cohort covers only a partial year and should not be compared with the full 2024 cohort without period adjustment.",
                f"Among investors with six or more SIP transactions, {at_risk:,} of {eligible:,} have an average SIP gap above 35 days ({(at_risk / eligible * 100 if eligible else 0):.1f}%). This flag is a simple rule, not a validated attrition prediction.",
            ]),
            ("Recommendation demo", "The recommender maps Low, Moderate and High risk appetite to source risk grades and returns the top three Sharpe-ranked schemes. The output is an educational ranking, not personalized investment advice; it does not assess objectives, liquidity, taxes, horizon or investor suitability."),
        ])
        image_page(pdf, "Dashboard: industry and fund performance", [DASH / "page1_industry_overview.png", DASH / "page2_fund_performance.png"],
                   ["Page 1  |  Industry overview", "Page 2  |  Fund performance"], "The dashboard includes KPI anchors and supplied-data trends. The interactive HTML adds filters, sortable scorecard, benchmark comparison and fund NAV drill-through. KPI scope labels distinguish industry brief anchors from the ten-AMC subset.")
        image_page(pdf, "Dashboard: investors and SIP trends", [DASH / "page3_investor_analytics.png", DASH / "page4_sip_market_trends.png"],
                   ["Page 3  |  Investor analytics", "Page 4  |  SIP and market trends"], "Investor charts use the demonstration transaction file. SIP, category and benchmark charts use their respective source windows; the NIFTY 50 series remains flagged for source review.")
        text_page(pdf, "Limitations and data quality", [
            ("Coverage and representativeness", [
                "The project includes 40 sample schemes, not the 1,908-scheme industry universe shown in the brief.",
                "Investor transactions are synthetic/demo data. Age, gender, state, city tier, investor cohorts and continuity findings cannot be generalized to real customers.",
                "The 10-AMC AUM subset sums to ₹62.74 lakh crore in its latest observations, while the brief's industry anchor is ₹81 lakh crore. They differ in scope.",
            ]),
            ("Series quality", [
                "The supplied NIFTY 50 close series moves opposite to NIFTY 100 in the trailing three-year comparison. The data was not silently corrected.",
                "NAV-based history is under five years. Five-year CAGR cannot be calculated for the supplied window.",
                "Category inflows cover one fiscal year and AUM observations may be periodic snapshots rather than daily values.",
            ]),
            ("Tooling", "Power BI Desktop is not installed in this environment. The project delivers an interactive HTML dashboard and page exports, but not a native .pbix. Online publication was not performed."),
        ])
        text_page(pdf, "Recommendations and handoff", [
            ("Recommended next steps", [
                "Replace demonstration transactions with authorized, anonymized customer data before using demographic or continuity results for decisions.",
                "Validate benchmark names, dates and levels against an authoritative source, then regenerate alpha, beta, tracking error and comparison exhibits.",
                "Refresh the scheme universe and capture source timestamps. Add longer NAV history where available before publishing 5-year comparisons.",
                "Open the HTML dashboard locally for the interactive review. Use Power BI Desktop to build and save a .pbix if a native Power BI artifact is required.",
            ]),
            ("Project files", "Setup and commands are in README.md. Source data is in data/raw/, cleaned CSVs are in data/processed/, the SQLite database and schema are at the project root/sql/, notebooks are in notebooks/, and report-ready charts and tables are in reports/.")
        ])
        text_page(pdf, "Self-review checklist", [
            ("Completed deliverables", [
                "ETL scripts, cleaned datasets, SQLite schema/database, SQL queries and data dictionary.",
                "EDA notebook with 25 visualizations and written findings.",
                "Fund performance notebook and scorecard, alpha/beta, return and drawdown outputs.",
                "Advanced analytics notebook, VaR/CVaR, rolling Sharpe, cohort, continuity, HHI and recommender outputs.",
                "Four-page interactive HTML dashboard with PNG and PDF exports.",
                "Final report and 12-slide presentation.",
            ]),
            ("Items not fully met", [
                "A native Power BI .pbix was not created because Power BI Desktop is unavailable in this environment.",
                "The dashboard was not published to Power BI Service or Tableau Public.",
                "The benchmark and demonstration-data limitations require review before business use.",
            ]),
            ("Code review", "The pipeline is documented in README.md and can run from the master script. The final Git release contains the source, notebooks, outputs and report assets, subject to the repository's .gitignore."),
        ])

    print(f"Created {OUT}")


if __name__ == "__main__":
    main()
