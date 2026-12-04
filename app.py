# Indian_mutual_funds_analytics
This is for analysis of mutual funds

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import requests
from datetime import datetime

# ---------------- PAGE CONFIG ----------------

st.set_page_config(
    page_title="Indian Mutual Fund Dashboard",
    page_icon="📈",
    layout="wide"
)

# ---------------- CUSTOM CSS ----------------

st.markdown("""
<style>
.stApp {
    background-color: #0e1117;
}
[data-testid="stMetric"] {
    background-color: #192231;
    padding: 15px;
    border-radius: 12px;
}
</style>
""", unsafe_allow_html=True)

API = "https://api.mfapi.in/mf"

# ---------------- DATA FUNCTIONS ----------------

@st.cache_data(ttl=1800)
def search_funds(query):
    response = requests.get(
        f"{API}/search",
        params={"q": query},
        timeout=20
    )
    response.raise_for_status()
    return response.json()


@st.cache_data(ttl=1800)
def get_nav(code):
    response = requests.get(
        f"{API}/{code}",
        timeout=30
    )
    response.raise_for_status()

    result = response.json()

    df = pd.DataFrame(result["data"])

    df["date"] = pd.to_datetime(
        df["date"],
        format="%d-%m-%Y"
    )

    df["nav"] = pd.to_numeric(
        df["nav"],
        errors="coerce"
    )

    df = df.dropna().sort_values("date")

    return result["meta"], df


def calculate_cagr(df, years):

    latest = df.iloc[-1]

    target_date = (
        latest["date"] - pd.DateOffset(years=years)
    )

    previous = df[df["date"] <= target_date]

    if previous.empty:
        return np.nan

    old_nav = previous.iloc[-1]["nav"]
    days = (latest["date"] - previous.iloc[-1]["date"]).days

    if old_nav <= 0 or days <= 0:
        return np.nan

    return (
        (latest["nav"] / old_nav)
        ** (365.25 / days) - 1
    ) * 100


def calculate_risk(df):

    returns = df["nav"].pct_change().dropna()

    volatility = returns.std() * np.sqrt(252) * 100

    drawdown = (
        df["nav"] / df["nav"].cummax()
    ) - 1

    max_drawdown = drawdown.min() * 100

    return volatility, max_drawdown


# ---------------- HEADER ----------------

header1, header2 = st.columns([3, 1])

with header1:
    st.title("🇮🇳 Indian Mutual Fund Analytics")
    st.caption(
        "Track NAV | Analyse Returns | Compare Funds | Calculate SIP"
    )

with header2:
    st.success("● API connection available")
    st.caption(
        datetime.now().strftime("%d %b %Y | %I:%M %p")
    )

st.info(
    "NAV data is updated according to the latest available "
    "daily publication. It is not intraday stock-market data."
)

# ---------------- SIDEBAR ----------------

st.sidebar.title("⚙️ Dashboard Controls")

search_query = st.sidebar.text_input(
    "Search Mutual Fund",
    "HDFC"
)

if st.sidebar.button("Search Funds"):

    try:
        st.session_state.funds = search_funds(search_query)
    except Exception as e:
        st.sidebar.error(str(e))

funds = st.session_state.get("funds", [])

if funds:

    fund_options = {
        f'{f["schemeName"]} ({f["schemeCode"]})':
        f["schemeCode"]
        for f in funds
    }

    selected_fund = st.sidebar.selectbox(
        "Select Mutual Fund",
        list(fund_options.keys())
    )

    code = fund_options[selected_fund]

else:
    code = None
    st.sidebar.warning("Search for a fund to begin.")

st.sidebar.markdown("---")

if st.sidebar.button("🔄 Refresh Data"):
    st.cache_data.clear()
    st.rerun()


# ---------------- TABS ----------------

tab1, tab2, tab3, tab4 = st.tabs([
    "📊 Overview",
    "📈 Fund Analysis",
    "🧮 SIP Calculator",
    "📁 CSV Analysis"
])

# Load selected scheme

meta = None
nav_df = None

if code is not None:
    try:
        meta, nav_df = get_nav(code)
    except Exception as e:
        st.error(f"Unable to load NAV: {e}")


# ==================================================
# TAB 1 : OVERVIEW
# ==================================================

