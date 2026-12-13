
import streamlit as st
import pandas as pd
import requests
import json
# import plotly.express as px
from datetime import date

# =====================================
# 1. DASHBOARD SETTINGS
# =====================================

st.set_page_config(
    page_title="NSE Sector Strength",
    layout="wide"
)

st.title("NSE SECTOR HIERARCHY")
st.caption("Sector Relative Strength vs NIFTY 50 | 200 days Average")

# START_DATE = "01-Jan-2017"
START_DATE = (date.today().replace(year=date.today().year - 1)).strftime("%d-%b-%Y")

# START_DATE = "13-Mar-2026"
END_DATE = date.today().strftime("%d-%b-%Y")

API_URL = (
    "https://www.niftyindices.com/"
    "BackPage/getHistoricaldatatabletoString"
)

SECTORS = {
    "Pharma": "Nifty Pharma",
    "PSU Bank": "Nifty PSU Bank",
    "Metal": "Nifty Metal",
    "Healthcare": "Nifty Healthcare",
    "Auto": "Nifty Auto",
    "Bank Nifty": "Nifty Bank",
    "Financial Services": "Nifty Financial Services",
    "Infra": "Nifty Infrastructure",
    "Private Bank": "Nifty Private Bank",
    "Commodities": "Nifty Commodities",
    "Realty": "Nifty Realty",
    "Consumption": "Nifty Consumption",
    "MNC": "Nifty MNC",
    "Consumer Durables": "Nifty Consumer Durables",
    "PSE": "Nifty PSE",
    "Energy": "Nifty Energy",
    "Oil and Gas": "Nifty Oil & Gas",
    "Media": "Nifty Media",
    "IT": "Nifty IT",
    "FMCG": "Nifty FMCG"
}


# =====================================
# 2. NSE DATA FETCH FUNCTION
# =====================================

def get_nse_data(index_name):

    session = requests.Session()

    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "application/json, text/javascript, */*",
        "Content-Type": "application/json; charset=utf-8",
        "Referer": "https://www.niftyindices.com/reports/historical-data",
        "X-Requested-With": "XMLHttpRequest"
    }

    session.headers.update(headers)

    cinfo = (
        "{'name':'" + index_name + "',"
        "'startDate':'" + START_DATE + "',"
        "'endDate':'" + END_DATE + "',"
        "'indexName':'" + index_name + "'}"
    )

    payload = {"cinfo": cinfo}

    response = session.post(
        API_URL,
        json=payload,
        timeout=40
    )

    response.raise_for_status()

    records = response.json()

    if isinstance(records, dict):
        if "d" in records:
            records = records["d"]

            if isinstance(records, str):
                records = json.loads(records)

    if not isinstance(records, list) or not records:
        raise ValueError("No historical records received")

    df = pd.DataFrame(records)

    df["Date"] = pd.to_datetime(
        df["HistoricalDate"],
        format="%d %b %Y",
        errors="coerce"
    )

    df["Close"] = pd.to_numeric(
        df["CLOSE"],
        errors="coerce"
    )

    df = df.dropna(subset=["Date", "Close"])

    df = df.set_index("Date").sort_index()

    return df["Close"]


# =====================================
# 3. DOWNLOAD ALL DATA
# =====================================

@st.cache_data(ttl=3600)
def download_all_data():

    nifty = get_nse_data("Nifty 50")

    sector_data = {}
    errors = []

    for sector, index_name in SECTORS.items():

        try:
            sector_data[sector] = get_nse_data(index_name)

        except Exception as e:
            errors.append(
                f"{sector} ({index_name}): {e}"
            )

    return nifty, sector_data, errors


# =====================================
# 4. FETCH BUTTON
# =====================================

if st.button("Refresh NSE Data"):

    st.cache_data.clear()
    st.rerun()


try:

    with st.spinner("Fetching NSE historical data..."):

        nifty, sector_data, errors = download_all_data()

except Exception as e:

    st.error(f"NIFTY 50 Data Error: {e}")
    st.stop()


# =====================================
# 5. DAILY TO WEEKLY
# =====================================

# nifty_weekly = nifty.resample("W-FRI").last().dropna()

# Option 1: Keep only actual trading days (Recommended)
nifty_daily = nifty.dropna()

