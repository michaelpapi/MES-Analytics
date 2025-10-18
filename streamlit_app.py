import streamlit as st
import requests
import pandas as pd
from datetime import date
import plotly.express as px

API_BASE = "http://127.0.0.1:8000/analytics"

st.set_page_config(page_title="MES Analytics Dashboard", layout="wide")

st.title("🏭 MES Analytics Dashboard")

today = date.today()

def safe_get(url, params=None):
    try:
        return requests.get(url, params=params).json()
    except Exception as e:
        st.error(f"⚠️ Could not fetch data from {url}. Error: {e}")
        return {}

def get_latest_dates():
    try:
        resp = requests.get(f"{API_BASE}/latest-dates").json()
        # Convert strings to date objects
        return {k: date.fromisoformat(v) for k, v in resp.items() if v}
    except Exception as e:
        st.warning(f"⚠️ Could not fetch latest dates, defaulting to today. Error: {e}")
        return {}

latest_date = get_latest_dates()



# ----- Equipment KPIS ------
st.subheader("⚙️ Equipment Analytics")

eq_col1,eq_col2 = st.columns(2)
eq_start = eq_col1.date_input("Start Date (Equipment)", value=latest_date.get("equipment_latest_date", date.today()), key="eq_start")
eq_end = eq_col2.date_input("End Date (Equipment)", value=latest_date.get("equipment_latest_date", date.today()), key="eq_end")

eq_params = {"start": eq_start.isoformat(), "end": eq_end.isoformat()}

eq_data = safe_get(f"{API_BASE}/equipment", params=eq_params)
if eq_data:
    eq_states = pd.DataFrame({
        "State": ["Live", "Idle", "Out of Service"],
        "Count": [eq_data["live_count"], eq_data["idle_count"], eq_data["out_of_service_count"]]
    })
    fig_eq = px.pie(eq_states, names="State", values="Count", title="Equipment State Distribution")
    st.plotly_chart(fig_eq, use_container_width=True)


# --------- Inventory ----------

st.subheader("📦 Inventory Analytics")

inv_col1,inv_col2 = st.columns(2)
inv_start = inv_col1.date_input("Start Date (Inventory)", value=latest_date.get("inventory_latest_date", date.today()), key="inv_start")
inv_end = inv_col2.date_input("End Date (Inventory)", value=latest_date.get("inventory_latest_date", date.today()), key="inv_end")

inv_params = {"start": inv_start.isoformat(), "end": inv_end.isoformat()}


inv_data = safe_get(f"{API_BASE}/inventory", params=inv_params)
if inv_data:
    inv_df = pd.DataFrame({
        "Metric": ["Dispatched", "Dispensed", "Remaining"],
        "Value": [inv_data["total_dispatched"], inv_data["total_dispensed"], inv_data["total_remaining_stock"]]
    })
    fig_inv = px.bar(inv_df, x="Metric", y="Value", color="Metric", title="Inventory Stock Flow")
    st.plotly_chart(fig_inv, use_container_width=True)




# ---------- Production ------------

st.subheader("🏗 Production Analytics")

prod_col1,prod_col2 = st.columns(2)
prod_start = prod_col1.date_input("Start Date (Production)", value=latest_date.get("production_latest_date", date.today()), key="prod_start")
prod_end = prod_col2.date_input("End Date (Production)", value=latest_date.get("production_latest_date", date.today()), key="prod_end")

prod_params = {"start": prod_start.isoformat(), "end": prod_end.isoformat()}


prod_data = safe_get(f"{API_BASE}/production", params=prod_params)

if prod_data: 
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Planned", prod_data["planned_batches"])
    c2.metric("Completed", prod_data["completed_batches"])
    c3.metric("Cancelled", prod_data["cancelled_batches"])
    c4.metric("Completion Rate (%)", prod_data["completion_rate_percent"])
    c5.metric("Cancellation Rate (%)", prod_data["cancellation_rate_percent"])


# ------- QC ---------
st.subheader("🧪 Quality Control (QC)")

qc_col1,qc_col2 = st.columns(2)
qc_start = qc_col1.date_input("Start Date (Quality Control)", value=latest_date.get("qc_latest_date", date.today()), key="qc_start")
qc_end = qc_col2.date_input("End Date (Quality Control)", value=latest_date.get("qc_latest_date", date.today()), key="qc_end")

qc_params = {"start": qc_start.isoformat(), "end": qc_end.isoformat()}


qc_data = safe_get(f"{API_BASE}/qc", params=qc_params)

if qc_data:
    qc_df = pd.DataFrame({
        "Status": ["Completed", "Failed"],
        "Count": [qc_data["completed_tests"], qc_data["failed_tests"]]
    })
    fig_qc = px.bar(qc_df, x="Status", y="Count", color="Status", title="QC Test Outcomes")
    st.plotly_chart(fig_qc, use_container_width=True)


# ------ QA -------
st.subheader("🛡 Quality Assurance (QA)")

qa_col1,qa_col2 = st.columns(2)
qa_start = qa_col1.date_input("Start Date (QA)", value=latest_date.get("qa_latest_date", date.today()), key="qa_start")
qa_end = qa_col2.date_input("End Date (QA)", value=latest_date.get("qa_latest_date", date.today()), key="qa_end")

qa_params = {"start": qa_start.isoformat(), "end": qa_end.isoformat()}


qa_data = safe_get(f"{API_BASE}/qa", params=qa_params)
if qa_data:
    qa_df = pd.DataFrame({
        "Metric": ["Completion Rate", "Incident Resolution", "CAPA Closure", "Supplier Quality"],
        "Value": [
            qa_data["qa_completion_rate_percent"],
            qa_data["incident_resolution_rate_percent"],
            qa_data["avg_capa_closure_rate_percent"],
            qa_data["avg_supplier_quality_percent"]
        ]
    })
    fig_qa = px.bar(qa_df, x="Metric", y="Value", color="Metric", title="QA Performance Metrics (%)")
    st.plotly_chart(fig_qa, use_container_width=True)


st.success("✅ Dashboard data loaded successfully!")