import streamlit as st
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

st.set_page_config(
    page_title="AWS Cost Optimizer",
    page_icon="☁",
    layout="wide"
)

API_URL = "http://127.0.0.1:8000"

st.title(" AWS Cost Optimization Dashboard")
st.caption("Region: ap-south-1 (Mumbai) · Powered by ClickHouse + Airflow")

# ── Load data ──────────────────────────────────
@st.cache_data(ttl=30)
def load_summary():
    return requests.get(API_URL + "/summary").json()

@st.cache_data(ttl=30)
def load_recommendations():
    return requests.get(API_URL + "/recommendations").json()["data"]

try:
    summary = load_summary()
    recs    = load_recommendations()
    df      = pd.DataFrame(recs)

    # ── KPI Cards ──────────────────────────────
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Current Monthly Cost",  f"${summary['current_monthly_cost']:,.0f}")
    col2.metric("Total Savings",         f"${summary['total_savings']:,.0f}",  f"{summary['savings_percentage']}% reduction")
    col3.metric("Optimized Cost",        f"${summary['optimized_monthly_cost']:,.0f}", f"-${summary['total_savings']:,.0f}", delta_color="inverse")
    col4.metric("Instances to Act On",   f"{len(df[df['recommendation'] != 'KEEP'])} of {len(df)}")

    st.markdown("---")

    # ── Charts ─────────────────────────────────
    col_a, col_b = st.columns(2)

    with col_a:
        st.subheader("Monthly cost by instance")
        fig = px.bar(
            df.sort_values("monthly_cost", ascending=True),
            x="monthly_cost",
            y="instance_name",
            color="recommendation",
            color_discrete_map={
                "TERMINATE": "#E24B4A",
                "DOWNSIZE":  "#EF9F27",
                "KEEP":      "#639922"
            },
            orientation="h",
            text="monthly_cost",
            labels={"monthly_cost": "Monthly Cost ($)", "instance_name": ""}
        )
        fig.update_traces(texttemplate="$%{text:.0f}", textposition="outside")
        fig.update_layout(height=300, margin=dict(l=0, r=40, t=10, b=0))
        st.plotly_chart(fig, use_container_width=True)

    with col_b:
        st.subheader("Savings by action")
        pie_df = df.groupby("recommendation")["savings_usd"].sum().reset_index()
        fig2 = px.pie(
            pie_df,
            values="savings_usd",
            names="recommendation",
            color="recommendation",
            color_discrete_map={
                "TERMINATE":"#E24B4A",
                "DOWNSIZE":  "#EF9F27",
                "KEEP":      "#639922"
            },
            hole=0.45
        )
        fig2.update_layout(height=300, margin=dict(l=0, r=0, t=10, b=0))
        st.plotly_chart(fig2, use_container_width=True)

    # ── Recommendations Table ──────────────────
    st.subheader("Optimization recommendations")

    def color_rec(val):
        if val == "TERMINATE": return "background-color:#FCEBEB; color:#A32D2D"
        if val == "DOWNSIZE":  return "background-color:#FAEEDA; color:#854F0B"
        if val == "KEEP":      return "background-color:#EAF3DE; color:#3B6D11"
        return ""

    display = df[["instance_name", "instance_type", "avg_cpu", "avg_ram", "monthly_cost", "recommendation", "recommended_type", "savings_usd"]].copy()
    display.columns = ["Instance", "Current Type", "Avg CPU%", "Avg RAM%", "Monthly $", "Action", "New Type", "Saves $"]

    styled = display.style \
        .applymap(color_rec, subset=["Action"]) \
        .format({
            "Avg CPU%":  "{:.1f}%",
            "Avg RAM%":  "{:.1f}%",
            "Monthly $": "${:.0f}",
            "Saves $":   "${:.0f}"
        })
    st.dataframe(styled, use_container_width=True, hide_index=True)

    # ── Instance Detail ────────────────────────
    st.markdown("---")
    st.subheader("Instance 30-day CPU trend")
    selected = st.selectbox("Select instance", df["instance_name"].tolist())

    detail = requests.get(API_URL + "/metrics/" + selected).json()["data"]
    detail_df = pd.DataFrame(detail)

    fig3 = go.Figure()
    fig3.add_trace(go.Scatter(
        x=detail_df["date"],
        y=detail_df["cpu_utilization"],
        name="CPU %",
        line=dict(color="#378ADD", width=2)
    ))
    fig3.add_trace(go.Scatter(
        x=detail_df["date"],
        y=detail_df["ram_utilization"],
        name="RAM %",
        line=dict(color="#639922", width=2, dash="dash")
    ))
    fig3.add_hline(
        y=25,
        line_dash="dot",
        line_color="#E24B4A",
        annotation_text="25% threshold"
    )
    fig3.update_layout(
        height=350,
        margin=dict(l=0, r=0, t=10, b=0),
        yaxis_title="Utilization %",
        xaxis_title="Date"
    )
    st.plotly_chart(fig3, use_container_width=True)

except Exception as e:
    st.error("Cannot connect to API. Make sure FastAPI is running on http://127.0.0.1:8000")
    st.code(str(e))