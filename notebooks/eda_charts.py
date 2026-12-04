"""Chart builders for EDA_Analysis.ipynb; save report-ready PNGs as they render."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import seaborn as sns


def _load(root: Path) -> dict[str, pd.DataFrame]:
    """Load processed source frames used by the EDA exhibits."""
    folder = root / "data" / "processed"
    names = {
        "funds": "01_fund_master.csv", "nav": "02_nav_history.csv", "aum": "03_aum_by_fund_house.csv",
        "sip": "04_monthly_sip_inflows.csv", "category": "05_category_inflows.csv",
        "folios": "06_industry_folio_count.csv", "performance": "07_scheme_performance.csv",
        "transactions": "08_investor_transactions.csv", "holdings": "09_portfolio_holdings.csv",
        "benchmarks": "10_benchmark_indices.csv",
    }
    data = {key: pd.read_csv(folder / filename) for key, filename in names.items()}
    dates = {"nav":"date", "aum":"date", "sip":"month", "category":"month", "folios":"month",
             "transactions":"transaction_date", "holdings":"portfolio_date", "benchmarks":"date"}
    for key, column in dates.items():
        data[key][column] = pd.to_datetime(data[key][column])
    for key in ("funds", "nav", "performance", "transactions", "holdings"):
        data[key]["amfi_code"] = data[key]["amfi_code"].astype(str)
    data["nav"] = data["nav"].merge(data["funds"][["amfi_code","scheme_name","fund_house","category"]], on="amfi_code", how="left")
    data["nav"]["nav_index"] = data["nav"]["nav"] / data["nav"].groupby("amfi_code")["nav"].transform("first") * 100
    return data


def _save(fig, out: Path, filename: str):
    """Save a report-quality PNG and close its Matplotlib figure."""
    fig.savefig(out / filename, dpi=180, bbox_inches="tight", facecolor="white")
    return fig


def create_figures(root: Path, out: Path):
    """Return 25 notebook figures and write one PNG per chart to *out*."""
    out.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", context="notebook", palette="deep")
    plt.rcParams.update({"figure.dpi":120,"savefig.dpi":180,"axes.titleweight":"bold","figure.max_open_warning":30})
    d = _load(root)
    funds, nav, aum, sip, category = d["funds"], d["nav"], d["aum"], d["sip"], d["category"]
    folios, perf, tx, holdings, benchmarks = d["folios"], d["performance"], d["transactions"], d["holdings"], d["benchmarks"]
    charts = []

    # 1. Plotly daily NAV lines for every scheme; save a Matplotlib PNG counterpart.
    n24 = benchmarks[(benchmarks.index_name == "NIFTY50") & (benchmarks.date.dt.year == 2024)].sort_values("date").copy()
    n24["drawdown"] = n24.close_value / n24.close_value.cummax() - 1
    trough_idx = n24.drawdown.idxmin(); trough = n24.loc[trough_idx,"date"]
    peak_idx = n24.loc[:trough_idx,"close_value"].idxmax(); peak = n24.loc[peak_idx,"date"]
    dd_label = f"Supplied NIFTY50 max drawdown {n24.loc[trough_idx,'drawdown']:.1%}"
    plot = px.line(nav, x="date", y="nav", color="scheme_name", hover_data=["amfi_code","fund_house"],
                   title="Daily NAV — all schemes (2022 through available 2026 data)",
                   labels={"date":"Date","nav":"NAV (₹ per unit)"})
    plot.update_traces(line={"width":1}, opacity=.7)
    plot.update_layout(height=680, template="plotly_white", hovermode="x unified", legend_title="Scheme")
    plot.add_vrect(x0="2023-01-01",x1="2023-12-31",fillcolor="green",opacity=.08,line_width=0,annotation_text="2023 rally window")
    plot.add_vrect(x0=peak,x1=trough,fillcolor="red",opacity=.10,line_width=0,annotation_text=dd_label)
    charts.append(("Chart 1 — Daily NAV for all 40 schemes",plot))
    fig,ax=plt.subplots(figsize=(14,7))
    for _,g in nav.sort_values("date").groupby("amfi_code"):
        ax.plot(g.date,g.nav,lw=.65,alpha=.55)
    ax.axvspan(pd.Timestamp("2023-01-01"),pd.Timestamp("2023-12-31"),color="green",alpha=.07)
    ax.axvspan(peak,trough,color="red",alpha=.09)
    ax.set(title="Daily NAV — all 40 schemes",xlabel="Date",ylabel="NAV (₹ per unit)")
    _save(fig,out,"01_nav_all_40_schemes.png"); charts[-1]=(charts[-1][0],plot)

    # 2. Normalized NAV comparison.
    fig,ax=plt.subplots(figsize=(14,7))
    for _,g in nav.sort_values("date").groupby("amfi_code"):
        ax.plot(g.date,g.nav_index,lw=.8,alpha=.55)
    ax.axhline(100,color="black",lw=.8,ls="--"); ax.axvspan(peak,trough,color="red",alpha=.08)
    ax.set(title="NAV indexed to 100 at each scheme's first observation",xlabel="Date",ylabel="NAV index")
    _save(fig,out,"02_nav_indexed_all_schemes.png"); charts.append(("Chart 2 — Scheme NAV indexed to 100",fig))

    # 3–4. Year-end and 2025 AUM.
    ay=aum.copy(); ay["year"]=ay.date.dt.year; ay=ay.sort_values("date").groupby(["year","fund_house"],as_index=False).tail(1)
    fig,ax=plt.subplots(figsize=(14,7)); sns.barplot(data=ay,x="year",y="aum_lakh_crore",hue="fund_house",ax=ax)
    ax.set(title="Year-end AUM by fund house (latest annual observation)",xlabel="Year",ylabel="AUM (₹ lakh crore)")
    ax.legend(title="Fund house",bbox_to_anchor=(1.02,1),loc="upper left"); _save(fig,out,"03_aum_grouped_by_house_year.png")
    charts.append(("Chart 3 — AUM by fund house and year",fig))
    a25=ay[ay.year==2025].sort_values("aum_lakh_crore")
    fig,ax=plt.subplots(figsize=(11,6)); colors=["#10a37f" if h=="SBI Mutual Fund" else "#176b87" for h in a25.fund_house]
    ax.barh(a25.fund_house,a25.aum_lakh_crore,color=colors)
    for y,v in enumerate(a25.aum_lakh_crore): ax.text(v+.07,y,f"₹{v:.2f} L Cr",va="center",fontsize=8)
    ax.set_xlim(right=a25.aum_lakh_crore.max()*1.18)
    ax.set(title="Fund-house AUM — latest 2025 snapshot",xlabel="AUM (₹ lakh crore)",ylabel="")
    _save(fig,out,"04_aum_2025_ranking.png"); charts.append(("Chart 4 — 2025 year-end AUM ranking",fig))

    # 5–6. SIP trend and growth.
    sip=sip.sort_values("month"); rec=sip.loc[sip.sip_inflow_crore.idxmax()]
    plot=go.Figure(go.Scatter(x=sip.month,y=sip.sip_inflow_crore,mode="lines+markers",name="SIP inflow",line={"color":"#176b87","width":2.5}))
    plot.add_annotation(x=rec.month,y=rec.sip_inflow_crore,text=f"Observed high ₹{rec.sip_inflow_crore:,} Cr<br>{rec.month:%b %Y}",showarrow=True,arrowhead=2)
    plot.update_layout(title="Monthly SIP inflow (Jan 2022–Dec 2025)",xaxis_title="Month",yaxis_title="SIP inflow (₹ crore)",template="plotly_white",height=500)
    charts.append(("Chart 5 — Monthly SIP inflows",plot))
    fig,ax=plt.subplots(figsize=(13,5)); ax.plot(sip.month,sip.sip_inflow_crore,marker="o",ms=3,color="#176b87")
    ax.scatter([rec.month],[rec.sip_inflow_crore],color="red",zorder=3)
    ax.annotate(f"₹{rec.sip_inflow_crore:,} Cr\n{rec.month:%b %Y}",(rec.month,rec.sip_inflow_crore),xytext=(-65,18),textcoords="offset points",arrowprops={"arrowstyle":"->"})
    ax.set(title="Monthly SIP inflow",xlabel="Month",ylabel="SIP inflow (₹ crore)"); ax.grid(alpha=.25)
    _save(fig,out,"05_sip_inflow_monthly.png")
    fig,ax=plt.subplots(figsize=(12,5)); ax.plot(sip.month,sip.yoy_growth_pct,marker="o",ms=3,color="#9467bd"); ax.axhline(0,color="black",lw=.8)
    ax.set(title="Source-reported SIP inflow YoY growth",xlabel="Month",ylabel="Growth (%)"); ax.grid(alpha=.25)
    _save(fig,out,"06_sip_yoy_growth.png"); charts.append(("Chart 6 — SIP year-over-year growth",fig))

    # 7–8. Category inflow heatmap and ranking.
    cat=category.copy(); cat["month_label"]=cat.month.dt.strftime("%b %y")
    order=cat.sort_values("month").month_label.drop_duplicates().tolist(); pivot=cat.pivot(index="category",columns="month_label",values="net_inflow_crore").reindex(columns=order)
    fig,ax=plt.subplots(figsize=(15,7)); sns.heatmap(pivot,cmap="YlGnBu",center=0,linewidths=.25,cbar_kws={"label":"Net inflow (₹ crore)"},ax=ax)
    ax.set(title="Monthly category net inflow (Apr 2024–Mar 2025)",xlabel="Month",ylabel="Category"); plt.xticks(rotation=45,ha="right")
    _save(fig,out,"07_category_inflow_heatmap.png"); charts.append(("Chart 7 — Category inflow heatmap",fig))
    totals=category.groupby("category",as_index=False).net_inflow_crore.sum().sort_values("net_inflow_crore")
    fig,ax=plt.subplots(figsize=(11,7)); ax.barh(totals.category,totals.net_inflow_crore,color=sns.color_palette("crest",len(totals)))
    ax.set(title="Cumulative category net inflow over the available period",xlabel="Net inflow (₹ crore)",ylabel="")
    _save(fig,out,"08_category_inflow_totals.png"); charts.append(("Chart 8 — Cumulative category inflows",fig))

    # 9–14. Investor demographics and geography.
    investors=tx.drop_duplicates("investor_id"); age=investors.age_group.value_counts().reindex(["18-25","26-35","36-45","46-55","56+"]).dropna()
    fig,ax=plt.subplots(figsize=(8,7)); w,_,_=ax.pie(age,autopct="%1.1f%%",startangle=90,pctdistance=.78,wedgeprops={"width":.42,"edgecolor":"white"})
    ax.legend(w,[f"{k}: {v:,}" for k,v in age.items()],title="Distinct investors",loc="center left",bbox_to_anchor=(1,.5)); ax.set(title="Investor age distribution")
    _save(fig,out,"09_investor_age_distribution.png"); charts.append(("Chart 9 — Investor age distribution",fig))
    sip_tx=tx[tx.transaction_type=="SIP"].copy(); age_order=[x for x in ["18-25","26-35","36-45","46-55","56+"] if x in sip_tx.age_group.unique()]
    fig,ax=plt.subplots(figsize=(10,6)); sns.boxplot(data=sip_tx,x="age_group",y="amount_inr",order=age_order,showfliers=False,color="#72b7b2",ax=ax)
    ax.set_yscale("log"); ax.set(title="SIP amount by age group (log scale; outliers hidden)",xlabel="Age group",ylabel="Amount (₹)")
    _save(fig,out,"10_sip_ticket_by_age.png"); charts.append(("Chart 10 — SIP ticket size by age group",fig))
    gender=investors.gender.value_counts(); fig,ax=plt.subplots(figsize=(7,6)); ax.pie(gender,labels=[f"{k} ({v:,})" for k,v in gender.items()],autopct="%1.1f%%",startangle=90,wedgeprops={"edgecolor":"white"})
    ax.set(title="Gender split among distinct investor IDs"); _save(fig,out,"11_gender_split.png"); charts.append(("Chart 11 — Gender split",fig))
    fig,ax=plt.subplots(figsize=(8,5)); sns.boxplot(data=sip_tx,x="gender",y="amount_inr",hue="gender",legend=False,showfliers=False,palette="Set2",ax=ax); ax.set_yscale("log")
    ax.set(title="SIP ticket size by gender (log scale)",xlabel="Gender",ylabel="Amount (₹)"); _save(fig,out,"12_sip_ticket_by_gender.png"); charts.append(("Chart 12 — SIP ticket size by gender",fig))
    state=sip_tx.groupby("state",as_index=False).amount_inr.sum().sort_values("amount_inr"); state["crore"]=state.amount_inr/1e7
    fig,ax=plt.subplots(figsize=(10,7)); ax.barh(state.state,state.crore,color="#4c78a8"); ax.set(title="SIP transaction amount by state",xlabel="SIP amount (₹ crore)",ylabel="")
    _save(fig,out,"13_sip_amount_by_state.png"); charts.append(("Chart 13 — SIP amount by state",fig))
    tier=sip_tx.groupby("city_tier").amount_inr.sum().reindex(["T30","B30"]).dropna(); fig,ax=plt.subplots(figsize=(7,6))
    ax.pie(tier,labels=[f"{k} (₹{v/1e7:,.1f} Cr)" for k,v in tier.items()],autopct="%1.1f%%",startangle=90,wedgeprops={"width":.42,"edgecolor":"white"})
    ax.set(title="SIP transaction value by city tier"); _save(fig,out,"14_t30_b30_sip_pie.png"); charts.append(("Chart 14 — T30 vs B30 SIP amount",fig))

    # 15–16. Folio totals and composition.
    folios=folios.sort_values("month"); fig,ax=plt.subplots(figsize=(12,5)); ax.plot(folios.month,folios.total_folios_crore,marker="o",color="#176b87")
    for level in [15,20,25]:
        hit=folios[folios.total_folios_crore>=level].head(1)
        if not hit.empty:
            r=hit.iloc[0]; ax.scatter(r.month,r.total_folios_crore,color="red",zorder=3); ax.annotate(f"{level} Cr\n{r.month:%b %Y}",(r.month,r.total_folios_crore),xytext=(5,9),textcoords="offset points",fontsize=8)
    for idx in [0,len(folios)-1]:
        r=folios.iloc[idx]; ax.annotate(f"{r.total_folios_crore:.2f} Cr",(r.month,r.total_folios_crore),xytext=(5,-18),textcoords="offset points")
    ax.set(title="Industry folio growth",xlabel="Month",ylabel="Folios (crore)"); ax.grid(alpha=.25); _save(fig,out,"15_folio_count_growth.png"); charts.append(("Chart 15 — Folio count growth",fig))
    cols=["equity_folios_crore","debt_folios_crore","hybrid_folios_crore","others_folios_crore"]
    fig,ax=plt.subplots(figsize=(12,5)); ax.stackplot(folios.month,*[folios[c] for c in cols],labels=[c.replace("_folios_crore","").title() for c in cols],alpha=.82)
    ax.set(title="Folio composition",xlabel="Month",ylabel="Folios (crore)"); ax.legend(loc="upper left",ncol=4)
    _save(fig,out,"16_folio_composition.png"); charts.append(("Chart 16 — Folio composition",fig))

    # 17. Correlation on observed trading dates for one fund from each AMC.
    selected=funds.sort_values("amfi_code").drop_duplicates("fund_house").sort_values("fund_house").head(10)
    observed=nav[~nav.is_imputed.astype(str).str.lower().isin(["true","1"])].copy()
    wide=observed[observed.amfi_code.isin(selected.amfi_code)].pivot(index="date",columns="amfi_code",values="nav").sort_index()
    returns=wide.pct_change(fill_method=None).rename(columns=selected.set_index("amfi_code").fund_house.to_dict())
    corr=returns.corr(min_periods=60); fig,ax=plt.subplots(figsize=(10,8)); sns.heatmap(corr,cmap="vlag",vmin=-1,vmax=1,center=0,annot=True,fmt=".2f",square=True,ax=ax,cbar_kws={"label":"Correlation"})
    ax.set(title="Observed daily NAV return correlation — one scheme per AMC"); plt.xticks(rotation=45,ha="right"); plt.yticks(rotation=0)
    _save(fig,out,"17_nav_return_correlation_10_funds.png"); charts.append(("Chart 17 — NAV return correlation matrix",fig))

    # 18. Equal-weighted sector share, normalized within each scheme.
    eq=holdings.merge(funds[["amfi_code","category"]],on="amfi_code",how="left"); eq=eq[eq.category=="Equity"]
    by_fund=eq.groupby(["amfi_code","sector"]).weight_pct.sum().unstack(fill_value=0); by_fund=by_fund.div(by_fund.sum(axis=1),axis=0); sector=by_fund.mean().sort_values(ascending=False)
    fig,ax=plt.subplots(figsize=(9,8)); w,_=ax.pie(sector,startangle=90,counterclock=False,wedgeprops={"width":.42,"edgecolor":"white"})
    ax.legend(w,[f"{k}: {v:.1%}" for k,v in sector.items()],title="Mean scheme share",loc="center left",bbox_to_anchor=(1,.5)); ax.set(title="Equal-weighted sector allocation across equity schemes")
    _save(fig,out,"18_sector_allocation_donut.png"); charts.append(("Chart 18 — Sector allocation",fig))

    # 19–21. Scheme performance exploration.
    pp=perf.merge(funds[["amfi_code","sub_category"]],on="amfi_code",how="left"); order=pp.groupby("sub_category").return_3yr_pct.median().sort_values().index
    fig,ax=plt.subplots(figsize=(12,7)); sns.boxplot(data=pp,x="sub_category",y="return_3yr_pct",order=order,showfliers=False,color="#72b7b2",ax=ax)
    ax.set(title="Three-year returns by sub-category",xlabel="Sub-category",ylabel="3-year return (%)"); plt.xticks(rotation=45,ha="right")
    _save(fig,out,"19_return_3yr_by_category.png"); charts.append(("Chart 19 — Three-year returns by category",fig))
    fig,ax=plt.subplots(figsize=(9,6)); sns.scatterplot(data=pp,x="expense_ratio_pct",y="return_5yr_pct",hue="risk_grade",style="risk_grade",s=85,ax=ax)
    ax.set(title="Expense ratio vs five-year return",xlabel="Expense ratio (%)",ylabel="Five-year return (%)"); ax.legend(title="Risk grade",bbox_to_anchor=(1.02,1),loc="upper left")
    _save(fig,out,"20_expense_ratio_vs_return_5yr.png"); charts.append(("Chart 20 — Expense ratio vs five-year return",fig))
    risk=perf.groupby("risk_grade",as_index=False).agg(mean_return=("return_3yr_pct","mean"),n=("amfi_code","count")).sort_values("mean_return")
    fig,ax=plt.subplots(figsize=(9,5)); bars=ax.bar(risk.risk_grade,risk.mean_return,color=sns.color_palette("flare",len(risk)))
    for bar,n in zip(bars,risk.n): ax.text(bar.get_x()+bar.get_width()/2,bar.get_height(),f"n={n}",ha="center",va="bottom",fontsize=8)
    ax.set(title="Mean three-year return by source risk grade",xlabel="Risk grade",ylabel="Mean return (%)"); plt.xticks(rotation=25,ha="right")
    _save(fig,out,"21_risk_grade_mean_return.png"); charts.append(("Chart 21 — Risk grade vs return",fig))

    # 22. Benchmark series indexed to 100 with requested periods shaded.
    b=benchmarks.copy(); b["index100"]=b.close_value/b.groupby("index_name").close_value.transform("first")*100
    fig,ax=plt.subplots(figsize=(13,6))
    for name,g in b.sort_values("date").groupby("index_name"): ax.plot(g.date,g.index100,lw=1.1,label=name)
    ax.axvspan(pd.Timestamp("2023-01-01"),pd.Timestamp("2023-12-31"),color="green",alpha=.06); ax.axvspan(peak,trough,color="red",alpha=.1,label=dd_label)
    ax.set(title="Benchmark indices indexed to 100",xlabel="Date",ylabel="Index (first value = 100)"); ax.legend(ncol=2,bbox_to_anchor=(1.02,1),loc="upper left"); ax.grid(alpha=.22)
    _save(fig,out,"22_benchmark_indexed_and_correction.png"); charts.append(("Chart 22 — Benchmark indices and 2024 correction",fig))

    # 23–25. Transaction mix and ticket-size checks.
    summary=tx.groupby("transaction_type",as_index=False).agg(count=("transaction_id","count"),amount=("amount_inr","sum"))
    fig,axes=plt.subplots(1,2,figsize=(12,5)); sns.barplot(data=summary,x="transaction_type",y="count",hue="transaction_type",legend=False,ax=axes[0]); sns.barplot(data=summary,x="transaction_type",y="amount",hue="transaction_type",legend=False,ax=axes[1])
    axes[0].set(title="Transaction count",xlabel="Type",ylabel="Rows"); axes[1].set(title="Transaction value",xlabel="Type",ylabel="Amount (₹)"); fig.suptitle("Transaction mix")
    _save(fig,out,"23_transaction_type_mix.png"); charts.append(("Chart 23 — Transaction mix",fig))
    tx=tx.copy(); tx["month"]=tx.transaction_date.dt.to_period("M").dt.to_timestamp(); txm=tx.groupby(["month","transaction_type"],as_index=False).amount_inr.sum()
    fig,ax=plt.subplots(figsize=(13,5)); sns.lineplot(data=txm,x="month",y="amount_inr",hue="transaction_type",marker="o",ax=ax)
    ax.set(title="Monthly transaction value by type (Jan 2024–May 2025)",xlabel="Month",ylabel="Amount (₹)"); _save(fig,out,"24_monthly_transaction_value_by_type.png"); charts.append(("Chart 24 — Monthly transaction value by type",fig))
    fig,ax=plt.subplots(figsize=(8,5)); sns.boxplot(data=sip_tx,x="city_tier",y="amount_inr",hue="city_tier",order=["T30","B30"],legend=False,showfliers=False,palette="Set3",ax=ax); ax.set_yscale("log")
    ax.set(title="SIP ticket size by city tier",xlabel="City tier",ylabel="Amount (₹, log scale)"); _save(fig,out,"25_sip_ticket_by_city_tier.png"); charts.append(("Chart 25 — SIP ticket size by city tier",fig))

    return charts