# Option 2: Resample to all calendar days ('D') and forward-fill weekend/holiday prices
nifty_daily_all = nifty.resample("D").last().ffill().dropna()


# =====================================
# 6. RELATIVE STRENGTH CALCULATION
# =====================================

result = []
history = {}

for sector, prices in sector_data.items():

    sector_weekly = (
        prices.resample("D")
        .last()
        .dropna()
    )

    data = pd.concat(
        [
            sector_weekly.rename("Sector"),
            # nifty_weekly.rename("Nifty")
            nifty_daily_all.rename("Nifty")
        ],
        axis=1
    ).dropna()

    data["Ratio"] = data["Sector"] / data["Nifty"]

    data["SMA_200"] = (
        data["Ratio"].rolling(200).mean()
    )

    data["Strength"] = (
        (data["Ratio"] / data["SMA_200"]) - 1
    ) * 100

    data = data.dropna()

    if data.empty:
        errors.append(
            f"{sector}: 200 weekly candles not available"
        )
        continue

    latest = data.iloc[-1]

    result.append({
        "Sector": sector,
        "Date": data.index[-1],
        "Ratio": latest["Ratio"],
        "SMA_200": latest["SMA_200"],
        "Strength %": latest["Strength"]
    })

    history[sector] = data


# =====================================
# 7. DASHBOARD TABLE
# =====================================

if not result:

    st.error("No sector has sufficient historical data.")
    st.stop()

df = pd.DataFrame(result)

df = df.sort_values(
    "Strength %",
    ascending=False
).reset_index(drop=True)

df.insert(0, "Rank", range(1, len(df) + 1))

positive = (df["Strength %"] > 0).sum()
negative = (df["Strength %"] < 0).sum()

# =====================================
# 8. SUMMARY
# =====================================

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Sectors", len(df))
c2.metric("Above 200D SMA", positive)
c3.metric("Below 200D SMA", negative)
c4.metric(
    "Strongest Sector",
    df.iloc[0]["Sector"]
)

st.divider()


# =====================================
# 9. SECTOR RANKING CHART
# =====================================

# st.subheader("Sector Relative Strength Ranking")

# df["Status"] = df["Strength %"].apply(
#     lambda x: "Above Average" if x >= 0
#     else "Below Average"
# )

# fig = px.bar(
#     df.sort_values("Strength %"),
#     x="Strength %",
#     y="Sector",
#     color="Status",
#     orientation="h",
#     text="Strength %",
#     color_discrete_map={
#         "Above Average": "#2196F3",
#         "Below Average": "#E67E22"
#     }
# )

# fig.update_traces(texttemplate="%{text:.2f}")

# fig.add_vline(
#     x=0,
#     line_dash="dash"
# )

# fig.update_layout(height=750)

# st.plotly_chart(
#     fig,
#     use_container_width=True
# )


# =====================================
# 10. SECTOR DATA TABLE
# =====================================

st.subheader("All Sector Details")

display_df = df.copy()

display_df["Date"] = (
    display_df["Date"].dt.strftime("%Y-%m-%d")
)


st.dataframe(
    display_df,
    width="stretch"
)


# =====================================
# 11. INDIVIDUAL SECTOR CHART
# =====================================

# st.divider()

# st.subheader("Individual Sector Analysis")

# selected = st.selectbox(
#     "Select Sector",
#     list(history.keys())
# )

# selected_data = history[selected]

# fig2 = px.line(
#     selected_data,
#     y=["Ratio", "SMA_200"],
#     title=f"{selected} Ratio vs 200 days SMA"
# )

# fig2.update_layout(height=450)

# st.plotly_chart(
#     fig2,
#     use_container_width=True
# )


# # =====================================
# # 12. CSV DOWNLOAD
# # =====================================

csv = df.to_csv(index=False).encode("utf-8")

st.download_button(
    "Download Sector Ranking CSV",
    csv,
    "NSE_Sector_Ranking.csv",
    "text/csv"
)


# =====================================
# 13. ERROR REPORT
# =====================================

if errors:

    with st.expander("Data Fetch Errors"):

        for error in errors:
            st.warning(error)

st.caption(
    "NSE Historical Data | Daily Close | "
    "Sector/NIFTY 50 Ratio | 200 Days SMA"
)