with tab1:

    st.header("Mutual Fund Overview")

    if nav_df is not None and not nav_df.empty:

        latest = nav_df.iloc[-1]

        st.subheader(meta.get("scheme_name", selected_fund))

        st.caption(
            f'{meta.get("fund_house", "AMC unavailable")} | '
            f'Scheme Code: {code}'
        )

        c1, c2, c3, c4, c5 = st.columns(5)

        c1.metric(
            "Latest NAV",
            f'₹{latest["nav"]:.4f}'
        )

        c2.metric(
            "1 Year CAGR",
            f'{calculate_cagr(nav_df, 1):.2f}%'
            if pd.notna(calculate_cagr(nav_df, 1))
            else "N/A"
        )

        c3.metric(
            "3 Year CAGR",
            f'{calculate_cagr(nav_df, 3):.2f}%'
            if pd.notna(calculate_cagr(nav_df, 3))
            else "N/A"
        )

        c4.metric(
            "5 Year CAGR",
            f'{calculate_cagr(nav_df, 5):.2f}%'
            if pd.notna(calculate_cagr(nav_df, 5))
            else "N/A"
        )

        c5.metric(
            "Last NAV Date",
            latest["date"].strftime("%d %b %Y")
        )

        st.markdown("### Historical NAV Performance")

        period = st.selectbox(
            "Select period",
            ["1 Year", "3 Years", "5 Years", "All"]
        )

        chart_df = nav_df.copy()

        if period != "All":
            years = int(period.split()[0])

            chart_df = chart_df[
                chart_df["date"] >=
                latest["date"] - pd.DateOffset(years=years)
            ]

        fig = px.line(
            chart_df,
            x="date",
            y="nav",
            title="NAV Growth",
            template="plotly_dark"
        )

        fig.update_traces(line=dict(width=2))

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        volatility, drawdown = calculate_risk(chart_df)

        r1, r2 = st.columns(2)

        r1.metric(
            "Annualised Volatility",
            f"{volatility:.2f}%"
        )

        r2.metric(
            "Maximum Drawdown",
            f"{drawdown:.2f}%"
        )

    else:
        st.info("Search a mutual fund from the sidebar.")


# ==================================================
# TAB 2 : FUND ANALYSIS
# ==================================================

