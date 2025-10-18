from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import numpy as np
import onnxruntime as ort
import pandas as pd
import os


from database import get_db
import models

from ml.feature_utils import load_equipment_facts_as_df, make_recal_features

router = APIRouter(prefix="/predict", tags=["Prediction"])

# ------- MODEL GLOBALS --------
MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")
# ONNX_PATH = os.path.join(MODEL_DIR, "rf_pipeline.onnx")
ONNX_SESSIONS = {}
INPUT_NAME = None

feature_cols = [
    # Core reliability indicators
    "mtbf_hours", "mtbf_hours_lag_1", "mtbf_hours_roll_mean_3", "mtbf_roll_std_7",
    "mtbf_pct_change_3", "mtbf_diff_1",

    # Downtime trends
    "downtime_hours", "downtime_hours_lag_1", "downtime_roll_mean_3", "downtime_roll_std_7",

    # Spare parts and maintenance
    "spare_parts_used", "spare_parts_requested",
    "spare_parts_per_failure_30d", "num_failures_30d",
    "is_maintenance_corrective", "is_maintenance_preventive",

    # Flags and categorical signals
    "mtbf_below_100_recent",
    "status_live", "status_idle", "status_out_of_service",

    # Time features
    "day_of_week", "month", "is_weekend",

    # Missing indicators (robustness)
    "mtbf_hours_missing", "downtime_hours_missing"
]




# conert the hours to hours and minutes format
def hours_to_h_m(value: float):
    """Convert a decimal hour (e.g,. 3.5) into '3h 30m'."""
    hours = int(value)
    minutes = int((value - hours) * 60)
    return f"{hours}h {minutes}m"


# Load ONNX model

def load_onnx(model_name: str):
    """
    Load ONNX model once and cache the session.
    """
    if model_name in ONNX_SESSIONS:
        return ONNX_SESSIONS[model_name]

    # Adjusted path: look inside the correct subfolder (downtime, mtbf, recalibration)
    subdir = {
        "downtime": "downtime",
        "mtbf": "mtbf",
        "recal": "recalibration"
    }.get(model_name, "")

    model_path = os.path.join(MODEL_DIR, subdir, f"rf_{model_name}.onnx")

    if not os.path.exists(model_path):
        raise HTTPException(status_code=500, detail=f"{model_name.upper()} ONNX model not found. Train it first.")

    session = ort.InferenceSession(model_path)
    input_name = session.get_inputs()[0].name
    ONNX_SESSIONS[model_name] = (session, input_name)
    print(f"✅ ONNX model '{model_name}' loaded successfully from {model_path}")
    return session, input_name



# Build Features using the samerolling over windows logic used at training. 
def build_features(db: Session, equipment_id: int) -> np.ndarray:
    # Get last records using rolling computation
    records = (
        db.query(models.EquipmentFact)
        .filter(models.EquipmentFact.equipment_id == equipment_id)
        .order_by(models.EquipmentFact.date.asc())
        .all()
    )
    if not records or len(records) < 3:
        raise HTTPException(
            status_code=400,
            detail="Not enough records to compute rolling features (need at least 3)."
        )
    

    df = pd.DataFrame([{
        "date": r.date,
        "downtime_hours": r.downtime_hours,
        "mtbf_hours": r.mtbf_hours,
        "spare_parts_requested": r.spare_parts_requested,
        "spare_parts_used": r.spare_parts_used,
        "status": r.status,
        "maintenance_type": r.maintenance_type
    } for r in records]).sort_values("date")


    # Create lag and rolling features
    df["downtime_hours_lag_1"] = df["downtime_hours"].shift(1)
    df["downtime_hours_lag_2"] = df["downtime_hours"].shift(2)
    df["downtime_hours_lag_3"] = df["downtime_hours"].shift(3)
    df["downtime_hours_roll_mean_3"] = df["downtime_hours"].rolling(window=3).mean()

    df["mtbf_hours_lag_1"] = df["mtbf_hours"].shift(1)
    df["mtbf_hours_roll_mean_3"] = df["mtbf_hours"].rolling(window=3).mean()

    # Use the most recent row for prediction
    latest = df.iloc[-1]

    # Date-based features
    latest_date = pd.to_datetime(latest["date"])
    day_of_week = latest_date.dayofweek
    month = latest_date.month

    # One-hot encodings (status + maintenance_type)
    status_live = 1 if latest["status"] == "live" else 0
    status_idle = 1 if latest["status"] == "idle" else 0
    status_out_of_service = 1 if latest["status"] == "out_of_service" else 0
    is_maintenance_corrective = 1 if latest["maintenance_type"] == "corrective" else 0
    is_maintenance_preventive = 1 if latest["maintenance_type"] == "preventive" else 0

    # Return full 15-feature vector
    features = np.array([[
        latest["downtime_hours_lag_1"] or 0,
        latest["downtime_hours_lag_2"] or 0,
        latest["downtime_hours_lag_3"] or 0,
        latest["downtime_hours_roll_mean_3"] or 0,
        latest["mtbf_hours_lag_1"] or 0,
        latest["mtbf_hours_roll_mean_3"] or 0,
        latest["spare_parts_requested"],
        latest["spare_parts_used"],
        day_of_week,
        month,
        status_live,
        status_idle,
        status_out_of_service,
        is_maintenance_corrective,
        is_maintenance_preventive
    ]], dtype=np.float32)

    last_mean_downtime = df["downtime_hours"].tail(3).mean()
    last_mean_mtbf = df["mtbf_hours"].tail(3).mean()

    summary = {
        "last_mean_downtime": {
            "hours": round(last_mean_downtime, 2),
            "formatted": hours_to_h_m(last_mean_downtime)
        },
        "last_mean_mtbf": {
            "hours": round(last_mean_mtbf, 2),
            "formatted": hours_to_h_m(last_mean_mtbf)
        },
        "latest_record_date": latest_date.strftime("%Y-%m-%d")
    }

    return features, summary



