"""Build the four-page interactive HTML dashboard, PDF, and page PNG exports."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.offline as plotly_offline
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.gridspec import GridSpec

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "dashboard"
PNG_DIR = OUT / "pages"
PROCESSED = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)
PNG_DIR.mkdir(parents=True, exist_ok=True)

BLUE = "#123B67"
BLUE2 = "#1E6AA8"
EMERALD = "#00A884"
MINT = "#DDF7EF"
INK = "#152338"
MUTED = "#63748A"
PALE = "#F4F8FC"
GOLD = "#E2A83B"
RED = "#DC5B62"
SERIES = [BLUE2, EMERALD, "#7A64C8", GOLD, "#E1784F", "#54A7A0", "#4267A9", "#B4578A", "#889A3D", "#7B8190"]


def load_data():
    """Load processed source tables and calculated analytics for the dashboard."""
    files = {
        "funds": "01_fund_master.csv", "nav": "02_nav_history.csv", "aum": "03_aum_by_fund_house.csv",
        "sip": "04_monthly_sip_inflows.csv", "category": "05_category_inflows.csv",
        "folios": "06_industry_folio_count.csv", "performance": "07_scheme_performance.csv",
        "transactions": "08_investor_transactions.csv", "holdings": "09_portfolio_holdings.csv",
        "benchmarks": "10_benchmark_indices.csv",
    }
    d = {k: pd.read_csv(PROCESSED / f, dtype={"amfi_code": str}) for k, f in files.items()}
    for k, c in (("nav", "date"), ("aum", "date"), ("sip", "month"), ("category", "month"),
                 ("folios", "month"), ("transactions", "transaction_date"), ("benchmarks", "date")):
        d[k][c] = pd.to_datetime(d[k][c])
    d["nav"] = d["nav"].merge(d["funds"][["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan"]], on="amfi_code", how="left")
    d["performance"] = d["performance"].merge(
        d["funds"][["amfi_code", "risk_category"]], on="amfi_code", how="left"
    ).merge(
        pd.read_csv(ROOT / "reports/fund_scorecard.csv", dtype={"amfi_code": str})[["amfi_code", "fund_score_0_100"]],
        on="amfi_code", how="left",
    )
    return d


def theme_ax(ax, title, xlabel=None, ylabel=None):
    """Apply the dashboard's color, typography and axis styling."""
    ax.set_title(title, color=INK, fontsize=13, weight="bold", pad=12)
    if xlabel:
        ax.set_xlabel(xlabel, color=MUTED, fontsize=9)
    if ylabel:
        ax.set_ylabel(ylabel, color=MUTED, fontsize=9)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="y", color="#E7EDF3", linewidth=.7)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#D9E2EC")


def add_header(fig, page_no, title, subtitle):
    """Add the standard branded dashboard page heading."""
    fig.patch.set_facecolor("white")
    fig.text(.035, .955, "◆", color=EMERALD, fontsize=24, weight="bold", va="center")
    fig.text(.055, .955, "BLUESTOCK", color=BLUE, fontsize=18, weight="bold", va="center")
    fig.text(.965, .955, f"MF ANALYTICS   /   0{page_no}", color=MUTED, fontsize=9, ha="right", va="center", weight="bold")
    fig.text(.035, .900, title, color=INK, fontsize=22, weight="bold")
    fig.text(.035, .865, subtitle, color=MUTED, fontsize=10)
    fig.lines.append(plt.Line2D([.035, .965], [.84, .84], transform=fig.transFigure, color="#E6ECF2", lw=1))
    fig.text(.035, .025, "Bluestock Fintech · Mutual Fund Analytics Capstone · Sources: supplied cleaned CSVs", color=MUTED, fontsize=7.5)
    fig.text(.965, .025, f"PAGE 0{page_no} / 04", color=MUTED, fontsize=7.5, ha="right")


def draw_kpis(ax, values, labels, notes):
    """Draw KPI values with labels and scope notes."""
    ax.set_axis_off()
    n = len(values)
    for i, (value, label, note) in enumerate(zip(values, labels, notes)):
        x = i / n
        width = 1 / n - .012
        card = plt.Rectangle((x, .08), width, .84, transform=ax.transAxes, facecolor=PALE,
                             edgecolor="#E5EDF4", linewidth=.8, joinstyle="round")
        ax.add_patch(card)
        ax.text(x + .035, .73, label.upper(), transform=ax.transAxes, color=MUTED, fontsize=8, weight="bold")
        ax.text(x + .035, .43, value, transform=ax.transAxes, color=BLUE, fontsize=20, weight="bold")
        ax.text(x + .035, .20, note, transform=ax.transAxes, color=EMERALD, fontsize=7.5)


