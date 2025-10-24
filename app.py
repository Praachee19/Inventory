import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px

# --------------------------------------------------------
# Load Data
# --------------------------------------------------------
@st.cache_data
def load_data():
    df = pd.read_csv("/content/inventory_snapshot_50000.csv")
    df["net_stock"] = df["on_hand"] + df["on_order"] - df["backorder"]
    df["annual_demand"] = df["avg_daily_demand"] * 365
    df["EOQ"] = np.where(
        (df["annual_demand"] > 0) & (df["transport_fixed_cost"] > 0) & (df["h_annual"] > 0),
        np.sqrt((2 * df["annual_demand"] * df["transport_fixed_cost"]) / df["h_annual"]),
        0
    )
    df["gap_to_min"] = (df["min_qty"] - df["net_stock"]).clip(lower=0)
    df["order_qty"] = df[["EOQ", "gap_to_min"]].max(axis=1)
    return df

df = load_data()

# --------------------------------------------------------
# Sidebar Filters
# --------------------------------------------------------
st.sidebar.header("Filters")
stores = st.sidebar.multiselect("Select Store(s)", df["store_id"].unique())
warehouses = st.sidebar.multiselect("Select Warehouse(s)", df["warehouse_email"].unique())
safety_cap_days = st.sidebar.slider("Safety Cap Days", 7, 90, 30)

if stores:
    df = df[df["store_id"].isin(stores)]
if warehouses:
    df = df[df["warehouse_email"].isin(warehouses)]

df["safety_cap_qty"] = df["avg_daily_demand"] * safety_cap_days
df["order_qty_capped"] = df[["order_qty", "safety_cap_qty"]].min(axis=1)
df["replenishment_needed"] = np.where(df["net_stock"] <= df["min_qty"], "Replenish", "OK")

# --------------------------------------------------------
# KPIs
# --------------------------------------------------------
st.title("📦 Retail Inventory Snapshot Dashboard")

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Stores", df["store_id"].nunique())
col2.metric("SKUs", df["sku"].nunique())
col3.metric("Reorder Alerts", int((df["net_stock"] <= df["min_qty"]).sum()))
col4.metric("Avg Holding Cost", f"{df['h_annual'].mean():.2f}")
col5.metric("Avg Transport Cost", f"{df['transport_fixed_cost'].mean():.2f}")

# --------------------------------------------------------
# Heatmap: Store vs SKU
# --------------------------------------------------------
st.subheader("Inventory Health by Store and SKU")
heatmap_data = df.pivot_table(
    index="store_id", columns="sku", values="net_stock", aggfunc="mean"
).fillna(0)
fig_heatmap = px.imshow(
    heatmap_data,
    color_continuous_scale="RdYlGn",
    labels=dict(x="SKU", y="Store", color="Net Stock"),
)
st.plotly_chart(fig_heatmap, use_container_width=True)

# --------------------------------------------------------
# EOQ vs Cost Pressure
# --------------------------------------------------------
st.subheader("EOQ vs Cost Pressure")
df["eoq_ratio"] = df["transport_fixed_cost"] / df["h_annual"]
fig_scatter = px.scatter(
    df,
    x="avg_daily_demand",
    y="eoq_ratio",
    size="min_qty",
    color="warehouse_email",
    hover_data=["store_id", "sku", "EOQ", "order_qty_capped"],
    title="EOQ vs Cost Pressure",
)
st.plotly_chart(fig_scatter, use_container_width=True)

# --------------------------------------------------------
# Warehouse Load
# --------------------------------------------------------
st.subheader("Warehouse Load by Order Quantity")
wh_data = df.groupby("warehouse_email", as_index=False)["order_qty_capped"].sum()
fig_bar = px.bar(
    wh_data,
    x="warehouse_email",
    y="order_qty_capped",
    text_auto=True,
    title="Total Order Quantity by Warehouse",
)
st.plotly_chart(fig_bar, use_container_width=True)

# --------------------------------------------------------
# Alerts Table
# --------------------------------------------------------
st.subheader("Replenishment Alerts")
alerts = df[df["replenishment_needed"] == "Replenish"][
    ["store_id", "sku", "net_stock", "min_qty", "EOQ", "order_qty_capped", "lead_time_days", "warehouse_email"]
]
st.dataframe(alerts, use_container_width=True)

# --------------------------------------------------------
# Footer
# --------------------------------------------------------
st.markdown("---")
st.caption("AI-driven Retail Inventory Dashboard | Built with Streamlit + Plotly")
