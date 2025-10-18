from typing import Optional, List
import pandas as pd
from sqlalchemy.orm import Session

import models
from utils import filter_by_date_or_timestamp

def load_equipment_facts_as_df(db: Session, start: Optional[str] = None, end: Optional[str] = None) -> pd.DataFrame:
    """
    Load EquipmentFact rows from DB into a pandas DataFrame.
    start/end are date strings (ISO) or None. Uses your filter_by_date_or_timestamp helper for DB-side filtering.
    """

    q = db.query(models.EquipmentFact)
    q = filter_by_date_or_timestamp(q, models.EquipmentFact, start, end)
    rows = q.all()
    if not rows:
        return pd.DataFrame()
    records = []
    for r in rows:
        records.append({
            "id": r.id,
            "equipment_id": r.equipment_id,
            "date": r.date,
            "status": r.status,
            "downtime_hours": r.downtime_hours,
            "maintenance_type": r.maintenance_type,
            "mtbf_hours": r.mtbf_hours,
            "spare_parts_requested": r.spare_parts_requested,
            "spare_parts_used": r.spare_parts_used,
            # any other fields you want to include
        })
    df = pd.DataFrame.from_records(records)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values(["equipment_id", "date"]).reset_index(drop=True)
    return df


def create_lag_and_rolling_features(df: pd.DataFrame,
                                    lag_cols: List[str] = ["downtime_hours", "mtbf_hours"],
                                    lags: List[int] = [1, 2, 3],
                                    rolling_windows: List[int] = [3, 7]) -> pd.DataFrame:
    """
    Given a DataFrame sorted by equipment_id, date, produce lag features and rolling means.
    Returns new DataFrame sorted as input; rows with missing lags are dropped (cold start).
    """
    if df.empty:
        return df.copy()
    
    out = df.copy()

    # create lags
    for col in lag_cols:
        for lag in lags:
            out[f"{col}_lag_{lag}"] = out.groupby("equipment_id")[col].shift(lag)


    # rolling means (sing shifted windows to avoid any leakage)
    for col in lag_cols:
        for w in rolling_windows:
            out[f"{col}_roll_mean_{w}"] = (
                 out.groupby("equipment_id")[col].shift(1).rolling(window=w, min_periods=1).mean().reset_index(level=0, drop=True).fillna(0)
            )

    # time features
    out["day_of_week"] = out["date"].dt.dayofweek
    out["month"] = out["date"].dt.month
    # categorical one-hot (status, maintenance)
    out["status_live"] = (out["status"] == "live").astype(int)
    out["status_idle"] = (out["status"] == "idle").astype(int)
    out["status_out_of_service"] = (out["status"] == "out_of_service").astype(int)
    out["is_maintenance_corrective"] = (out["maintenance_type"] == "corrective").astype(int)
    out["is_maintenance_preventive"] = (out["maintenance_type"] == "preventive").astype(int)

    return out

    
# Cell 4: create next-target (predict next record's downtime_hours)
def build_training_dataframe(df: pd.DataFrame, target_col="downtime_hours"):
    df2 = df.copy()
    df2["target_next"] = df2.groupby("equipment_id")[target_col].shift(-1)
    df2 = df2.dropna(subset=["target_next"])   # drop last row per equipment
    return df2


EPS = 1e-6

