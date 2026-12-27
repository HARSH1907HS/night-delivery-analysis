from pathlib import Path
import re
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Night Delivery Analysis", layout="wide")
st.title("Night vs. Day Delivery — Business Dashboard")
st.caption(
    "Cleaned delivered orders since launch (28 Sep 2026, IST) | "
    "Pre-packaging & store fixed-cost CM"
)

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUT_DIR = BASE_DIR / "outputs"


def _answer_map(summary_df: pd.DataFrame) -> dict[str, str]:
    if summary_df.empty or not {"q", "value"}.issubset(summary_df.columns):
        return {}
    return dict(
        zip(
            summary_df["q"].astype(str).str.strip(),
            summary_df["value"].astype(str).str.strip(),
        )
    )


def _extract_number(text: str, index: int = 0, default: str = "—") -> str:
    matches = re.findall(r"-?\d[\d,]*(?:\.\d+)?%?", str(text))
    if not matches or index >= len(matches):
        return default
    return matches[index]


def _numeric_series(df: pd.DataFrame, col: str) -> pd.Series:
    cleaned = (
        df[col]
        .astype(str)
        .str.replace(",", "", regex=False)
        .str.replace("%", "", regex=False)
        .str.replace("₹", "", regex=False)
        .str.strip()
    )
    return pd.to_numeric(cleaned, errors="coerce")


def render_cfo_memo() -> None:
    st.subheader("CFO Memo — Night vs. Day Delivery Performance")
    st.caption("16 weeks since 28 Sep 2026 (IST) | Pre-packaging & store fixed-cost CM")
    st.markdown(
        """
        **Executive Summary**  
        Across **316,981** cleaned delivered orders, Night delivery contributes **16.89%** of volume with higher on-time SLA (**80.31%** vs. **66.58%** Day) and strong repeat retention (**85.72%**). However, Night AOV is lower (**475.08** vs. **575.30**), pre-packaging/store CM trails Day (**417.81** vs. **543.76**, lowest in **Gurugram** at **413.85**), and refund rates are elevated (**3.85%** vs. **1.69%**). **Bengaluru** leads Net GMV (**32.77M**).

        **Experiment & Recommendation**  
        The `free_delivery` experiment lifts night orders per user by **14.85%** (`z = 6.39`). Roll out selectively to high-retention cohorts while pairing with refund/SLA controls and city-level CM guardrails (especially in Gurugram).
        """
    )


@st.cache_data
def load_dashboard_data():
    if (DATA_DIR / "orders.csv").exists():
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
    summary_df = data["summary"]
    diag_df = data["city_diag"].copy()
    audit_df = data["audit"].copy()
    ans = _answer_map(summary_df)

    city_col = next(
        (c for c in ["city_clean", "city", "City"] if c in diag_df.columns),
        None,
    )
    if city_col:
        diag_df = diag_df.set_index(city_col)

    cities = ["All"] + (sorted(diag_df.index.astype(str).unique().tolist()) if not diag_df.empty else [])
    selected_city = st.sidebar.selectbox("City Focus (Precomputed)", cities)

    view_diag = (
        diag_df
        if selected_city == "All" or diag_df.empty
        else diag_df.loc[[selected_city]]
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Delivered Orders (16w)", _extract_number(ans.get("Q1", "")))
    c2.metric("Night Order Share", _extract_number(ans.get("Q3", "")))
    c3.metric("Night AOV", f"₹{_extract_number(ans.get('Q4', ''), 0)}")
    c4.metric("Experiment Lift", _extract_number(ans.get("Q12", ""), 0))

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Overview", "City Diagnostics", "Cleaning Audit", "CFO Memo"]
    )

    with tab1:
        st.subheader("12 Business Questions Summary")
        if not summary_df.empty:
            st.dataframe(summary_df, use_container_width=True, hide_index=True)
        else:
            st.warning("`outputs/summary_answers.csv` not found.")

    with tab2:
        st.subheader("City-wise Night Diagnostics")
        if not diag_df.empty:
            st.dataframe(view_diag, use_container_width=True)

            numeric_cols = [
                col for col in diag_df.columns
                if _numeric_series(diag_df, col).notna().sum() > 0
            ]
            if numeric_cols:
                metric_col = st.selectbox("Chart Metric", numeric_cols)
                chart_data = pd.DataFrame(
                    {metric_col: _numeric_series(diag_df, metric_col)},
                    index=diag_df.index,
                ).dropna()
                st.bar_chart(chart_data)
        else:
            st.warning("`outputs/city_night_diagnostics.csv` not found.")

    with tab3:
        st.subheader("Cleaning Audit")
        if not audit_df.empty:
            st.dataframe(audit_df, use_container_width=True, hide_index=True)
        else:
            st.warning("`outputs/cleaning_audit.csv` not found.")

    with tab4:
        render_cfo_memo()

    st.caption("Cloud mode: rendered from precomputed CSVs in `outputs/` (raw `data/*.csv` excluded via `.gitignore`).")
else:
    delivered_sl = data["delivered_sl"]
    cities = ["All"] + sorted(delivered_sl["city_clean"].dropna().unique().tolist())
    selected_city = st.sidebar.selectbox("Filter by City (Since Launch)", cities)

    view_df = (
        delivered_sl
        if selected_city == "All"
        else delivered_sl[delivered_sl["city_clean"] == selected_city]
    )

    tab1, tab2, tab3, tab4 = st.tabs(
        ["Overview", "Night vs Day", "Experiment", "CFO Memo"]
    )

    with tab1:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Delivered Orders (16w)", f"{data['delivered_all_count']:,}")
        c2.metric("Night Share", f"{view_df['is_night'].mean() * 100:.2f}%")
        c3.metric("Night AOV", f"₹{view_df[view_df['is_night']]['gmv'].mean():,.2f}")
        c4.metric("Exp Lift (Night/User)", f"{data['lift_pct']:.2f}%")

        st.subheader("Net GMV by City Since Launch")
        st.bar_chart(data["net_gmv_city"])

        st.subheader("12 Business Questions Summary")
        st.dataframe(data["summary"], use_container_width=True, hide_index=True)

    with tab2:
        st.subheader("City-wise Night Diagnostics (Pre-Pkg/Store CM)")
        st.dataframe(data["city_night_diag"], use_container_width=True)
        st.bar_chart(data["city_night_diag"]["cm_pre_pkg_store"])

        st.subheader("Refund Rate Breakdown (Gross GMV basis)")
        st.dataframe(data["refund_table"], use_container_width=True)

    with tab3:
        st.metric(
            "Lift (free_delivery vs control)",
            f"{data['lift_pct']:.2f}%",
            f"z = {data['z_stat']:.2f}",
        )
        st.dataframe(data["exp_summary"], use_container_width=True)
        st.bar_chart(data["exp_summary"]["mean_per_user"])

    with tab4:
        render_cfo_memo()