def build_recal_features(db: Session, equipment_id: int):
    # Enhanced query & validation
    records = (
        db.query(models.EquipmentFact)
        .filter(models.EquipmentFact.equipment_id == equipment_id)
        .order_by(models.EquipmentFact.date.asc())
        .all()
    )

    if not records or len(records) < 3:
        raise HTTPException(
            status_code=400,
            detail="Not enough records to compute recalibration features (need at least 3)."
        )

    # Convert records to DataFrame
    df = pd.DataFrame([r.__dict__ for r in records])


    # Feature engineering step
    df = make_recal_features(df)
    df = df.sort_values("date")

    # Extract latest row for prediction
    latest = df.iloc[-1]
    features = latest[feature_cols].fillna(0).to_numpy(dtype=np.float32).reshape(1, -1)

    # Compute your last_mean_downtime and last_mean_mtbf before building summary
    last_mean_downtime = latest["downtime_hours"]
    last_mean_mtbf = latest["mtbf_hours"]
    latest_date = latest["date"]

    # Build summary
    summary = {
        "last_mean_downtime": {
            "hours": round(last_mean_downtime, 2),
            "formatted": hours_to_h_m(last_mean_downtime)
        },
        "last_mean_mtbf": {
            "hours": round(last_mean_mtbf, 2),
            "formatted": hours_to_h_m(last_mean_mtbf)
        },
        "latest_record_date": latest_date.strftime("%Y-%m-%d")
    }

    return features, summary





# ---------------- ROUTE ----------------
@router.get("/downtime/{equipment_id}")
def predict_next_downtime(equipment_id: int, db: Session = Depends(get_db)):
    session, input_name = load_onnx("downtime")
    features, summary = build_features(db, equipment_id)

    try:
        output = session.run(None, {input_name: features})[0]
        pred = float(output.flatten()[0])

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ONNX inference error: {e}")

    return {
        "equipment_id": equipment_id,
        "predicted_next_downtime": {
            "hours": round(pred, 2),
            "formatted": hours_to_h_m(pred)
        },
        **summary
    }


@router.get("/mtbf/{equipment_id}")

def predict_next_mtbf(equipment_id: int, db: Session = Depends(get_db)):
    session, input_name = load_onnx("mtbf")
    features, summary = build_features(db, equipment_id)

    try:
        output = session.run(None, {input_name: features})[0]
        pred = float(output.flatten()[0])
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ONNX inference error: {e}")
    
    return {
        "equipment_id": equipment_id,
        "predicted_next_mtbf": {
            "hours": round(pred, 2),
            "formatted": hours_to_h_m(pred)
        },
        **summary
    }


@router.get("/recal/{equipment_id}")
def predict_recalibration(equipment_id: int, db: Session = Depends(get_db)):
    session, input_name = load_onnx("recal")
    features, summary = build_recal_features(db, equipment_id)

    try:
        probs = session.run(None, {input_name: features})[0][0]
        label = int(np.argmax(probs))
        confidence = float(np.max(probs))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ONNX inference error: {e}")

    mtbf_hours = summary.get("last_mean_mtbf", {}).get("hours", 0)
    expected_days = round(mtbf_hours / 24, 1)

    return {
        "equipment_id": equipment_id,
        "predicted_recalibration_status": {
            "due": bool(label),
            "confidence": round(confidence, 3),
            "expected_days": f"~{expected_days} days"
        },
        **summary
    }
