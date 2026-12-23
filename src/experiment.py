import numpy as np
import pandas as pd


def evaluate_experiment(exp_df: pd.DataFrame, delivered_sl: pd.DataFrame) -> dict:
    night_orders = (
        delivered_sl[delivered_sl["is_night"]]
        .groupby("customer_id")["order_id"]
        .count()
        .rename("night_orders")
    )
    merged = exp_df.merge(night_orders, on="customer_id", how="left")
    merged["night_orders"] = merged["night_orders"].fillna(0.0)

    summary = (
        merged.groupby("experiment_group")["night_orders"]
        .agg(users="count", total_night_orders="sum", mean_per_user="mean", std_per_user="std")
    )

    ctrl = summary.loc["control"]
    treat = summary.loc["free_delivery"]

    diff = float(treat["mean_per_user"] - ctrl["mean_per_user"])
    lift_pct = float(diff / ctrl["mean_per_user"] * 100)

    se = np.sqrt(
        (treat["std_per_user"] ** 2) / treat["users"]
        + (ctrl["std_per_user"] ** 2) / ctrl["users"]
    )
    z_stat = float(diff / se) if se > 0 else np.nan

    return {
        "summary": summary,
        "diff_per_user": diff,
        "lift_pct": lift_pct,
        "z_stat": z_stat,
    }