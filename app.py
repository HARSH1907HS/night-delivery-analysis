from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Night Delivery Analysis", layout="wide")
st.title("Night vs. Day Delivery — Business Dashboard")
st.caption("Cleaned delivered orders since launch (28 Sep 2026, IST) | Pre-packaging & store fixed-cost CM")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUT_DIR = BASE_DIR / "outputs"


@st.cache_data
def load_dashboard_data():
    has_raw_data = (DATA_DIR / "orders.csv").exists()
    if has_raw_data:
        from analysis import run_pipeline

        out = run_pipeline()
        return {
            "mode": "live_pipeline",
            "summary": out["summary"],
            "delivered_all_count": len(out["metrics"]["delivered_all"]),
            "delivered_sl": out["metrics"]["delivered_sl"],
            "net_gmv_city": out["metrics"]["net_gmv_city"],
            "city_night_diag": out["metrics"]["city_night_diag"],
            "refund_table": out["metrics"]["refund_table"],
            "exp_summary": out["experiment"]["summary"],
            "lift_pct": out["experiment"]["lift_pct"],
            "z_stat": out["experiment"]["z_stat"],
        }

    summary_path = OUT_DIR / "summary_answers.csv"
    diag_path = OUT_DIR / "city_night_diagnostics.csv"
    audit_path = OUT_DIR / "cleaning_audit.csv"

    summary = pd.read_csv(summary_path) if summary_path.exists() else pd.DataFrame()
    city_diag = pd.read_csv(diag_path) if diag_path.exists() else pd.DataFrame()
    audit = pd.read_csv(audit_path) if audit_path.exists() else pd.DataFrame()

    return {
        "mode": "precomputed_outputs",
        "summary": summary,
        "city_diag": city_diag,
        "audit": audit,
    }


try:
    data = load_dashboard_data()
except Exception as e:
    st.error(f"Dashboard load error: {e}")
    st.stop()

if data["mode"] == "precomputed_outputs":
    st.info(
        "Raw `data/*.csv` files are gitignored for cloud deployment. "
        "Showing precomputed results from `outputs/`."
    )
    tab1, tab2, tab3 = st.tabs(["Overview", "City Diagnostics", "Cleaning Audit"])

    with tab1:
        st.subheader("12 Business Questions Summary")
        if not data["summary"].empty:
            st.dataframe(data["summary"], use_container_width=True)
        else:
            st.warning("`outputs/summary_answers.csv` not found.")

    with tab2:
        st.subheader("City-wise Night Diagnostics")
        if not data["city_diag"].empty:
            st.dataframe(data["city_diag"], use_container_width=True)
        else:
            st.warning("`outputs/city_night_diagnostics.csv` not found.")

    with tab3:
        st.subheader("Cleaning Audit")
        if not data["audit"].empty:
            st.dataframe(data["audit"], use_container_width=True)
        else:
            st.warning("`outputs/cleaning_audit.csv` not found.")
else:
    delivered_sl = data["delivered_sl"]
    cities = ["All"] + sorted(delivered_sl["city_clean"].dropna().unique().tolist())
    selected_city = st.sidebar.selectbox("Filter by City (Since Launch)", cities)

    view_df = (
        delivered_sl
        if selected_city == "All"
        else delivered_sl[delivered_sl["city_clean"] == selected_city]
    )

    tab1, tab2, tab3 = st.tabs(["Overview", "Night vs Day", "Experiment"])

    with tab1:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Delivered Orders (16w)", f"{data['delivered_all_count']:,}")
        c2.metric("Night Share", f"{view_df['is_night'].mean() * 100:.2f}%")
        c3.metric("Night AOV", f"₹{view_df[view_df['is_night']]['gmv'].mean():,.2f}")
        c4.metric("Exp Lift (Night/User)", f"{data['lift_pct']:.2f}%")

        st.subheader("Net GMV by City Since Launch")
        st.bar_chart(data["net_gmv_city"])

        st.subheader("12 Business Questions Summary")
        st.dataframe(data["summary"], use_container_width=True)

    with tab2:
        st.subheader("City-wise Night Diagnostics (Pre-Pkg/Store CM)")
        st.dataframe(data["city_night_diag"], use_container_width=True)
        st.bar_chart(data["city_night_diag"]["cm_pre_pkg_store"])

        st.subheader("Refund Rate Breakdown (Gross GMV basis)")
        st.dataframe(data["refund_table"], use_container_width=True)

    with tab3:
        st.metric("Lift (free_delivery vs control)", f"{data['lift_pct']:.2f}%", f"z = {data['z_stat']:.2f}")
        st.dataframe(data["exp_summary"], use_container_width=True)
        st.bar_chart(data["exp_summary"]["mean_per_user"])