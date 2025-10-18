import pandas as pd
import numpy as np
from faker import Faker
from datetime import datetime, timedelta
import random

fake = Faker()

# Utility to generate random date range
def random_date(start, end):
    return start + timedelta(days=random.randint(0, (end - start).days))

# Date range for 6 months of data
start_date = datetime.now() - timedelta(days=720)
end_date = datetime.now()

# ---------------- DIMENSION TABLES ---------------- #

# Suppliers
suppliers = pd.DataFrame({
    "id": range(1, 26),
    "supplier_name": [fake.company() for _ in range(25)],
    "supplier_category": [random.choice(["Local", "International"]) for _ in range(25)],
    "country": [fake.country() for _ in range(25)]
})
suppliers.to_csv("dim_supplier.csv", index=False)

# Equipment
equipment = pd.DataFrame({
    "id": range(1, 101),
    "equipment_name": [f"Machine_{i}" for i in range(1, 101)],
    "equipment_type": [random.choice([...]) for _ in range(100)],
    #"equipment_type": [random.choice(["CNC", "Lathe", "Milling", "Compressor", "Compounding", "Extracting", "Weighing", "Sterilizing"]) for _ in range(30)],
    "location": [fake.city() for _ in range(100)],
    "manufacturer": [fake.company() for _ in range(100)],
    "install_date": [fake.date_between(start_date="-5y", end_date="today") for _ in range(100)]
})
equipment.to_csv("dim_equipment.csv", index=False)

# Products
products = pd.DataFrame({
    "id": range(1, 101),
    "product_name": [f"Product_{i}" for i in range(1, 101)],
    "product_type": [random.choice(["raw_material", "finished_good"]) for _ in range(100)],
    "unit": [random.choice(["kg", "litre", "pcs"]) for _ in range(100)],
    "supplier_id": [random.choice(suppliers["id"]) for _ in range(100)]
})
products.to_csv("dim_product.csv", index=False)

# Batches
batches = pd.DataFrame({
    "id": range(1, 101),
    "product_id": [random.choice(products["id"]) for _ in range(100)],
    "start_date": [fake.date_between(start_date="-6m", end_date="-1m") for _ in range(100)],
    "end_date": [fake.date_between(start_date="-1m", end_date="today") for _ in range(100)]
})
batches.to_csv("dim_batch.csv", index=False)