def make_recal_features(df):
    """
    Input:
      df: rows for many equipment_ids sorted by ['equipment_id','date'] with columns:
          ['date','equipment_id','downtime_hours','mtbf_hours','spare_parts_requested','spare_parts_used','status','maintenance_type', ...]
    Output:
      df_out: original df with new engineered features (lagged, rolling, trend, flags).
    NOTE: this function does NOT drop rows; downstream you can drop rows with missing target or insufficient history.
    """
    out = df.sort_values(['equipment_id','date']).copy()

    # LAGS (1..3)
    for col in ['downtime_hours','mtbf_hours','spare_parts_requested','spare_parts_used']:
        for lag in (1,2,3):
            out[f'{col}_lag_{lag}'] = out.groupby('equipment_id')[col].shift(lag)

    # Rolling means and std (shifted to avoid leakage)
    windows = [3,7]
    for col in ['downtime_hours','mtbf_hours']:
        for w in windows:
            # shift by 1 so rolling uses only past values up to t-1
            out[f'{col}_roll_mean_{w}'] = (
                out.groupby('equipment_id')[col].shift(1).rolling(window=w, min_periods=1).mean().reset_index(level=0, drop=True).fillna(0)
            )
            out[f'{col}_roll_std_{w}'] = (
                out.groupby('equipment_id')[col].shift(1).rolling(window=w, min_periods=1).std().reset_index(level=0, drop=True).fillna(0)
            )

    # Ensure date column is datetime
    out['date'] = pd.to_datetime(out['date'], errors='coerce')

    # Optional: drop rows with invalid dates
    out = out.dropna(subset=['date'])

    # Trend / diffs
    out['mtbf_diff_1'] = out['mtbf_hours'] - out['mtbf_hours_lag_1']
    out['mtbf_pct_change_3'] = (out['mtbf_hours'] - out['mtbf_hours_roll_mean_3']) / (out['mtbf_hours_roll_mean_3'] + EPS)

    # Rolling features (optional, adds smoothing)
    out["mtbf_roll_std_7"] = (
        out.groupby("equipment_id", group_keys=False)["mtbf_hours"]
        .apply(lambda s: s.rolling(7, min_periods=1).std())
    )
    out["downtime_roll_mean_3"] = (
        out.groupby("equipment_id", group_keys=False)["downtime_hours"]
        .apply(lambda s: s.rolling(3, min_periods=1).mean())
    )
    out["downtime_roll_std_7"] = (
        out.groupby("equipment_id", group_keys=False)["downtime_hours"]
        .apply(lambda s: s.rolling(7, min_periods=1).std())
    )

    # Counts in windows: number of downtimes > 0 in last N days (requires date index)
    out['downtime_event'] = (out['downtime_hours'] > 0).astype(int)
    out['num_failures_30d'] = (
    out.groupby('equipment_id')['downtime_event']
       .rolling(window=30, min_periods=1)
       .sum()
       .reset_index(level=0, drop=True)
)


   

    # Time features
    out['day_of_week'] = out['date'].dt.dayofweek
    out['month'] = out['date'].dt.month
    out['is_weekend'] = out['day_of_week'].isin([5,6]).astype(int)

    # One-hot simple status/type
    out['status_live'] = (out['status']=='live').astype(int)
    out['status_idle'] = (out['status']=='idle').astype(int)
    out['status_out_of_service'] = (out['status']=='out_of_service').astype(int)
    out['is_maintenance_corrective'] = (out['maintenance_type']=='corrective').astype(int)
    out['is_maintenance_preventive'] = (out['maintenance_type']=='preventive').astype(int)

    # Derived ratios (safe)
    out['spare_parts_per_failure_30d'] = out['spare_parts_used'] / (out['num_failures_30d'] + 1)

    # Flags
    out['mtbf_below_100_recent'] = (
        out.groupby('equipment_id', group_keys=False)['mtbf_hours']
           .apply(lambda s: s.shift(1).rolling(3, min_periods=1).min())
           .reset_index(level=0, drop=True)
           .lt(100).astype(int)
    )

    # Missingness indicators
    for col in ['mtbf_hours','downtime_hours','spare_parts_used','spare_parts_requested']:
        out[f'{col}_missing'] = out[col].isna().astype(int)
        out[col] = out[col].fillna(0)

    return out





def load_equipment_facts_for_equipment(db: Session, equipment_id: int) -> pd.DataFrame:
    """
    Load equipment facts filtered for a specific equipment_id.
    """
    df = load_equipment_facts_as_df(db)
    return df[df["equipment_id"] == equipment_id].copy()