with tab2:

    st.header("Mutual Fund Analysis")

    if nav_df is not None:

        st.subheader("NAV Distribution")

        fig = px.histogram(
            nav_df,
            x="nav",
            nbins=40,
            template="plotly_dark",
            title="NAV Distribution"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.subheader("Daily NAV Returns")

        returns_df = nav_df.copy()

        returns_df["Daily Return"] = (
            returns_df["nav"].pct_change() * 100
        )

        fig = px.line(
            returns_df,
            x="date",
            y="Daily Return",
            template="plotly_dark",
            title="Daily NAV Percentage Changes"
        )

        st.plotly_chart(
            fig,
            use_container_width=True
        )

        st.subheader("Risk Metrics")

        volatility, drawdown = calculate_risk(nav_df)

        st.write("Annualised volatility:", round(volatility, 2), "%")
        st.write("Maximum drawdown:", round(drawdown, 2), "%")

        st.subheader("Recent NAV Records")

        st.dataframe(
            nav_df.tail(20).sort_values(
                "date",
                ascending=False
            ),
            use_container_width=True
        )

    else:
        st.info("Select a fund to view analysis.")


# ==================================================
# TAB 3 : SIP CALCULATOR
# ==================================================

with tab3:

    st.header("💰 SIP Return Calculator")

    col1, col2 = st.columns(2)

    with col1:

        monthly_sip = st.number_input(
            "Monthly Investment (₹)",
            min_value=500,
            value=5000,
            step=500
        )

        years = st.slider(
            "Investment Duration (Years)",
            1, 40, 10
        )

    with col2:

        annual_return = st.slider(
            "Expected Annual Return (%)",
            1.0, 20.0, 12.0, 0.5
        )

        step_up = st.slider(
            "Annual SIP Step-up (%)",
            0, 30, 0
        )

    monthly_rate = annual_return / 1200

    balance = 0
    invested = 0
    sip = float(monthly_sip)

    history = []

    for month in range(years * 12):

        if month > 0 and month % 12 == 0:
            sip *= (1 + step_up / 100)

        balance = balance * (1 + monthly_rate) + sip

        invested += sip

        history.append({
            "Month": month + 1,
            "Invested": invested,
            "Estimated Value": balance
        })

    profit = balance - invested

    m1, m2, m3 = st.columns(3)

    m1.metric(
        "Total Investment",
        f"₹{invested:,.0f}"
    )

    m2.metric(
        "Estimated Value",
        f"₹{balance:,.0f}"
    )

    m3.metric(
        "Estimated Profit",
        f"₹{profit:,.0f}"
    )

    sip_df = pd.DataFrame(history)

    fig = go.Figure()

    fig.add_trace(go.Scatter(
        x=sip_df["Month"],
        y=sip_df["Invested"],
        name="Invested Amount",
        mode="lines"
    ))

    fig.add_trace(go.Scatter(
        x=sip_df["Month"],
        y=sip_df["Estimated Value"],
        name="Estimated Value",
        mode="lines"
    ))

    fig.update_layout(
        title="SIP Wealth Growth",
        template="plotly_dark",
        xaxis_title="Months",
        yaxis_title="Amount (₹)"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    st.caption(
        "Illustrative calculation, not a guaranteed return. "
        "Actual market returns will vary."
    )


# ==================================================
# TAB 4 : CSV ANALYSIS
# ==================================================

with tab4:

    st.header("📁 Mutual Fund Dataset Analysis")

    uploaded_file = st.file_uploader(
        "Upload mutual_funds_india.csv",
        type=["csv"]
    )

    if uploaded_file is not None:

        df = pd.read_csv(uploaded_file)

        if "Unnamed: 0" in df.columns:
            df = df.drop("Unnamed: 0", axis=1)

        df = df.rename(
            columns={
                "Mutual Fund Name": "MutualFundName"
            }
        )

        if "fund_rating" in df.columns:
            df["fund_rating"] = (
                pd.to_numeric(
                    df["fund_rating"],
                    errors="coerce"
                ).fillna(3)
            )

        st.subheader("Dataset Overview")

        a, b, c = st.columns(3)

        a.metric("Total Funds", len(df))

        b.metric(
            "Total AMCs",
            df["AMC_name"].nunique()
            if "AMC_name" in df else "N/A"
        )

        c.metric(
            "Categories",
            df["category"].nunique()
            if "category" in df else "N/A"
        )

        st.dataframe(
            df.head(20),
            use_container_width=True
        )

        st.subheader("Average Returns by Category")

        return_cols = [
            c for c in
            ["return_1yr", "return_3yr", "return_5yr"]
            if c in df.columns
        ]

        if "category" in df.columns and return_cols:

            for col in return_cols:
                df[col] = pd.to_numeric(
                    df[col], errors="coerce"
                )

            grouped = (
                df.groupby("category")[return_cols]
                .mean()
                .reset_index()
            )

            chart_data = grouped.melt(
                id_vars="category",
                var_name="Period",
                value_name="Average Return"
            )

            fig = px.bar(
                chart_data,
                x="category",
                y="Average Return",
                color="Period",
                barmode="group",
                template="plotly_dark"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        if "risk_type" in df.columns and "return_5yr" in df.columns:

            st.subheader("5-Year Returns by Risk Type")

            risk_data = (
                df.groupby("risk_type")["return_5yr"]
                .mean()
                .reset_index()
            )

            fig = px.bar(
                risk_data,
                x="risk_type",
                y="return_5yr",
                color="risk_type",
                template="plotly_dark"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        st.subheader("Correlation Matrix")

        numeric_df = df.select_dtypes(
            include=np.number
        )

        if not numeric_df.empty:

            fig = px.imshow(
                numeric_df.corr(),
                text_auto=".2f",
                template="plotly_dark",
                title="Mutual Fund Correlation Heatmap"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

        if (
            "MutualFundName" in df.columns
            and "return_5yr" in df.columns
        ):

            st.subheader("Top 10 Funds by 5-Year Returns")

            top = df.nlargest(
                10,
                "return_5yr"
            )

            fig = px.bar(
                top.sort_values("return_5yr"),
                x="return_5yr",
                y="MutualFundName",
                orientation="h",
                template="plotly_dark"
            )

            st.plotly_chart(
                fig,
                use_container_width=True
            )

    else:
        st.info("Upload your mutual_funds_india.csv file.")

# ---------------- FOOTER ----------------

st.markdown("---")

st.caption(
    "Indian Mutual Fund Analytics | Educational and research use only. "
    "Verify NAV and scheme details with the AMC or AMFI. "
    "Past returns do not guarantee future performance."
)