# Time dimension
date_range = pd.date_range(start=start_date.date(), end=end_date.date(), freq="D")
time_dim = pd.DataFrame({
    "date": date_range,
    "day": [d.day for d in date_range],
    "week": [d.isocalendar().week for d in date_range],
    "month": [d.month for d in date_range],
    "quarter": [((d.month - 1)//3 + 1) for d in date_range],
    "year": [d.year for d in date_range],
})
time_dim.to_csv("dim_time.csv", index=False)

# ---------------- FACT TABLES ---------------- #

# Equipment Fact
equipment_fact = pd.DataFrame({
    "id": range(1, 651),
    "equipment_id": [random.choice(equipment["id"]) for _ in range(650)],
    "date": [random.choice(time_dim["date"]) for _ in range(650)],
    "status": [random.choice(["live", "idle", "out_of_service"]) for _ in range(650)],
    "downtime_hours": [round(random.uniform(0, 8), 2) for _ in range(650)],
    "maintenance_type": [random.choice(["preventive", "corrective", "calibration"]) for _ in range(650)],
    "repair_start_time": [fake.date_time_this_year() for _ in range(650)],
    "repair_end_time": [fake.date_time_this_year() for _ in range(650)],
    "recalibration_due": [random.choice([True, False]) for _ in range(650)],
    "recalibration_done": [random.choice([True, False]) for _ in range(650)],
    "mtbf_hours": [round(random.uniform(50, 500), 1) for _ in range(650)],
    "spare_parts_requested": [random.randint(0, 5) for _ in range(650)],
    "spare_parts_used": [random.randint(0, 5) for _ in range(650)],
})
equipment_fact.to_csv("equipment_fact.csv", index=False)

# Inventory Fact
inventory_fact = pd.DataFrame({
    "id": range(1, 451),
    "product_id": [random.choice(products["id"]) for _ in range(450)],
    "date": [random.choice(time_dim["date"]) for _ in range(450)],
    "dispatched_quantity": [random.randint(0, 200) for _ in range(450)],
    "dispensed_material_qty": [random.randint(0, 200) for _ in range(450)],
    "remaining_stock_qty": [random.randint(50, 500) for _ in range(450)],
    "inbound_value": [round(random.uniform(1000, 10000), 2) for _ in range(450)],
    "outbound_value": [round(random.uniform(1000, 10000), 2) for _ in range(450)],
    "stock_age_days": [random.randint(1, 365) for _ in range(450)],
})
inventory_fact.to_csv("inventory_fact.csv", index=False)

# Production Fact
production_fact = pd.DataFrame({
    "id": range(1, 451),
    "batch_id": [random.choice(batches["id"]) for _ in range(450)],
    "date": [random.choice(time_dim["date"]) for _ in range(450)],
    "planned_batches": [random.randint(1, 10) for _ in range(450)],
    "completed_batches": [random.randint(0, 10) for _ in range(450)],
    "cancelled_batches": [random.randint(0, 3) for _ in range(450)],
    "in_progress_batches": [random.randint(0, 5) for _ in range(450)],
    "avg_task_duration_min": [round(random.uniform(10, 120), 2) for _ in range(450)],
    "allocated_time_min": [round(random.uniform(60, 300), 2) for _ in range(450)],
    "avg_cycle_time_hr": [round(random.uniform(1, 8), 2) for _ in range(450)],
})
production_fact.to_csv("production_fact.csv", index=False)

# QC Fact
qc_fact = pd.DataFrame({
    "id": range(1, 366),
    "test_id": [f"QC_{i}" for i in range(1, 366)],
    "test_type": [random.choice(["raw", "in_process", "finished"]) for _ in range(365)],
    "date": [random.choice(time_dim["date"]) for _ in range(365)],
    "priority": [random.choice(["high", "medium", "low"]) for _ in range(365)],
    "sampling_status": [random.choice(["completed", "pending"]) for _ in range(365)],
    "test_status": [random.choice(["in_progress", "completed", "failed"]) for _ in range(365)],
    "turnaround_time_hr": [round(random.uniform(1, 48), 2) for _ in range(365)],
    "retest_required": [random.choice([True, False]) for _ in range(365)],
    "re_test_rate_percent": [round(random.uniform(0, 10), 2) for _ in range(365)],
})
qc_fact.to_csv("qc_fact.csv", index=False)

# QA Fact
qa_fact = pd.DataFrame({
    "id": range(1, 366),
    "review_id": [f"QA_{i}" for i in range(1, 366)],
    "date": [random.choice(time_dim["date"]) for _ in range(365)],
    "review_type": [random.choice(["rm", "fp"]) for _ in range(365)],
    "completed_reviews": [random.randint(10, 100) for _ in range(365)],
    "total_reviews": [random.randint(50, 120) for _ in range(365)],
    "incident_logged": [random.randint(0, 5) for _ in range(365)],
    "incident_resolved": [random.randint(0, 5) for _ in range(365)],
    "unplanned_deviations": [random.randint(0, 3) for _ in range(365)],
    "planned_deviations": [random.randint(0, 3) for _ in range(365)],
    "severity_level": [random.choice(["low", "medium", "high", "critical"]) for _ in range(365)],
    "capa_closure_rate_percent": [round(random.uniform(50, 100), 2) for _ in range(365)],
    "supplier_id": [random.choice(suppliers["id"]) for _ in range(365)],
    "supplier_quality_percent": [round(random.uniform(70, 100), 2) for _ in range(365)],
})
qa_fact.to_csv("qa_fact.csv", index=False)

print("✅ All dummy CSVs successfully generated!")
