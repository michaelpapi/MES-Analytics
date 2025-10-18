# schemas.py
from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime

# ---------- Equipment ----------

class EquipmentSummary(BaseModel):
    total_equipment: int
    live_count: int
    idle_count: int
    out_of_service_count: int
    mean_downtime_hours: float
    preventive_count: int
    corrective_count: int

    class Config:
        from_attributes = True


class PerEquipmentItem(BaseModel):
    equipment_id: int
    equipment_name: Optional[str]
    equipment_type: Optional[str]
    location: Optional[str]
    manufacturer: Optional[str]
    latest_status: Optional[str]
    latest_date: Optional[date]
    downtime_hours_in_range: float
    preventive_count: int
    corrective_count: int
    mtbf_hours_avg: Optional[float]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ---------- Inventory ----------

class InventorySummary(BaseModel):
    total_dispatched: int
    total_dispensed: int
    total_remaining_stock: int
    avg_stock_age_days: float
    total_inbound_value: float
    total_outbound_value: float

    class Config:
        from_attributes = True


class PerInventoryItem(BaseModel):
    product_id: int
    product_name: Optional[str]
    dispatched_quantity: int
    dispensed_material_qty: int
    remaining_stock_qty: int
    date: Optional[date]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


# ---------- Production ----------

class ProductionSummary(BaseModel):
    planned_batches: int
    completed_batches: int
    cancelled_batches: int
    avg_cycle_time_hr: float
    completion_rate_percent: float
    cancellation_rate_percent: float

    class Config:
        from_attributes = True


# ---------- QC & QA ----------

class QCSummary(BaseModel):
    total_tests: int
    completed_tests: int
    failed_tests: int
    avg_turnaround_time_hr: float
    avg_retest_rate_percent: float
    completion_rate_percent: float

    class Config:
        from_attributes = True


class QASummary(BaseModel):
    qa_completion_rate_percent: float
    incident_resolution_rate_percent: float
    avg_capa_closure_rate_percent: float
    avg_supplier_quality_percent: float

    class Config:
        from_attributes = True



# -------- ML REQUEST POINTS ---------

# Request model: Accepts a list of feature vectors
class PredictRequest(BaseModel):
    features: list  # [[f1,f2,...], [f1,f2,...], ...] must match metadata.feature_columns order

class PredictResponse(BaseModel):
    predictions: list