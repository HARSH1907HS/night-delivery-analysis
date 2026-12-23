import pandas as pd


def compute_core_metrics(bundle: dict) -> dict:
    df = bundle["orders_clean"]
    cost_rider = bundle["cost_rider"]
    stores = bundle["stores"]
    audit = bundle["audit"]

    delivered_all = df[df["status"] == "DELIVERED"].copy()
    delivered_sl = delivered_all[delivered_all["since_launch"]].copy()
    delivered_sl = delivered_sl.merge(
        cost_rider, left_on="hour_ist", right_on="hour", how="left"
    )

    delivered_sl["net_rev"] = (
        delivered_sl["gmv"] - delivered_sl["discount"] + delivered_sl["delivery_fee"]
    )
    delivered_sl["cm_pre_pkg_store"] = (
        delivered_sl["net_rev"] - delivered_sl["rider_cost_per_order"]
    )
    delivered_sl["on_time"] = (
        delivered_sl["delivered_minutes"] <= delivered_sl["promised_minutes"]
    )

    sl_fin = df[df["since_launch"] & df["status"].isin(["DELIVERED", "REFUNDED"])].copy()

    # Q2: Net GMV by city since launch
    net_gmv_city = (
        sl_fin.groupby("city_clean", dropna=False)
        .apply(
            lambda g: g["gmv"].sum() - g.loc[g["status"] == "REFUNDED", "gmv"].sum(),
            include_groups=False,
        )
        .sort_values(ascending=False)
    )

    # Q3, Q4, Q5, Q6
    night_share = float(delivered_sl["is_night"].mean() * 100)
    aov = delivered_sl.groupby("is_night")["gmv"].mean()
    on_time_pct = delivered_sl.groupby("is_night")["on_time"].mean() * 100
    cm_night_day = delivered_sl.groupby("is_night")["cm_pre_pkg_store"].mean()

    # Q7: City-level night CM + store-nights context
    n_nights = int(delivered_sl[delivered_sl["is_night"]]["date_ist"].nunique())
    store_nights_city = (
        stores[stores["night_enabled"]]
        .groupby("city")["store_id"]
        .count()
        .mul(n_nights)
        .rename("store_nights")
    )
    city_night_diag = (
        delivered_sl[delivered_sl["is_night"]]
        .groupby("city_clean")
        .agg(
            night_orders=("order_id", "count"),
            avg_gmv=("gmv", "mean"),
            avg_discount=("discount", "mean"),
            avg_fee=("delivery_fee", "mean"),
            avg_rider_cost=("rider_cost_per_order", "mean"),
            cm_pre_pkg_store=("cm_pre_pkg_store", "mean"),
        )
        .join(store_nights_city)
        .sort_values("cm_pre_pkg_store")
    )

    # Q8: Night repeat rate
    night_cust = delivered_sl[delivered_sl["is_night"]].groupby("customer_id")["order_id"].count()
    night_repeat_rate = float((night_cust >= 2).mean() * 100)

    # Q9: Refund rate (refunded GMV as % of GMV)
    refund_table = (
        sl_fin.groupby("is_night")
        .apply(
            lambda g: pd.Series({
                "gross_gmv": g["gmv"].sum(),
                "refunded_gmv_abs": g.loc[g["status"] == "REFUNDED", "gmv"].abs().sum(),
                "refund_rate_pct": (
                    g.loc[g["status"] == "REFUNDED", "gmv"].abs().sum() / g["gmv"].sum() * 100
                ),
            }),
            include_groups=False,
        )
    )

    return {
        "delivered_all": delivered_all,
        "delivered_sl": delivered_sl,
        "net_gmv_city": net_gmv_city,
        "night_share": night_share,
        "aov": aov,
        "on_time_pct": on_time_pct,
        "cm_night_day": cm_night_day,
        "city_night_diag": city_night_diag,
        "night_repeat_rate": night_repeat_rate,
        "refund_table": refund_table,
        "n_nights": n_nights,
        "audit": audit,
    }