def build_page_pngs(d):
    """Render four static dashboard page images and their PDF export."""
    plt.rcParams.update({"font.family": "DejaVu Sans", "figure.dpi": 120, "savefig.dpi": 120})
    aum = d["aum"].copy().sort_values("date")
    sip = d["sip"].sort_values("month")
    folios = d["folios"].sort_values("month")
    perf = d["performance"].copy()
    tx = d["transactions"].copy()
    nav = d["nav"].copy()
    benchmarks = d["benchmarks"].copy()
    cat = d["category"].copy()
    latest_aum = aum[aum.date.dt.year.eq(2025)].sort_values("date").groupby("fund_house").tail(1)
    sample_aum = latest_aum.aum_lakh_crore.sum()
    latest_folio = folios.iloc[-1].total_folios_crore
    dec_sip = sip[sip.month.dt.strftime("%Y-%m").eq("2025-12")].sip_inflow_crore
    dec_sip = float(dec_sip.iloc[0]) if not dec_sip.empty else float(sip.iloc[-1].sip_inflow_crore)

    # Page 1 — Industry overview.
    fig = plt.figure(figsize=(16, 9), facecolor="white")
    add_header(fig, 1, "Industry Overview", "Market anchors from the capstone brief; charts use the supplied 10-AMC sample.")
    gs = GridSpec(3, 2, figure=fig, left=.12, right=.95, top=.81, bottom=.08, hspace=.48, wspace=.24,
                  height_ratios=[.65, 1.25, 1.25])
    cards = fig.add_subplot(gs[0, :])
    draw_kpis(cards, ["₹81L Cr", "₹31,002 Cr", f"{latest_folio:.2f} Cr", "1,908"],
              ["Total industry AUM", "Monthly SIP inflow · Dec 2025", "Industry folios · Dec 2025", "Industry schemes"],
              [f"10-AMC sample: ₹{sample_aum:.2f}L Cr", f"Source table peak · Dec 2025", "Source table · Dec 2025", "40 schemes supplied"])
    ax = fig.add_subplot(gs[1, :])
    for i, (house, g) in enumerate(aum.groupby("fund_house")):
        ax.plot(g.date, g.aum_lakh_crore, color=SERIES[i % len(SERIES)], lw=1.6, marker="o", ms=2.8, label=house)
    theme_ax(ax, "Fund-house AUM trend · 2022-2025", "Snapshot date", "AUM (₹ lakh crore)")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend(ncol=5, fontsize=7, frameon=False, loc="upper left")
    ax = fig.add_subplot(gs[2, :])
    order = latest_aum.sort_values("aum_lakh_crore")
    colors = [EMERALD if h == "SBI Mutual Fund" else BLUE2 for h in order.fund_house]
    bars = ax.barh(order.fund_house, order.aum_lakh_crore, color=colors, height=.64)
    ax.bar_label(bars, labels=[f"₹{v:.2f}L Cr" for v in order.aum_lakh_crore], padding=4, fontsize=8, color=INK)
    ax.set_xlim(0, order.aum_lakh_crore.max() * 1.22)
    theme_ax(ax, "AUM by AMC · latest 2025 snapshot", "AUM (₹ lakh crore)", None)
    fig.savefig(PNG_DIR / "page1_industry_overview.png", dpi=120, facecolor="white")
    plt.close(fig)

    # Page 2 — Performance.
    fig = plt.figure(figsize=(16, 9), facecolor="white")
    add_header(fig, 2, "Fund Performance", "Return, volatility, scorecard and benchmark context from supplied scheme-level files.")
    gs = GridSpec(2, 2, figure=fig, left=.055, right=.95, top=.77, bottom=.08, hspace=.38, wspace=.26,
                  height_ratios=[1.05, 1.1])
    ax = fig.add_subplot(gs[0, 0])
    scat = ax.scatter(perf.return_3yr_pct, perf.std_dev_ann_pct, s=np.sqrt(perf.aum_crore.clip(lower=1)) * 2,
                      c=perf.fund_score_0_100, cmap="viridis", alpha=.78, edgecolor="white", linewidth=.5)
    theme_ax(ax, "3-year return vs annualized volatility", "3-year return (%)", "Std. deviation (%)")
    fig.colorbar(scat, ax=ax, fraction=.046, pad=.03, label="Score (0-100)")
    ax = fig.add_subplot(gs[0, 1]); ax.set_axis_off()
    table_data = perf.sort_values("fund_score_0_100", ascending=False).head(10)
    rows = [[r.scheme_name[:28] + ("..." if len(r.scheme_name) > 28 else ""), f"{r.return_3yr_pct:.1f}%", f"{r.std_dev_ann_pct:.1f}%", f"{r.sharpe_ratio:.2f}", f"{r.fund_score_0_100:.1f}"] for r in table_data.itertuples()]
    table = ax.table(cellText=rows, colLabels=["Scheme", "3Y return", "Risk", "Sharpe", "Score"], cellLoc="left", colLoc="left", loc="center")
    table.auto_set_font_size(False); table.set_fontsize(7.4); table.scale(1, 1.52)
    for (ri, ci), cell in table.get_celld().items():
        cell.set_edgecolor("#E4EBF2")
        if ri == 0:
            cell.set_facecolor(BLUE); cell.get_text().set_color("white"); cell.get_text().set_weight("bold")
        else:
            cell.set_facecolor("#F6FAFD" if ri % 2 == 0 else "white"); cell.get_text().set_color(INK)
    ax.set_title("Top scorecard · sortable full-name detail in interactive view", color=INK, fontsize=12, weight="bold", pad=12)
    ax = fig.add_subplot(gs[1, :])
    top_codes = perf.sort_values("fund_score_0_100", ascending=False).head(5).amfi_code.tolist()
    name_map = d["funds"].set_index("amfi_code").scheme_name.to_dict()
    start_date = nav.date.max() - pd.DateOffset(years=3)
    for i, code in enumerate(top_codes):
        g = nav[(nav.amfi_code.eq(code)) & (nav.date.ge(start_date)) & (~nav.is_imputed.astype(str).str.lower().isin(["true", "1"]))].sort_values("date")
        if not g.empty:
            ax.plot(g.date, g.nav / g.nav.iloc[0] * 100, color=SERIES[i], lw=1.45, label=name_map.get(code, code))
    for name, color, style in (("NIFTY50", RED, "--"), ("NIFTY100", "#252D3B", ":")):
        g = benchmarks[(benchmarks.index_name.eq(name)) & (benchmarks.date.ge(start_date))].sort_values("date")
        if not g.empty:
            ax.plot(g.date, g.close_value / g.close_value.iloc[0] * 100, color=color, lw=1.8, ls=style, label=name)
    theme_ax(ax, "Top 5 funds vs Nifty 50 and Nifty 100 · indexed to 100", "Date", "Growth of 100")
    ax.xaxis.set_major_locator(mdates.YearLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend(ncol=4, fontsize=7, frameon=False, loc="upper left")
    fig.savefig(PNG_DIR / "page2_fund_performance.png", dpi=120, facecolor="white")
    plt.close(fig)

    # Page 3 — Investors.
    fig = plt.figure(figsize=(16, 9), facecolor="white")
    add_header(fig, 3, "Investor Analytics", "Demographic and transaction patterns in the supplied Jan 2024-May 2025 demonstration sample.")
    gs = GridSpec(2, 2, figure=fig, left=.065, right=.95, top=.77, bottom=.08, hspace=.42, wspace=.26)
    sip_tx = tx[tx.transaction_type.eq("SIP")]
    state = sip_tx.groupby("state").amount_inr.sum().sort_values()
    ax = fig.add_subplot(gs[0, 0]); ax.barh(state.index, state.values / 1e7, color=BLUE2)
    theme_ax(ax, "SIP transaction value by state", "Amount (₹ crore)", None)
    type_amount = tx.groupby("transaction_type").amount_inr.sum().reindex(["SIP", "Lumpsum", "Redemption"]).dropna()
    ax = fig.add_subplot(gs[0, 1]); ax.pie(type_amount.values, labels=type_amount.index, autopct="%1.0f%%", startangle=90,
        colors=[EMERALD, BLUE2, GOLD], wedgeprops={"width": .42, "edgecolor": "white"}, textprops={"color": INK, "fontsize": 9})
    ax.set_title("Transaction amount mix", color=INK, fontsize=13, weight="bold", pad=10)
    age_order = [x for x in ["18-25", "26-35", "36-45", "46-55", "56+"] if x in sip_tx.age_group.unique()]
    age = sip_tx.groupby("age_group").amount_inr.mean().reindex(age_order)
    ax = fig.add_subplot(gs[1, 0]); bars = ax.bar(age.index, age.values, color=SERIES[:len(age)])
    ax.bar_label(bars, labels=[f"₹{x:,.0f}" for x in age.values], padding=3, fontsize=8)
    theme_ax(ax, "Average SIP transaction by age group", "Age group", "Average SIP amount (₹)")
    tx["month"] = tx.transaction_date.dt.to_period("M").dt.to_timestamp()
    monthly = tx.groupby("month").transaction_id.count()
    ax = fig.add_subplot(gs[1, 1]); ax.plot(monthly.index, monthly.values, color=EMERALD, marker="o", ms=3, lw=2)
    theme_ax(ax, "Monthly transaction volume", "Month", "Transactions")
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3)); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    fig.savefig(PNG_DIR / "page3_investor_analytics.png", dpi=120, facecolor="white")
    plt.close(fig)

    # Page 4 — SIP and market trends.
    fig = plt.figure(figsize=(16, 9), facecolor="white")
    add_header(fig, 4, "SIP & Market Trends", "Monthly SIP flow, supplied benchmark series and category inflows across available periods.")
    gs = GridSpec(2, 2, figure=fig, left=.065, right=.95, top=.77, bottom=.08, hspace=.42, wspace=.26,
                  height_ratios=[1.05, 1])
    ax = fig.add_subplot(gs[0, :]); ax2 = ax.twinx()
    ax.bar(sip.month, sip.sip_inflow_crore, width=22, color=EMERALD, alpha=.8, label="SIP inflow")
    nifty = benchmarks[(benchmarks.index_name.eq("NIFTY50")) & (benchmarks.date.dt.year.le(2025))]
    ax2.plot(nifty.date, nifty.close_value, color=BLUE2, lw=1.5, label="Nifty 50 close · supplied")
    theme_ax(ax, "Monthly SIP inflow and Nifty 50 · dual axis", "Month", "SIP inflow (₹ crore)")
    ax2.set_ylabel("Nifty 50 close value (right axis)", color=BLUE2, fontsize=9); ax2.tick_params(axis="y", colors=BLUE2, labelsize=8)
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3)); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %y"))
    lines1, labels1 = ax.get_legend_handles_labels(); lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, loc="upper left", ncol=2, frameon=False, fontsize=8)
    heat = cat.copy(); heat["month_label"] = heat.month.dt.strftime("%b %y")
    month_order = heat.sort_values("month").month_label.drop_duplicates().tolist()
    pivot = heat.pivot(index="category", columns="month_label", values="net_inflow_crore").reindex(columns=month_order)
    ax = fig.add_subplot(gs[1, 0]); hm = ax.imshow(pivot.values, aspect="auto", cmap="YlGnBu")
    ax.set_yticks(range(len(pivot.index)), pivot.index, fontsize=7); ax.set_xticks(range(len(pivot.columns)), pivot.columns, rotation=45, ha="right", fontsize=7)
    ax.set_title("Category inflow heatmap · supplied Apr 2024-Mar 2025 window", color=INK, fontsize=11, weight="bold", pad=10)
    fig.colorbar(hm, ax=ax, fraction=.045, pad=.03, label="Net inflow (₹ crore)")
    fy25 = cat[cat.month.between(pd.Timestamp("2024-04-01"), pd.Timestamp("2025-03-31"))]
    topcats = fy25.groupby("category").net_inflow_crore.sum().nlargest(5).sort_values()
    ax = fig.add_subplot(gs[1, 1]); bars = ax.barh(topcats.index, topcats.values, color=BLUE2)
    ax.bar_label(bars, labels=[f"₹{x:,.0f} Cr" for x in topcats.values], padding=3, fontsize=8)
    theme_ax(ax, "Top 5 categories by net inflow · FY25", "Net inflow (₹ crore)", None)
    fig.savefig(PNG_DIR / "page4_sip_market_trends.png", dpi=120, facecolor="white")
    plt.close(fig)

    with PdfPages(OUT / "Dashboard.pdf") as pdf:
        for name in ["page1_industry_overview.png", "page2_fund_performance.png", "page3_investor_analytics.png", "page4_sip_market_trends.png"]:
            image = plt.imread(PNG_DIR / name)
            fig = plt.figure(figsize=(16, 9), facecolor="white")
            ax = fig.add_axes([0, 0, 1, 1]); ax.imshow(image); ax.set_axis_off()
            pdf.savefig(fig, dpi=120, facecolor="white")
            plt.close(fig)


