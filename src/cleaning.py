from pathlib import Path
import pandas as pd

CITY_MAP = {
    "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
    "mumbai": "Mumbai", "bombay": "Mumbai",
    "gurugram": "Gurugram", "gurgaon": "Gurugram",
    "hyderabad": "Hyderabad", "hyd": "Hyderabad",
}
LAUNCH_TS = pd.Timestamp("2026-09-28 00:00:00")


def to_ist_naive(series: pd.Series) -> pd.Series:
    s = series.astype(str)
    is_utc = s.str.endswith("Z")
    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    if is_utc.any():
        out.loc[is_utc] = (
            pd.to_datetime(s.loc[is_utc], utc=True)
            .dt.tz_convert("Asia/Kolkata")
            .dt.tz_localize(None)
        )
    if (~is_utc).any():
        out.loc[~is_utc] = pd.to_datetime(s.loc[~is_utc])
    return out


def clean_datasets(data_dir: Path, out_dir: Path | None = None):
    orders = pd.read_csv(data_dir / "orders.csv")
    cost_rider = pd.read_csv(data_dir / "cost_rider_by_hour.csv")
    stores = pd.read_csv(data_dir / "stores.csv")
    exp = pd.read_csv(data_dir / "experiment_assignment.csv")

    audit = {
        "raw_rows": int(len(orders)),
        "exact_duplicate_rows": int(orders.duplicated().sum()),
        "duplicate_order_ids": int(orders.duplicated(subset=["order_id"]).sum()),
        "utc_rows": int(orders["created_at"].astype(str).str.endswith("Z").sum()),
        "test_rows_raw": int(orders["is_test"].fillna(False).sum()),
    }

    df = orders.drop_duplicates(subset=["order_id"], keep="first").copy()
    df = df[~df["is_test"].fillna(False)].copy()

    df["city_clean"] = df["city"].astype(str).str.strip().str.lower().map(CITY_MAP)
    unmapped_cities = int(df["city_clean"].isna().sum())

    df["created_at_ist"] = to_ist_naive(df["created_at"])
    df["hour_ist"] = df["created_at_ist"].dt.hour
    df["date_ist"] = df["created_at_ist"].dt.normalize()
    df["is_night"] = df["hour_ist"].between(0, 3)
    df["since_launch"] = df["created_at_ist"] >= LAUNCH_TS

    audit["unmapped_cities_after_clean"] = unmapped_cities
    audit["cleaned_rows"] = int(len(df))

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame([audit]).to_csv(out_dir / "cleaning_audit.csv", index=False)

    return {
        "orders_clean": df,
        "cost_rider": cost_rider,
        "stores": stores,
        "exp": exp,
        "audit": audit,
    }