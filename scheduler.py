import os
import json
from apscheduler.schedulers.background import BackgroundScheduler
from datetime import datetime, timedelta
import logging
from ml.equipment_ml import train_export_downtime_model, train_export_mtbf_model, train_export_recalibration_model

logging.basicConfig(level=logging.INFO)
scheduler = BackgroundScheduler()


def retrain_downtime_job():
    logging.info(f"Retraining model started at {datetime.now()}")
    try:
        meta = train_export_downtime_model(output_dir="models/downtime")
        logging.info(f"Model retrained successfully: {meta}")
    except Exception as e:
        logging.error(f"Model retraining failed: {e}", exc_info=True)


def retrain_mtbf_job():
    logging.info(f"[MTBF Model] Retraining started at {datetime.now()}")
    try:
        meta = train_export_mtbf_model(output_dir="models/mtbf")
        logging.info(f"[MTBF Model] Retrained successfully: {meta}")
    except Exception as e:
        logging.error(f"[MBTF Model] Retrainig failed: {e}", exc_info=True)


def retrain_recalibration_job():
    logging.info(f"[Recalibration Model] Retraining started at {datetime.now()}")
    try:
        meta = train_export_recalibration_model(output_dir="models/recalibration")
        logging.info(f"[Recalibration Model] Retrained successfully: {meta}")
    except Exception as e:
        logging.error(f"[Recalibration Model] Retrainig failed: {e}", exc_info=True)


def should_retrain(meta_path: str, weeks: int = 4) -> bool:
    if not os.path.exists(meta_path):
        return True

    try:
        with open(meta_path) as f:
            meta = json.load(f)
        last_trained = datetime.fromisoformat(meta.get("last_trained_at"))
        if datetime.now() - last_trained >= timedelta(weeks=weeks):
            return True
        logging.info(f"[Scheduler] {meta_path} model still fresh — skipping retrain.")
        return False
    except Exception as e:
        logging.warning(f"[Scheduler] Failed to read {meta_path}: {e}. Retraining anyway.")
        return True
    


def start_scheduler():
    """Start background jobs for all models."""
    if scheduler.running:
        logging.info("[Scheduler] Already running.")
        return

    # Downtime model
    if should_retrain("models/downtime/metadata_downtime.json"):
        retrain_downtime_job()
    scheduler.add_job(retrain_downtime_job, "interval", weeks=4, id="downtime_retrain", replace_existing=True)

    # MTBF model
    if should_retrain("models/mtbf/metadata_mtbf.json"):
        retrain_mtbf_job()
    scheduler.add_job(retrain_mtbf_job, "interval", weeks=4, id="mbft_retrain", replace_existing=True)

    # Recalibration model
    if should_retrain("models/recalibration/metadata_recal.json"):
        retrain_recalibration_job()
    scheduler.add_job(retrain_recalibration_job, "interval", weeks=4, id="recalibration_retrain", replace_existing=True)

    scheduler.start()
    logging.info("[Scheduler] All model retrain schedulers started.")


def stop_scheduler():
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logging.info("[Scheduler] Scheduler stopped cleanly.")


def stop_scheduler():
    """
    Stop background scheduler cleanly.
    """
    if scheduler.running:
        scheduler.shutdown(wait=False)
        logging.info("[Scheduler] Scheduler stopped cleanly.")