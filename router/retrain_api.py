# routes/retrain.py
from fastapi import APIRouter, HTTPException
import logging
from ml.equipment_ml import train_export_downtime_model, train_export_mtbf_model, train_export_recalibration_model

router = APIRouter(prefix="/retrain_api", tags=["Model Retraining"])

@router.post("/retrain-downtime")
def retrain_downtime():
    """
    Manually retrain the Random Forest model and export ONNX.
    Useful if you just updated the data and don't want to wait for the next monthly job.
    """
    logging.info("[Manual Retrain] Downtime model retrain triggered.")
    try:
        meta = train_export_downtime_model(output_dir="models/downtime")
        return {"message": "Downtime model retrained.", "metadata": meta}
    except Exception as e:
        logging.error(f"[Manual Retrain] Downtime failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Retraining failed: {e}")


@router.post("/retrain-mtbf")
def retrain_mtbf():
    """
    Manually retrain the Random Forest model and export ONNX.
    Useful if you just updated the data and don't want to wait for the next monthly job.
    """
    logging.info("[Manual Retrain] MTBF model retrain triggered.")
    try:
        meta = train_export_mtbf_model(output_dir="models/mtbf")
        return {"message": "MTBF model retrained.", "metadata": meta}
    except Exception as e:
        logging.error(f"[Manual Retrain] MTBF failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Retraining failed: {e}")


@router.post("/retrain-recalibration")
def retrain_recalibration():
    """
    Manually retrain the Random Forest model and export ONNX.
    Useful if you just updated the data and don't want to wait for the next monthly job.
    """
    logging.info("[Manual Retrain] Recalibration model retrain triggered.")
    try:
        meta = train_export_recalibration_model(output_dir="models/recalibration")
        return {"message": "Recalibration model retrained.", "metadata": meta}
    except Exception as e:
        logging.error(f"[Manual Retrain] Recalibration failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Retraining failed: {e}")
