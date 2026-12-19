# BSMS 2386 — Assignment 2: Reading the Yield Curve
# Run in the folder containing this file and cleaned_mgs_yields(1).csv:
# python -m streamlit run app.py

from pathlib import Path
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go

# -------------------- PAGE CONFIG & STYLE --------------------
st.set_page_config(
    page_title="MGS | Yield Curve Dashboard",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');
html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
.stApp { background: #F5F7FB; }
.block-container { padding-top: 1.8rem; padding-bottom: 3rem; max-width: 1450px; }
h1, h2, h3 { font-family: 'Manrope', sans-serif; color: #14243A; }
.hero {
  background: linear-gradient(115deg, #10243D 0%, #1C4261 62%, #276579 100%);
  padding: 30px 34px; border-radius: 20px; color: white; margin-bottom: 20px;
}
.hero h1 { color: white !important; font-size: 2.15rem; margin: 4px 0 6px 0; }
.hero p { color: #D7E6F0; margin: 0; font-size: 0.98rem; }
.eyebrow { color: #9ED4D1; font-size: .76rem; font-weight: 700; letter-spacing: .14em; text-transform: uppercase; }
.metric-card {
  background: white; border: 1px solid #E5EAF1; border-radius: 16px;
  padding: 18px 20px; box-shadow: 0 4px 16px rgba(21,43,67,.045);
  min-height: 112px;
}
.metric-label { color: #64748B; font-size: .82rem; font-weight: 600; }
.metric-value { color: #14243A; font-family: 'Manrope',sans-serif; font-size: 1.8rem; font-weight: 800; margin-top: 5px; }
.metric-note { color: #7C8A9A; font-size: .76rem; margin-top: 3px; }
.section-card {
  background: white; border: 1px solid #E5EAF1; border-radius: 18px;
  padding: 20px 22px; box-shadow: 0 4px 16px rgba(21,43,67,.035);
}
.small-note { color: #64748B; font-size: .83rem; }
div[data-testid="stTabs"] button { font-weight: 600; }
div[data-testid="stMetric"] {
  background: white; border: 1px solid #E5EAF1; padding: 15px 18px;
  border-radius: 14px;
}
</style>
""", unsafe_allow_html=True)

START_DATE = pd.Timestamp("2025-12-01")
END_DATE = pd.Timestamp("2026-11-30")
TENURES = ["3y", "5y", "7y", "10y"]
TENURE_YEARS = {"3y": 3, "5y": 5, "7y": 7, "10y": 10}
CSV_CANDIDATES = [
    Path(__file__).with_name("cleaned_mgs_yields(1).csv"),
    Path(__file__).with_name("cleaned_mgs_yields.csv"),
    Path(__file__).with_name("benchmark_yields_daily.csv"),
    Path("cleaned_mgs_yields(1).csv"),
    Path("cleaned_mgs_yields.csv"),
    Path("benchmark_yields_daily.csv"),
]

# -------------------- DATA LOADING --------------------
@st.cache_data
def load_data(file_bytes=None, file_name=None):
    if file_bytes is not None:
        df = pd.read_csv(pd.io.common.BytesIO(file_bytes))
    else:
        found = next((p for p in CSV_CANDIDATES if p.exists()), None)
        if found is None:
            return None, None
        df = pd.read_csv(found)
        file_name = found.name

    df.columns = [str(c).strip().lower() for c in df.columns]
    required = {"date", "tenure", "close"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError("CSV is missing required column(s): " + ", ".join(sorted(missing)))

    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["tenure"] = df["tenure"].astype(str).str.lower().str.strip()
    df["close"] = pd.to_numeric(df["close"], errors="coerce")

    if "instrument" in df.columns:
        df["instrument"] = df["instrument"].astype(str).str.lower().str.strip()
        df = df[df["instrument"] == "mgs"].copy()

    before_drop = len(df)
    df = df.dropna(subset=["date", "close"]).copy()
    removed = before_drop - len(df)
    df = df[df["tenure"].isin(TENURES)]
    df = df[df["date"].between(START_DATE, END_DATE)]
    df = df.sort_values(["date", "tenure"]).drop_duplicates(["date", "tenure"], keep="last")
    return df, {"file_name": file_name or "uploaded CSV", "removed": removed}

try:
    data, data_info = load_data()
except Exception as exc:
    data, data_info = None, {"error": str(exc)}

# -------------------- HELPERS --------------------
def money(x):
    return f"RM {x:,.2f}"

def bond_price(yield_pct, years, face=1_000_000, coupon_rate=0.04):
    """Annual yield and coupon converted to semiannual periods."""
    periods = int(years * 2)
    periodic_yield = (float(yield_pct) / 100) / 2
    coupon_payment = face * coupon_rate / 2
    if periodic_yield == 0:
        return coupon_payment * periods + face
    return (
        coupon_payment * (1 - (1 + periodic_yield) ** (-periods)) / periodic_yield
        + face * (1 + periodic_yield) ** (-periods)
    )

def one_bp_sensitivity(yield_pct, years):
    """Average absolute price movement for +1 bp and -1 bp shocks."""
    base = bond_price(yield_pct, years)
    up = bond_price(yield_pct + 0.01, years)
    down = bond_price(yield_pct - 0.01, years)
    return (abs(up - base) + abs(down - base)) / 2

def get_endpoint(pivot, date, tenure):
    if date not in pivot.index or tenure not in pivot.columns or pd.isna(pivot.loc[date, tenure]):
        return np.nan
    return float(pivot.loc[date, tenure])

# -------------------- SIDEBAR --------------------
st.sidebar.markdown("## Dashboard controls")
uploaded = st.sidebar.file_uploader("Upload CSV (optional)", type=["csv"])
if uploaded is not None:
    try:
        data, data_info = load_data(uploaded.getvalue(), uploaded.name)
    except Exception as exc:
        st.sidebar.error(str(exc))
        data = None

if data is None or data.empty:
    st.markdown("""
    <div class="hero"><div class="eyebrow">BSMS 2386 · Assignment 2</div>
    <h1>Reading the Yield Curve</h1>
    <p>Malaysian Government Securities · Interest-rate risk dashboard</p></div>
    """, unsafe_allow_html=True)
    st.error("I could not load the dataset. Place cleaned_mgs_yields(1).csv in the same folder as app.py, or upload the CSV using the sidebar.")
    st.info("The CSV must contain at least these columns: date, tenure, close. If available, the instrument column is used to keep MGS rows only.")
    st.stop()

# Ensure data range and build daily pivot
data = data.copy()
pivot = data.pivot_table(index="date", columns="tenure", values="close", aggfunc="last").sort_index()
available_dates = pivot.index

st.sidebar.caption(f"Loaded file: {data_info.get('file_name', 'CSV')}")
st.sidebar.caption(f"Valid MGS records: {len(data):,}")
st.sidebar.caption(f"Blank date/close rows removed during this load: {data_info.get('removed', 0):,}")
st.sidebar.divider()
st.sidebar.markdown("**Historical chart filter**")
default_start = max(START_DATE, data["date"].min()).date()
default_end = min(END_DATE, data["date"].max()).date()
date_filter = st.sidebar.date_input(
    "Select period",
    value=(default_start, default_end),
    min_value=START_DATE.date(),
    max_value=END_DATE.date(),
)
selected_tenures = st.sidebar.multiselect("Tenures", TENURES, default=["3y", "10y"])

# -------------------- HEADER --------------------
st.markdown("""
<div class="hero">
  <div class="eyebrow">BSMS 2386 · Introduction to Financial Mathematics</div>
  <h1>Reading the Yield Curve</h1>
  <p>Malaysian Government Securities (MGS) · Daily benchmark yields · 1 Dec 2025 – 30 Nov 2026</p>
</div>
""", unsafe_allow_html=True)

st.markdown(
    f"<div class='small-note'>Source: <a href='https://data.bnm.gov.my/data-catalogue/benchmark_yields_daily' target='_blank'>Bank Negara Malaysia — Daily Benchmark Government Securities Yields</a>"
    f" &nbsp; | &nbsp; Data shown: {data['date'].min():%d %b %Y} to {data['date'].max():%d %b %Y}"
    f" &nbsp; | &nbsp; Selected records: {len(data):,}</div>",
    unsafe_allow_html=True,
)
st.write("")

# -------------------- REQUIRED ENDPOINTS --------------------
start_row = pivot.loc[START_DATE] if START_DATE in pivot.index else None
end_row = pivot.loc[END_DATE] if END_DATE in pivot.index else None
endpoint_ok = (
    start_row is not None and end_row is not None
    and all(t in pivot.columns and pd.notna(start_row[t]) and pd.notna(end_row[t]) for t in TENURES)
)

if not endpoint_ok:
    st.warning(
        "The dataset does not contain all four required tenures on both exact comparison dates "
        "(1 Dec 2025 and 30 Nov 2026). The historical chart will still use available records, "
        "but the official comparison and bond calculations cannot be completed reliably until "
        "the missing date/tenure observations are included."
    )

if endpoint_ok:
    start_slope = (float(start_row["10y"]) - float(start_row["3y"])) * 100
    end_slope = (float(end_row["10y"]) - float(end_row["3y"])) * 100
    slope_change = end_slope - start_slope
    slope_word = "steeper" if slope_change > 0 else ("flatter" if slope_change < 0 else "unchanged")
else:
    start_slope = end_slope = slope_change = np.nan
    slope_word = "not available"

st.markdown("### Key indicators")
k1, k2, k3, k4 = st.columns(4)
with k1:
    st.metric("Slope · 1 Dec 2025", f"{start_slope:,.0f} bps" if pd.notna(start_slope) else "N/A",
              help="(10-year yield − 3-year yield) × 100")
with k2:
    st.metric("Slope · 30 Nov 2026", f"{end_slope:,.0f} bps" if pd.notna(end_slope) else "N/A",
              help="(10-year yield − 3-year yield) × 100")
with k3:
    st.metric("Change in slope", f"{slope_change:+,.0f} bps" if pd.notna(slope_change) else "N/A")
with k4:
    st.metric("Valid observations", f"{len(data):,}", help="Rows remaining after MGS, tenure, date and blank-value filtering")

# -------------------- TABS --------------------
tab_overview, tab_calcs, tab_data, tab_method = st.tabs([
    "📊 Dashboard", "🧮 Bond calculations", "🗂️ Data", "ℹ️ Method & source"
])

with tab_overview:
    st.markdown("### A. Yield curve comparison")
    if endpoint_ok:
        curve = pd.DataFrame({
            "Tenure": ["3-year", "5-year", "7-year", "10-year"] * 2,
            "Maturity": [3, 5, 7, 10] * 2,
            "Yield (% p.a.)": [float(start_row[t]) for t in TENURES] + [float(end_row[t]) for t in TENURES],
            "Comparison date": ["1 Dec 2025"] * 4 + ["30 Nov 2026"] * 4,
        })
        fig_curve = px.line(
            curve, x="Maturity", y="Yield (% p.a.)", color="Comparison date",
            markers=True, text=curve["Yield (% p.a.)"].map(lambda v: f"{v:.2f}%"),
            color_discrete_sequence=["#2B7890", "#D18B43"],
            category_orders={"Comparison date": ["1 Dec 2025", "30 Nov 2026"]},
        )
        fig_curve.update_traces(line=dict(width=3), marker=dict(size=10), textposition="top center")
        fig_curve.update_layout(
            height=430, margin=dict(l=10, r=10, t=20, b=10),
            xaxis=dict(title="Maturity (years)", tickmode="array", tickvals=[3,5,7,10],
                       ticktext=["3-year", "5-year", "7-year", "10-year"]),
            yaxis_title="Yield (% per annum)", legend_title="",
            plot_bgcolor="white", paper_bgcolor="white",
            hovermode="x unified",
        )
        st.plotly_chart(fig_curve, use_container_width=True)
        st.caption("Required comparison: all four MGS maturities on both assignment dates.")
        curve_table = pd.DataFrame({
            "Maturity": ["3-year", "5-year", "7-year", "10-year"],
            "1 Dec 2025 (%)": [float(start_row[t]) for t in TENURES],
            "30 Nov 2026 (%)": [float(end_row[t]) for t in TENURES],
        })
        st.dataframe(curve_table.style.format({"1 Dec 2025 (%)":"{:.2f}", "30 Nov 2026 (%)":"{:.2f}"}), hide_index=True, use_container_width=True)
    else:
        st.info("Yield curve comparison is waiting for the exact endpoint observations.")

    st.markdown("### B. Historical yield movement")
    if len(date_filter) == 2:
        hist = data[data["date"].between(pd.Timestamp(date_filter[0]), pd.Timestamp(date_filter[1]))]
    else:
        hist = data
    hist = hist[hist["tenure"].isin(selected_tenures)]
    hist = hist[hist["tenure"].isin(["3y", "10y"])]
    if not hist.empty:
        fig_ts = px.line(
            hist.sort_values("date"), x="date", y="close", color="tenure",
            labels={"date":"Date", "close":"Yield (% p.a.)", "tenure":"Maturity"},
            color_discrete_map={"3y":"#2B7890", "10y":"#D18B43"},
        )
        fig_ts.update_traces(line=dict(width=2.2))
        fig_ts.update_layout(
            height=430, margin=dict(l=10,r=10,t=20,b=10),
            plot_bgcolor="white", paper_bgcolor="white",
            yaxis_title="Yield (% per annum)", legend_title="",
        )
        st.plotly_chart(fig_ts, use_container_width=True)
        st.caption("Required time series: 3-year and 10-year MGS yields over the assignment period.")
    else:
        st.info("Select 3y and/or 10y in the sidebar and choose a period with available observations.")

    st.markdown("### C. Yield curve reading")
    if endpoint_ok:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown('<div class="section-card">', unsafe_allow_html=True)
            st.markdown("**1 Dec 2025**")
            st.markdown(f"<div class='metric-value'>{start_slope:.0f} bps</div>", unsafe_allow_html=True)
            st.write(f"10-year yield: **{float(start_row['10y']):.2f}%**")
            st.write(f"3-year yield: **{float(start_row['3y']):.2f}%**")
            st.markdown('</div>', unsafe_allow_html=True)
        with c2:
            st.markdown('<div class="section-card">', unsafe_allow_html=True)
            st.markdown("**30 Nov 2026**")
            st.markdown(f"<div class='metric-value'>{end_slope:.0f} bps</div>", unsafe_allow_html=True)
            st.write(f"10-year yield: **{float(end_row['10y']):.2f}%**")
            st.write(f"3-year yield: **{float(end_row['3y']):.2f}%**")
            st.markdown('</div>', unsafe_allow_html=True)
        st.info(f"The yield curve became **{slope_word}** over the comparison period (change in slope: {slope_change:+.0f} basis points).")
    else:
        st.info("The curve-shape interpretation will appear when both comparison dates are available.")

with tab_calcs:
    st.markdown("### B. Bond price calculations")
    st.write("Assumptions from the assignment: face value RM1,000,000; annual coupon 4%; coupons paid half-yearly; redemption at face value; semiannual discounting.")
    if endpoint_ok:
        calc_rows = []
        detail = {}
        for label, tenor, years in [("10-year bond", "10y", 10), ("3-year bond", "3y", 3)]:
            y0, y1 = float(start_row[tenor]), float(end_row[tenor])
            p0, p1 = bond_price(y0, years), bond_price(y1, years)
            pct = (p1 - p0) / p0 * 100
            sens = one_bp_sensitivity(y0, years)
            detail[label] = (y0, y1, p0, p1, pct, sens)
            calc_rows.append({
                "Bond": label, "Start yield (%)": y0, "End yield (%)": y1,
                "Start price (RM)": p0, "End price (RM)": p1,
                "Price change (%)": pct, "1 bp sensitivity (RM)": sens,
            })
        result_df = pd.DataFrame(calc_rows)
        st.dataframe(
            result_df.style.format({
                "Start yield (%)":"{:.2f}", "End yield (%)":"{:.2f}",
                "Start price (RM)":"{:,.2f}", "End price (RM)":"{:,.2f}",
                "Price change (%)":"{:+.2f}", "1 bp sensitivity (RM)":"{:,.2f}",
            }), hide_index=True, use_container_width=True
        )

        st.markdown("#### Working steps")
        for label, tenor, years in [("10-year bond", "10y", 10), ("3-year bond", "3y", 3)]:
            y0, y1, p0, p1, pct, sens = detail[label]
            with st.expander(f"{label}: show full calculation", expanded=(years == 10)):
                n = years * 2
                c = 1_000_000 * 0.04 / 2
                r0 = (y0 / 100) / 2
                r1 = (y1 / 100) / 2
                st.latex(r" C = \frac{RM1{,}000{,}000 \times 0.04}{2} = RM20{,}000")
                st.latex(r" n = 2 \times " + str(years) + " = " + str(n))
                st.markdown(f"**Start date yield:** {y0:.2f}%")
                st.latex(r" i_0 = \frac{" + f"{y0:.2f}" + r"\%}{2} = " + f"{r0:.6f}")
                st.latex(r" P_0 = C\left[\frac{1-(1+i_0)^{-n}}{i_0}\right] + FV(1+i_0)^{-n}")
                st.markdown(f"Substitute the values: **P₀ = {money(p0)}**")
                st.markdown(f"**End date yield:** {y1:.2f}%")
                st.latex(r" i_1 = \frac{" + f"{y1:.2f}" + r"\%}{2} = " + f"{r1:.6f}")
                st.markdown(f"Substitute the values: **P₁ = {money(p1)}**")
                st.latex(r"\%\Delta P = \frac{P_1-P_0}{P_0}\times100")
                st.markdown(f"**Percentage change = ({money(p1)} − {money(p0)}) ÷ {money(p0)} × 100 = {pct:.2f}%**")
                st.markdown(f"**Average absolute price movement for a 1 bp shock at start yield = {money(sens)}.**")

        st.markdown("#### Which bond is more sensitive?")
        sens10 = detail["10-year bond"][5]
        sens3 = detail["3-year bond"][5]
        st.success(
            f"The 10-year bond is more sensitive under this 1 bp test: about {money(sens10)} per 1 bp, "
            f"compared with {money(sens3)} for the 3-year bond. Its longer maturity means more of its "
            "cash flows occur further in the future, so its price responds more to a change in yield."
        )
        st.caption("Sensitivity is estimated by averaging the absolute price changes from a +1 bp and a −1 bp yield shock.")
    else:
        st.warning("Cannot calculate bond prices until the 3y and 10y yields are available on both required dates.")

with tab_data:
    st.markdown("### Cleaned dataset")
    st.write("Rows are restricted to MGS, 3y/5y/7y/10y and the assignment date window. Rows with missing date or closing yield are excluded.")
    st.caption(f"Rows available after filters: {len(data):,} · Blank date/close rows removed during load: {data_info.get('removed', 0):,}")
    display = data.copy()
    display["date"] = display["date"].dt.strftime("%d %b %Y")
    st.dataframe(display, use_container_width=True, hide_index=True, height=480)
    csv_out = data.to_csv(index=False).encode("utf-8")
    st.download_button("⬇ Download filtered MGS data (CSV)", csv_out, "cleaned_mgs_yields.csv", "text/csv")
    if "volume" in data.columns:
        st.markdown("### Trading volume overview")
        vol = pd.to_numeric(data["volume"], errors="coerce").fillna(0)
        st.metric("Total recorded volume", f"{vol.sum():,.0f}")

with tab_method:
    st.markdown("### Method, units and data source")
    st.markdown("""
**Data source:** Bank Negara Malaysia, Daily Benchmark Government Securities Yields  
[Open BNM data catalogue](https://data.bnm.gov.my/data-catalogue/benchmark_yields_daily)

**Assignment period:** 1 December 2025 to 30 November 2026  
**Comparison dates:** 1 December 2025 and 30 November 2026  
**Instrument:** Malaysian Government Securities (MGS)  
**Tenures:** 3-year, 5-year, 7-year and 10-year

**Yield curve slope**

\\[
\\text{Slope (bps)} = (\\text{10-year yield} - \\text{3-year yield}) \\times 100
\\]

**Bond valuation assumptions**

- Face value = RM1,000,000
- Annual coupon rate = 4%
- Coupon payment every six months = RM20,000
- Number of periods = years × 2
- Periodic yield = annual yield ÷ 2
- Redemption value = RM1,000,000

**Price formula**

\\[
P = C\\left[\\frac{1-(1+i)^{-n}}{i}\\right] + FV(1+i)^{-n}
\\]

where C is the half-yearly coupon, i is the half-yearly yield, n is the number of half-yearly periods and FV is the face value.

**Data cleaning:** The app keeps MGS records for the four required tenures and the assignment period, then excludes rows with missing date or closing yield. The row count and number of excluded blank rows are displayed in the sidebar/data tab for the loaded file.
""")
    st.markdown("### Important limitation")
    st.warning("The bond price calculations use the assignment's simplified fixed-coupon and semiannual discounting assumptions. They are not quoted market prices of individual MGS securities. The dataset and the yield curve alone cannot predict future interest rates.")
    st.markdown("### Submission reminder")
    st.write("The assignment also requires a separate 250–300 word advice to trustees, an AI log with at least three prompts and improvements, one AI limitation/test, and a signed AI-use declaration in the report. These written submission items are not replaced by the dashboard.")

st.divider()
st.caption("BSMS 2386 · Assignment 2: Reading the Yield Curve | Prepared with Python, Streamlit, Pandas and Plotly")
