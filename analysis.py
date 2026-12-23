from pathlib import Path
import pandas as pd

from src.cleaning import clean_datasets
from src.experiment import evaluate_experiment
from src.metrics import compute_core_metrics

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
OUT_DIR = BASE_DIR / "outputs"


def run_pipeline():
    bundle = clean_datasets(DATA_DIR, OUT_DIR)
    m = compute_core_metrics(bundle)
    exp_res = evaluate_experiment(bundle["exp"], m["delivered_sl"])

    audit = m["audit"]
    net_gmv_city = m["net_gmv_city"]
    city_night_diag = m["city_night_diag"]
    refund_table = m["refund_table"]

    summary = pd.DataFrame([
        {"q": "Q1", "metric": "Delivered orders (16 weeks)", "value": f"{len(m['delivered_all']):,}"},
        {"q": "Q2", "metric": "Top Net GMV city", "value": f"{net_gmv_city.index[0]} ({net_gmv_city.iloc[0]:,.2f})"},
        {"q": "Q3", "metric": "Night order share (%)", "value": f"{m['night_share']:.2f}%"},
        {"q": "Q4", "metric": "AOV Night / Day", "value": f"{m['aov'][True]:.2f} / {m['aov'][False]:.2f}"},
        {"q": "Q5", "metric": "On-time % Night / Day", "value": f"{m['on_time_pct'][True]:.2f}% / {m['on_time_pct'][False]:.2f}%"},
        {"q": "Q6", "metric": "Pre-pkg/store CM Night / Day", "value": f"{m['cm_night_day'][True]:.2f} / {m['cm_night_day'][False]:.2f}"},
        {"q": "Q7", "metric": "Lowest night CM city", "value": f"{city_night_diag.index[0]} ({city_night_diag['cm_pre_pkg_store'].iloc[0]:.2f})"},
        {"q": "Q8", "metric": "Night repeat rate (%)", "value": f"{m['night_repeat_rate']:.2f}%"},
        {"q": "Q9", "metric": "Refund rate % Night / Day", "value": f"{refund_table.loc[True, 'refund_rate_pct']:.2f}% / {refund_table.loc[False, 'refund_rate_pct']:.2f}%"},
        {"q": "Q10", "metric": "Duplicate order_id rows removed", "value": f"{audit['duplicate_order_ids']:,}"},
        {"q": "Q11", "metric": "Raw UTC rows", "value": f"{audit['utc_rows']:,}"},
        {"q": "Q12", "metric": "Experiment lift (free_delivery vs control)", "value": f"{exp_res['lift_pct']:.2f}% (z={exp_res['z_stat']:.2f})"},
    ])
    summary.to_csv(OUT_DIR / "summary_answers.csv", index=False)
    city_night_diag.to_csv(OUT_DIR / "city_night_diagnostics.csv")
    return {"bundle": bundle, "metrics": m, "experiment": exp_res, "summary": summary}


if __name__ == "__main__":
    out = run_pipeline()
    print(out["summary"].to_string(index=False))