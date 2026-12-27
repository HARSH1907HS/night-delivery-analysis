# Night vs. Day Delivery Analysis

Modular Python pipeline, SQL port, and interactive Streamlit dashboard analyzing 16 weeks of delivered orders since launch (28 Sep 2026, IST) across Night vs. Day slots, contribution margin (pre-packaging & store fixed-cost), refunds, and experiment lift.

- **Live Dashboard:** https://night-delivery-analysis-ys9ygg2o62rveapi9vfhmk.streamlit.app
- **SQL Queries:** `sql/night_delivery_analysis.sql` (MySQL-compatible deduplication, IST conversion, Q1–Q12 metrics, and experiment joins)

## Dashboard & Deployment
- **Dual-Mode `app.py`:** Automatically runs `analysis.run_pipeline()` when raw `data/orders.csv` is present locally, and falls back to precomputed files in `outputs/` (`summary_answers.csv`, `city_night_diagnostics.csv`, `cleaning_audit.csv`) on Streamlit Community Cloud.
- **Interactive Views:** Top KPI cards, city focus filter, 12-question summary table, dynamic city-diagnostics bar charts, and cleaning audit logs.

## SQL Analysis (`sql/night_delivery_analysis.sql`)
- Cleans and deduplicates `raw_orders` using `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_timestamp_utc DESC)` and converts UTC timestamps to IST (`+05:30`).
- Flags Night delivery windows (`22:00`–`05:59` IST) and computes city-level GMV, CM, refund rates, repeat behavior, and `free_delivery` vs. `control` experiment metrics.

## Key Findings (Q1–Q12)

| Question | Metric | Value | Notes |
| :--- | :--- | :--- | :--- |
| **Q1** | Delivered orders (16w) | 316,981 | Cleaned orders since launch |
| **Q2** | Top Net GMV city | Bengaluru (32,768,928.70) | Highest cumulative net GMV |
| **Q3** | Night order share (%) | 16.89% | Share of delivered orders at night |
| **Q4** | AOV (Night / Day) | 475.08 / 575.30 | Average order value comparison |
| **Q5** | On-time % (Night / Day) | 80.31% / 66.58% | Delivery SLA performance |
| **Q6** | Pre-pkg/store CM (Night / Day) | 417.81 / 543.76 | Contribution margin before fixed/pkg costs |
| **Q7** | Lowest night CM city | Gurugram (413.85) | Lowest night contribution margin |
| **Q8** | Night repeat rate (%) | 85.72% | Repeat ordering rate among night users |
| **Q9** | Refund rate % (Night / Day) | 3.85% / 1.69% | Gross GMV refund basis |
| **Q10** | Duplicate `order_id` rows removed | 3,702 | Deduplication audit count |
| **Q11** | Raw UTC rows processed | 102,224 | Audit scope note (verify exact Q11 label in `outputs/summary_answers.csv`) |
| **Q12** | Experiment lift (`free_delivery` vs `control`) | 14.85% (`z = 6.39`) | Night orders per user lift |