def records(df: pd.DataFrame):
    """Convert a dataframe to JSON-safe records with ISO dates and finite numbers."""
    clean = df.copy()
    for c in clean.columns:
        if pd.api.types.is_datetime64_any_dtype(clean[c]):
            clean[c] = clean[c].dt.strftime("%Y-%m-%d")
    return json.loads(clean.to_json(orient="records", date_format="iso", force_ascii=False))


def build_interactive_html(d):
    """Build the four-page interactive Plotly dashboard HTML."""
    perf = d["performance"].copy()
    score = pd.read_csv(ROOT / "reports/fund_scorecard.csv", dtype={"amfi_code": str})
    score = score.merge(d["funds"][["amfi_code", "scheme_name", "fund_house", "category", "sub_category", "plan"]],
                        on="amfi_code", how="left", suffixes=("", "_meta"))
    perf_rows = records(perf)
    score_rows = records(score)
    nav = d["nav"].copy()
    nav = nav[~nav.is_imputed.astype(str).str.lower().isin(["true", "1"])].copy()
    nav_rows = records(nav[["date", "amfi_code", "nav", "scheme_name"]])
    benchmarks = records(d["benchmarks"][["date", "index_name", "close_value"]])
    tx = records(d["transactions"][["transaction_id", "transaction_date", "transaction_type", "amount_inr", "state", "age_group", "city_tier"]])
    aum = records(d["aum"])
    sip = records(d["sip"])
    category = records(d["category"])
    data = {"perf": perf_rows, "score": score_rows, "nav": nav_rows, "bench": benchmarks,
            "tx": tx, "aum": aum, "sip": sip, "cat": category}
    json_data = json.dumps(data, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    plotly_js = plotly_offline.get_plotlyjs()
    latest_aum = d["aum"][d["aum"].date.dt.year.eq(2025)].sort_values("date").groupby("fund_house").tail(1).aum_lakh_crore.sum()
    html = HTML_TEMPLATE.replace("__PLOTLY__", plotly_js).replace("__DATA__", json.dumps(json_data, ensure_ascii=False))
    html = html.replace("__SAMPLE_AUM__", f"{latest_aum:.2f}")
    (OUT / "bluestock_mf_dashboard.html").write_text(html, encoding="utf-8")


HTML_TEMPLATE = r'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bluestock MF Analytics Dashboard</title><script>__PLOTLY__</script>
<style>
:root{--navy:#123b67;--blue:#1e6aa8;--green:#00a884;--mint:#ddf7ef;--ink:#152338;--muted:#63748a;--bg:#f4f8fc;--line:#e5edf4;--gold:#e2a83b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:14px 'Segoe UI',Arial,sans-serif}.shell{max-width:1540px;margin:auto;padding:22px 28px 42px}.top{display:flex;align-items:center;justify-content:space-between;margin-bottom:18px}.brand{display:flex;align-items:center;gap:10px;color:var(--navy);font-weight:800;letter-spacing:.1em}.brand svg{width:34px;height:34px}.brand span{font-size:17px}.tag{color:var(--muted);font-size:12px}.nav{display:flex;gap:8px;border-bottom:1px solid var(--line);margin-bottom:18px}.nav button{border:0;background:transparent;color:var(--muted);padding:13px 17px;font-weight:700;cursor:pointer;border-bottom:3px solid transparent}.nav button.active{color:var(--navy);border-color:var(--green)}.page{display:none}.page.active{display:block}.heading{display:flex;align-items:end;justify-content:space-between;margin:14px 0 16px}.heading h1{font-size:24px;margin:0;color:var(--navy)}.heading p{color:var(--muted);margin:6px 0 0}.kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:14px}.card,.panel{background:white;border:1px solid var(--line);border-radius:12px;box-shadow:0 2px 8px #123b670a}.card{padding:16px}.card .label{font-size:10px;color:var(--muted);font-weight:800;letter-spacing:.08em;text-transform:uppercase}.card .value{font-size:26px;font-weight:800;color:var(--navy);margin:8px 0 3px}.card .note{font-size:11px;color:var(--green)}.grid{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin:14px 0}.panel{padding:14px 15px;min-width:0}.panel h2{font-size:14px;color:var(--ink);margin:0 0 9px}.plot{width:100%;height:330px}.wide .plot{height:365px}.smallplot{height:295px}.slicers{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin:0 0 12px}.slicer{background:white;border:1px solid var(--line);border-radius:9px;padding:7px 10px;color:var(--muted);font-size:11px}.slicer select{border:0;color:var(--ink);font-size:12px;margin-left:5px;background:white;outline:none}.tablewrap{max-height:330px;overflow:auto}.table{width:100%;border-collapse:collapse;font-size:11px}.table th{position:sticky;top:0;background:var(--navy);color:white;text-align:left;padding:9px 7px;cursor:pointer}.table td{padding:8px 7px;border-bottom:1px solid var(--line)}.table tr:hover td{background:#effaf6;cursor:pointer}.note{font-size:10px;line-height:1.5;color:var(--muted)}.pill{display:inline-block;border-radius:20px;padding:4px 8px;background:var(--mint);color:#087b65;font-size:10px;font-weight:700}.modal{display:none;position:fixed;inset:0;background:#0b1f36a6;z-index:10;align-items:center;justify-content:center;padding:25px}.modal.show{display:flex}.modalbox{background:white;border-radius:14px;max-width:1100px;width:100%;padding:20px}.modalhead{display:flex;justify-content:space-between;align-items:center}.modalhead h2{color:var(--navy);margin:0}.modalhead button{border:0;background:#edf3f8;border-radius:8px;padding:8px 12px;cursor:pointer}.detailplot{height:500px}.footer{border-top:1px solid var(--line);padding-top:12px;margin-top:18px;color:var(--muted);font-size:10px}.warn{background:#fff8e6;color:#6f561a;border:1px solid #f2dfa8;border-radius:8px;padding:8px 10px;font-size:10px;line-height:1.45;margin:10px 0}.empty{padding:15px;color:var(--muted)}
@media(max-width:850px){.shell{padding:12px}.kpis{grid-template-columns:repeat(2,1fr)}.grid{grid-template-columns:1fr}.nav{overflow:auto}.heading{align-items:start;flex-direction:column}}
</style></head><body><div class="shell">
<header class="top"><div class="brand"><svg viewBox="0 0 40 40" aria-label="Bluestock mark"><path fill="#123b67" d="M7 8h10v24H7zM20 8h13v7H20zM20 19h13v13H20z"/><circle fill="#00a884" cx="12" cy="13" r="2"/></svg><span>BLUESTOCK</span><span class="tag">MF ANALYTICS</span></div><div class="tag">CAPSTONE DASHBOARD · DATA THROUGH MAY 2026</div></header>
<nav class="nav"><button class="active" data-page="overview">Industry Overview</button><button data-page="performance">Fund Performance</button><button data-page="investors">Investor Analytics</button><button data-page="trends">SIP & Market Trends</button></nav>
<section id="overview" class="page active"><div class="heading"><div><h1>Industry Overview</h1><p>Industry anchors from the capstone brief, alongside the supplied 10-AMC sample.</p></div><span class="pill">10 AMCs · 40 supplied schemes</span></div>
<div class="kpis"><div class="card"><div class="label">Total industry AUM</div><div class="value">₹81L Cr</div><div class="note">Brief reference · sample AUM ₹__SAMPLE_AUM__L Cr</div></div><div class="card"><div class="label">SIP inflow · Dec 2025</div><div class="value">₹31,002 Cr</div><div class="note">Source monthly SIP table</div></div><div class="card"><div class="label">Industry folios · Dec 2025</div><div class="value">26.12 Cr</div><div class="note">Source folio table</div></div><div class="card"><div class="label">Industry schemes</div><div class="value">1,908</div><div class="note">Brief reference · 40 schemes supplied</div></div></div>
<div class="panel wide"><h2>Fund-house AUM trend · 2022–2025</h2><div id="aumTrend" class="plot"></div></div><div class="panel wide"><h2>AUM by AMC · latest 2025 snapshot</h2><div id="aumBars" class="plot smallplot"></div></div></section>
<section id="performance" class="page"><div class="heading"><div><h1>Fund Performance</h1><p>Sortable scorecard, risk/return distribution, and fund-to-index NAV drill-through.</p></div></div>
<div class="slicers"><label class="slicer">Fund house<select id="houseFilter"></select></label><label class="slicer">Category<select id="categoryFilter"></select></label><label class="slicer">Plan<select id="planFilter"></select></label></div>
<div class="grid"><div class="panel"><h2>3-year return vs annualized volatility · bubble size = AUM</h2><div id="perfScatter" class="plot"></div></div><div class="panel"><h2>Sortable fund scorecard · click a row to drill through</h2><div class="tablewrap"><table class="table" id="scoreTable"><thead><tr><th data-sort="scheme_name">Fund</th><th data-sort="cagr_3yr_pct">3Y return</th><th data-sort="sharpe_ratio">Sharpe</th><th data-sort="alpha_annualized_pct">Alpha</th><th data-sort="fund_score_0_100">Score</th></tr></thead><tbody></tbody></table></div></div></div>
<div class="panel wide"><h2 id="navChartTitle">NAV vs Nifty 50 and Nifty 100 · indexed to 100</h2><div class="slicers"><label class="slicer">Fund detail<select id="fundSelect"></select></label></div><div id="navCompare" class="plot smallplot"></div><p class="warn">Benchmark values are plotted as supplied. The source NIFTY50 series moves opposite to other supplied equity indices over the trailing three years; verify source data before market comparisons.</p></div></section>
<section id="investors" class="page"><div class="heading"><div><h1>Investor Analytics</h1><p>Transaction patterns from the Jan 2024–May 2025 demonstration sample.</p></div><span class="pill">Slicers update all four charts</span></div>
<div class="slicers"><label class="slicer">State<select id="stateFilter"></select></label><label class="slicer">Age group<select id="ageFilter"></select></label><label class="slicer">City tier<select id="tierFilter"></select></label></div>
<div class="grid"><div class="panel"><h2>Transaction amount by state</h2><div id="stateBar" class="plot"></div></div><div class="panel"><h2>SIP / Lumpsum / Redemption split · transaction value</h2><div id="typeDonut" class="plot"></div></div><div class="panel"><h2>Average SIP amount by age group</h2><div id="ageBar" class="plot"></div></div><div class="panel"><h2>Monthly transaction volume</h2><div id="monthlyVolume" class="plot"></div></div></div></section>
<section id="trends" class="page"><div class="heading"><div><h1>SIP & Market Trends</h1><p>Longitudinal SIP data, supplied Nifty 50 closes, and FY25 category inflows.</p></div><span class="pill">Tooltips enabled</span></div>
<div class="panel wide"><h2>Monthly SIP inflow and Nifty 50 · dual axis</h2><div id="sipNifty" class="plot"></div><p class="warn">The capstone reference for SIP inflow is ₹31,002 Cr in Dec 2025. Nifty 50 is shown from supplied close values; inspect the benchmark quality note before interpreting relative trends.</p></div><div class="grid"><div class="panel"><h2>Category inflow heatmap · available period</h2><div id="categoryHeat" class="plot"></div></div><div class="panel"><h2>Top 5 categories by net inflow · FY25</h2><div id="topCats" class="plot"></div></div></div></section>
<div class="footer">Bluestock Fintech · Mutual Fund Analytics · All interactive charts include hover tooltips. Industry KPI cards follow capstone brief anchors; sample charts follow the ten supplied AMC datasets.</div></div>
<div id="drillModal" class="modal"><div class="modalbox"><div class="modalhead"><h2 id="detailTitle">Fund NAV detail</h2><button id="closeModal">Close</button></div><div id="detailPlot" class="detailplot"></div><div id="detailStats" class="note"></div></div></div>
<script>
const D=JSON.parse(__DATA__); const C={navy:'#123b67',blue:'#1e6aa8',green:'#00a884',gold:'#e2a83b',red:'#dc5b62',muted:'#63748a',grid:'#e8eef4'};
const base={paper_bgcolor:'white',plot_bgcolor:'white',font:{family:'Segoe UI,Arial,sans-serif',color:'#152338',size:11},margin:{l:55,r:28,t:20,b:48},hoverlabel:{bgcolor:'white',font:{color:'#152338'}},xaxis:{gridcolor:C.grid},yaxis:{gridcolor:C.grid}};
const fmt=(v,d=1)=>Number.isFinite(+v)?(+v).toFixed(d):'—'; const money=(v)=>'₹'+(+v||0).toLocaleString('en-IN',{maximumFractionDigits:0});
function uniq(a,k){return [...new Set(a.map(x=>x[k]).filter(Boolean))].sort()}; function fillSelect(id,vals,all='All'){const s=document.getElementById(id);s.innerHTML=`<option value="">${all}</option>`+vals.map(v=>`<option>${v}</option>`).join('')}
// Page navigation
document.querySelectorAll('.nav button').forEach(b=>b.onclick=()=>{document.querySelectorAll('.nav button').forEach(x=>x.classList.remove('active'));b.classList.add('active');document.querySelectorAll('.page').forEach(p=>p.classList.toggle('active',p.id===b.dataset.page));setTimeout(()=>document.querySelectorAll('.page.active .plot').forEach(x=>{if(x.data)Plotly.Plots.resize(x)}),80)});
// Overview charts
const houses=uniq(D.aum,'fund_house'); let aumTr=houses.map((h,i)=>{let r=D.aum.filter(x=>x.fund_house===h).sort((a,b)=>a.date.localeCompare(b.date));return {type:'scatter',mode:'lines+markers',name:h,x:r.map(x=>x.date),y:r.map(x=>x.aum_lakh_crore),line:{color:['#1e6aa8','#00a884','#7a64c8','#e2a83b','#e1784f','#54a7a0','#4267a9','#b4578a','#889a3d','#7b8190'][i],width:2},hovertemplate:'%{x}<br>%{y:.2f} L Cr<extra>'+h+'</extra>'}});
Plotly.newPlot('aumTrend',aumTr,{...base,legend:{orientation:'h',y:-.22},xaxis:{...base.xaxis,title:'Snapshot date'},yaxis:{...base.yaxis,title:'AUM (₹ lakh crore)'},hovermode:'x unified'},{responsive:true,displaylogo:false});
const latest=D.aum.filter(x=>x.date.startsWith('2025')).sort((a,b)=>b.date.localeCompare(a.date)).filter((x,i,a)=>a.findIndex(y=>y.fund_house===x.fund_house)===i).sort((a,b)=>a.aum_lakh_crore-b.aum_lakh_crore);
Plotly.newPlot('aumBars',[{type:'bar',orientation:'h',y:latest.map(x=>x.fund_house),x:latest.map(x=>x.aum_lakh_crore),marker:{color:latest.map(x=>x.fund_house.includes('SBI')?C.green:C.blue)},text:latest.map(x=>'₹'+fmt(x.aum_lakh_crore,2)+' L Cr'),textposition:'outside',hovertemplate:'%{y}<br>₹%{x:.2f} lakh crore<extra></extra>'}],{...base,margin:{l:160,r:70,t:10,b:45},xaxis:{...base.xaxis,title:'AUM (₹ lakh crore)'},yaxis:{...base.yaxis,gridcolor:'white'}},{responsive:true,displaylogo:false});
// Performance selectors, scatter, sortable scorecard and drill-through
fillSelect('houseFilter',uniq(D.score,'fund_house'));fillSelect('categoryFilter',uniq(D.score,'category'));fillSelect('planFilter',uniq(D.score,'plan'));
fillSelect('fundSelect',D.score.sort((a,b)=>b.fund_score_0_100-a.fund_score_0_100).map(x=>x.scheme_name),'Choose fund');
const getPerfFiltered=()=>D.perf.filter(x=>(!houseFilter.value||x.fund_house===houseFilter.value)&&(!categoryFilter.value||x.category===categoryFilter.value)&&(!planFilter.value||x.plan===planFilter.value));
function renderScatter(){let rows=getPerfFiltered();Plotly.react('perfScatter',[{type:'scatter',mode:'markers',x:rows.map(x=>x.return_3yr_pct),y:rows.map(x=>x.std_dev_ann_pct),text:rows.map(x=>x.scheme_name),customdata:rows.map(x=>[x.fund_house,x.sub_category,x.aum_crore,x.sharpe_ratio,x.fund_score_0_100]),marker:{size:rows.map(x=>Math.max(9,Math.sqrt(+x.aum_crore||1)/12)),color:rows.map(x=>x.fund_score_0_100),colorscale:'Viridis',showscale:true,colorbar:{title:'Score'},opacity:.82,line:{color:'white',width:1}},hovertemplate:'%{text}<br>3Y return %{x:.2f}%<br>Risk %{y:.1f}%<br>%{customdata[0]} · %{customdata[1]}<br>AUM ₹%{customdata[2]:,.0f} Cr<br>Sharpe %{customdata[3]:.2f} · Score %{customdata[4]:.1f}<extra></extra>'}],{...base,xaxis:{...base.xaxis,title:'3-year return (%)'},yaxis:{...base.yaxis,title:'Annualized standard deviation (%)'}},{responsive:true,displaylogo:false})}
let sortKey='fund_score_0_100',sortDir=-1;
function renderTable(){let rows=D.score.filter(x=>(!houseFilter.value||x.fund_house===houseFilter.value)&&(!categoryFilter.value||x.category===categoryFilter.value)&&(!planFilter.value||x.plan===planFilter.value)).sort((a,b)=>{let x=a[sortKey],y=b[sortKey];return (typeof x==='string'?String(x).localeCompare(String(y)):(+x-(+y)))*sortDir});document.querySelector('#scoreTable tbody').innerHTML=rows.map(x=>`<tr data-code="${x.amfi_code}"><td>${x.scheme_name}</td><td>${fmt(x.cagr_3yr_pct)}%</td><td>${fmt(x.sharpe_ratio,2)}</td><td>${fmt(x.alpha_annualized_pct)}%</td><td><b>${fmt(x.fund_score_0_100)}</b></td></tr>`).join('');document.querySelectorAll('#scoreTable tbody tr').forEach(r=>r.onclick=()=>openDrill(r.dataset.code))}
function renderNav(code){let f=D.score.find(x=>x.amfi_code===code)||D.score[0];if(!f)return;fundSelect.value=f.scheme_name;document.getElementById('navChartTitle').textContent=f.scheme_name+' · NAV vs Nifty 50 and Nifty 100';let end=new Date('2026-05-29'),start=new Date(end);start.setFullYear(start.getFullYear()-3);let d0=start.toISOString().slice(0,10);let n=D.nav.filter(x=>x.amfi_code===f.amfi_code&&x.date>=d0).sort((a,b)=>a.date.localeCompare(b.date));let traces=[];if(n.length)traces.push({type:'scatter',mode:'lines',name:f.scheme_name,x:n.map(x=>x.date),y:n.map(x=>100*x.nav/n[0].nav),line:{color:C.green,width:2.5},hovertemplate:'%{x}<br>Index %{y:.1f}<extra>NAV</extra>'});['NIFTY50','NIFTY100'].forEach((name,i)=>{let b=D.bench.filter(x=>x.index_name===name&&x.date>=d0).sort((a,b)=>a.date.localeCompare(b.date));if(b.length)traces.push({type:'scatter',mode:'lines',name:name,x:b.map(x=>x.date),y:b.map(x=>100*x.close_value/b[0].close_value),line:{color:i?C.navy:C.red,dash:i?'dot':'dash',width:2},hovertemplate:'%{x}<br>Index %{y:.1f}<extra>'+name+'</extra>'})});Plotly.react('navCompare',traces,{...base,xaxis:{...base.xaxis,title:'Date'},yaxis:{...base.yaxis,title:'Growth of 100'},legend:{orientation:'h',y:-.25}},{responsive:true,displaylogo:false})}
function openDrill(code){let f=D.score.find(x=>x.amfi_code===code);if(!f)return;document.getElementById('detailTitle').textContent='NAV detail · '+f.scheme_name;let end=new Date('2026-05-29'),start=new Date(end);start.setFullYear(start.getFullYear()-3);let d0=start.toISOString().slice(0,10);let n=D.nav.filter(x=>x.amfi_code===code&&x.date>=d0).sort((a,b)=>a.date.localeCompare(b.date));let traces=[{type:'scatter',mode:'lines',name:'Fund NAV (indexed)',x:n.map(x=>x.date),y:n.map(x=>100*x.nav/n[0].nav),line:{color:C.green,width:2.5}}];['NIFTY50','NIFTY100'].forEach((name,i)=>{let b=D.bench.filter(x=>x.index_name===name&&x.date>=d0).sort((a,b)=>a.date.localeCompare(b.date));traces.push({type:'scatter',mode:'lines',name:name,x:b.map(x=>x.date),y:b.map(x=>100*x.close_value/b[0].close_value),line:{color:i?C.navy:C.red,dash:i?'dot':'dash',width:2}})});Plotly.newPlot('detailPlot',traces,{...base,height:480,xaxis:{...base.xaxis,title:'Date'},yaxis:{...base.yaxis,title:'Index (first observation = 100)'},legend:{orientation:'h',y:-.2}},{responsive:true,displaylogo:false});document.getElementById('detailStats').textContent=`3Y return ${fmt(f.cagr_3yr_pct)}% · Sharpe ${fmt(f.sharpe_ratio,2)} · Alpha ${fmt(f.alpha_annualized_pct)}% · Fund score ${fmt(f.fund_score_0_100)}/100. Benchmark lines use supplied close values.`;document.getElementById('drillModal').classList.add('show');renderNav(code)}
document.querySelectorAll('#scoreTable th').forEach(h=>h.onclick=()=>{sortKey=h.dataset.sort;sortDir*=-1;renderTable()});[houseFilter,categoryFilter,planFilter].forEach(x=>x.onchange=()=>{renderScatter();renderTable()});fundSelect.onchange=()=>{let f=D.score.find(x=>x.scheme_name===fundSelect.value);if(f)renderNav(f.amfi_code)};renderScatter();renderTable();renderNav(D.score[0].amfi_code);
document.getElementById('closeModal').onclick=()=>document.getElementById('drillModal').classList.remove('show');document.getElementById('drillModal').onclick=e=>{if(e.target.id==='drillModal')e.target.classList.remove('show')};
// Investor slicers and responsive aggregation
fillSelect('stateFilter',uniq(D.tx,'state'));fillSelect('ageFilter',uniq(D.tx,'age_group'));fillSelect('tierFilter',uniq(D.tx,'city_tier'));
function filteredTx(){return D.tx.filter(x=>(!stateFilter.value||x.state===stateFilter.value)&&(!ageFilter.value||x.age_group===ageFilter.value)&&(!tierFilter.value||x.city_tier===tierFilter.value))}
function renderInvestors(){let rows=filteredTx(),sipRows=rows.filter(x=>x.transaction_type==='SIP');let states={};sipRows.forEach(x=>states[x.state]=(states[x.state]||0)+(+x.amount_inr||0));let st=Object.entries(states).sort((a,b)=>a[1]-b[1]);Plotly.react('stateBar',[{type:'bar',orientation:'h',y:st.map(x=>x[0]),x:st.map(x=>x[1]/1e7),marker:{color:C.blue},hovertemplate:'%{y}<br>₹%{x:.2f} Cr<extra>SIP value</extra>'}],{...base,margin:{l:130,r:30,t:10,b:45},xaxis:{...base.xaxis,title:'SIP transaction value (₹ crore)'},yaxis:{...base.yaxis,gridcolor:'white'}},{responsive:true,displaylogo:false});let mix={};rows.forEach(x=>mix[x.transaction_type]=(mix[x.transaction_type]||0)+(+x.amount_inr||0));Plotly.react('typeDonut',[{type:'pie',hole:.56,labels:Object.keys(mix),values:Object.values(mix),marker:{colors:[C.green,C.blue,C.gold]},textinfo:'label+percent',hovertemplate:'%{label}<br>₹%{value:,.0f}<extra></extra>'}],{...base,showlegend:true,legend:{orientation:'h',y:-.15}},{responsive:true,displaylogo:false});let ag={};sipRows.forEach(x=>{(ag[x.age_group]??=[]).push(+x.amount_inr||0)});let ages=Object.keys(ag).sort((a,b)=>['18-25','26-35','36-45','46-55','56+'].indexOf(a)-['18-25','26-35','36-45','46-55','56+'].indexOf(b));Plotly.react('ageBar',[{type:'bar',x:ages,y:ages.map(x=>ag[x].reduce((a,b)=>a+b,0)/ag[x].length),marker:{color:C.green},text:ages.map(x=>ag[x].length+' SIPs'),hovertemplate:'Age %{x}<br>Avg ₹%{y:,.0f}<br>%{text}<extra></extra>'}],{...base,xaxis:{...base.xaxis,title:'Age group'},yaxis:{...base.yaxis,title:'Average SIP amount (₹)'}},{responsive:true,displaylogo:false});let months={};rows.forEach(x=>{let m=x.transaction_date.slice(0,7);months[m]=(months[m]||0)+1});let mm=Object.keys(months).sort();Plotly.react('monthlyVolume',[{type:'scatter',mode:'lines+markers',x:mm,y:mm.map(x=>months[x]),line:{color:C.blue,width:2},marker:{size:5},hovertemplate:'%{x}<br>%{y:,} transactions<extra></extra>'}],{...base,xaxis:{...base.xaxis,title:'Month'},yaxis:{...base.yaxis,title:'Transactions'}},{responsive:true,displaylogo:false})}
[stateFilter,ageFilter,tierFilter].forEach(x=>x.onchange=renderInvestors);renderInvestors();
// SIP + market trend, category heatmap and FY25 ranking
let nifty=D.bench.filter(x=>x.index_name==='NIFTY50'&&x.date<'2026-01-01').sort((a,b)=>a.date.localeCompare(b.date));Plotly.newPlot('sipNifty',[{type:'bar',name:'SIP inflow (₹ Cr)',x:D.sip.map(x=>x.month),y:D.sip.map(x=>x.sip_inflow_crore),marker:{color:C.green,opacity:.78},hovertemplate:'%{x}<br>₹%{y:,.0f} Cr<extra>SIP</extra>',yaxis:'y'},{type:'scatter',mode:'lines',name:'Nifty 50 close · supplied',x:nifty.map(x=>x.date),y:nifty.map(x=>x.close_value),line:{color:C.blue,width:2},hovertemplate:'%{x}<br>%{y:,.0f}<extra>Nifty 50</extra>',yaxis:'y2'}],{...base,xaxis:{...base.xaxis,title:'Month'},yaxis:{...base.yaxis,title:'SIP inflow (₹ crore)'},yaxis2:{title:'Nifty 50 close (right axis)',overlaying:'y',side:'right',showgrid:false},legend:{orientation:'h',y:-.22},barmode:'overlay'},{responsive:true,displaylogo:false});
let cats=[...new Set(D.cat.map(x=>x.category))].sort(),monthsCat=[...new Set(D.cat.map(x=>x.month))].sort(),z=cats.map(c=>monthsCat.map(m=>{let x=D.cat.find(r=>r.category===c&&r.month===m);return x?x.net_inflow_crore:null}));Plotly.newPlot('categoryHeat',[{type:'heatmap',x:monthsCat,y:cats,z:z,colorscale:'YlGnBu',colorbar:{title:'₹ Cr'},hovertemplate:'%{y}<br>%{x}<br>₹%{z:,.0f} Cr<extra></extra>'}],{...base,xaxis:{...base.xaxis,tickangle:-40,title:'Month'},yaxis:{...base.yaxis,title:'Category'}},{responsive:true,displaylogo:false});let fy=D.cat.filter(x=>x.month>='2024-04-01'&&x.month<='2025-03-31'),tot={};fy.forEach(x=>tot[x.category]=(tot[x.category]||0)+x.net_inflow_crore);let top=Object.entries(tot).sort((a,b)=>a[1]-b[1]).slice(-5);Plotly.newPlot('topCats',[{type:'bar',orientation:'h',y:top.map(x=>x[0]),x:top.map(x=>x[1]),marker:{color:C.blue},text:top.map(x=>'₹'+Math.round(x[1]).toLocaleString('en-IN')+' Cr'),textposition:'outside',hovertemplate:'%{y}<br>₹%{x:,.0f} Cr<extra></extra>'}],{...base,margin:{l:130,r:70,t:10,b:45},xaxis:{...base.xaxis,title:'Net inflow (₹ crore)'},yaxis:{...base.yaxis,gridcolor:'white'}},{responsive:true,displaylogo:false});
</script></body></html>'''


def main():
    """Load project data and export dashboard images, PDF and HTML."""
    d = load_data()
    build_page_pngs(d)
    build_interactive_html(d)
    print(f"Built four page PNGs and PDF under {OUT}")
    print(f"Built interactive dashboard: {OUT / 'bluestock_mf_dashboard.html'}")


if __name__ == "__main__":
    main()
