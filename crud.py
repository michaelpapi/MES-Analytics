from sqlalchemy import func, and_
from datetime import date
from typing import Optional, List
import models
from sqlalchemy.orm import Session, aliased
from sqlalchemy import case, func

from utils import filter_by_date_or_timestamp

# -------- Generic Helper --------
def get_latest_facts(db: Session, fact_model, entity_field: str, start: Optional[date] = None, end: Optional[date] = None):
    """
    Get the latest fact record per entity (equipment, batch, item, etc.).
    Respects date range filters.
    """
    # Step 1: Latest date per entity
    latest_subq = (
        db.query(
            getattr(fact_model, entity_field).label("entity_id"),
            func.max(fact_model.date).label("latest_date")
        )
        .group_by(getattr(fact_model, entity_field))
        .subquery()
    )

    # Step 2: Join back to the fact model to get the latest records
    q = (
        db.query(fact_model)
        .join(
            latest_subq,
            and_(
                getattr(fact_model, entity_field) == latest_subq.c.entity_id,
                fact_model.date == latest_subq.c.latest_date
            )
        )
    )

    # Step 3: Apply filters
    if start and end:
        q = q.filter(fact_model.date.between(start, end))
    elif start:
        q = q.filter(fact_model.date >= start)
    elif end:
        q = q.filter(fact_model.date <= end)

    return q



# -------- Equipment Analytics --------
def get_equipment_analytics(db: Session, start: Optional[date] = None, end: Optional[date] = None):
    facts = get_latest_facts(db, models.EquipmentFact, "equipment_id", start, end)

    total_equipment = db.query(func.count(models.Equipment.id)).scalar() or 0
    live = facts.filter(models.EquipmentFact.status == "live").count()
    idle = facts.filter(models.EquipmentFact.status == "idle").count()
    out_of_service = facts.filter(models.EquipmentFact.status == "out_of_service").count()

    mean_downtime = facts.with_entities(func.avg(models.EquipmentFact.downtime_hours)).scalar() or 0
    preventive = facts.filter(models.EquipmentFact.maintenance_type == "preventive").count()
    corrective = facts.filter(models.EquipmentFact.maintenance_type == "corrective").count()

    return {
        "total_equipment": total_equipment,
        "live_count": live,
        "idle_count": idle,
        "out_of_service_count": out_of_service,
        "mean_downtime_hours": round(mean_downtime, 2),
        "preventive_count": preventive,
        "corrective_count": corrective,
    }

def get_per_equipment_list(db: Session, start: Optional[date] = None, end: Optional[date] = None, limit: int = 200) -> List[dict]:
    """
    Return per-equipment aggregated KPIs and latest status (joins dim_equipment for names).
    Uses latest-date subquery to find latest status per equipment (respecting filters).
    """
    # latest fact date per equipment (within the range if provided)
    latest_q = db.query(
        models.EquipmentFact.equipment_id.label("equipment_id"),
        func.max(models.EquipmentFact.date).label("max_date")
    )
    latest_q = filter_by_date_or_timestamp(latest_q, models.EquipmentFact,  start, end)
    latest_q = latest_q.group_by(models.EquipmentFact.equipment_id).subquery()

    EF_alias = aliased(models.EquipmentFact)

    # base join: dim_equipment joined to the latest fact alias and all facts for aggregation
    q = (
        db.query(
            models.Equipment.id.label("equipment_id"),
            models.Equipment.equipment_name,
            models.Equipment.equipment_type,
            models.Equipment.location,
            models.Equipment.manufacturer,
            EF_alias.status.label("latest_status"),
            EF_alias.date.label("latest_date"),
            func.coalesce(func.sum(models.EquipmentFact.downtime_hours), 0).label("downtime_sum"),
            func.sum(
                    case(
                        (models.EquipmentFact.maintenance_type == "preventive", 1),
                        else_=0
                    )
                ).label("preventive_count"),
            func.sum(
                    case(
                        (models.EquipmentFact.maintenance_type == "corrective", 1),
                        else_=0
                    )
                ).label("corrective_count"),
            func.avg(models.EquipmentFact.mtbf_hours).label("mtbf_avg"),
            func.max(models.EquipmentFact.created_at).label("created_at"),
            func.max(models.EquipmentFact.updated_at).label("updated_at"),
        )
        .outerjoin(latest_q, models.Equipment.id == latest_q.c.equipment_id)
        .outerjoin(EF_alias, and_(EF_alias.equipment_id == latest_q.c.equipment_id, EF_alias.date == latest_q.c.max_date))
        .outerjoin(models.EquipmentFact, models.Equipment.id == models.EquipmentFact.equipment_id)
        .group_by(
            models.Equipment.id,
            models.Equipment.equipment_name,
            models.Equipment.equipment_type,
            models.Equipment.location,
            models.Equipment.manufacturer,
            EF_alias.status,
            EF_alias.date
        )
        .order_by(models.Equipment.id)
        .limit(limit)
    )
    rows = q.all()

    # For DB compatibility, compute filtered aggregates per equipment reliably using the helper.
    results = []
    for r in rows:
        equipment_id = r.equipment_id
        facts_q = db.query(models.EquipmentFact).filter(models.EquipmentFact.equipment_id == equipment_id)
        facts_q = filter_by_date_or_timestamp(facts_q, models.EquipmentFact, start, end)

        downtime_sum = facts_q.with_entities(func.coalesce(func.sum(models.EquipmentFact.downtime_hours), 0)).scalar() or 0
        preventive_count = facts_q.filter(models.EquipmentFact.maintenance_type == "preventive").count()
        corrective_count = facts_q.filter(models.EquipmentFact.maintenance_type == "corrective").count()
        mtbf_avg = facts_q.with_entities(func.avg(models.EquipmentFact.mtbf_hours)).scalar()

        results.append({
            "equipment_id": equipment_id,
            "equipment_name": r.equipment_name,
            "equipment_type": r.equipment_type,
            "location": r.location,
            "manufacturer": r.manufacturer,
            "latest_status": r.latest_status,
            "latest_date": r.latest_date.isoformat() if r.latest_date else None,
            "downtime_hours_in_range": float(round(downtime_sum or 0.0, 2)),
            "preventive_count": int(preventive_count),
            "corrective_count": int(corrective_count),
            "mtbf_hours_avg": float(round(mtbf_avg, 2)) if mtbf_avg else None,
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        })

    return results
    


# -------- Production Analytics --------
def get_production_analytics(db: Session, start: Optional[date] = None, end: Optional[date] = None) -> dict:
    fact = get_latest_facts(db, models.ProductionFact, "batch_id", start, end)

    planned = fact.filter(models.ProductionFact.planned_batches).count()
    completed = fact.filter(models.ProductionFact.completed_batches).count()
    cancelled = fact.filter(models.ProductionFact.cancelled_batches).count()

    total_batches = planned + completed + cancelled
    completion_rate = (completed / total_batches * 100) if total_batches else 0
    cancellation_rate = (cancelled / total_batches * 100) if total_batches else 0

    avg_cycle = fact.with_entities(func.avg(models.ProductionFact.avg_cycle_time_hr)).scalar() or 0.0

    return {
        "total_batches": int(total_batches),
        "planned_batches": int(planned),
        "completed_batches": int(completed),
        "cancelled_batches": int(cancelled),
        "avg_cycle_time_hr": float(round(avg_cycle, 2)),
        "completion_rate_percent": float(round(completion_rate, 2)),
        "cancellation_rate_percent": float(round(cancellation_rate, 2)),
    }


# -------- Inventory Analytics --------
def get_inventory_analytics(db: Session, start: Optional[date] = None, end: Optional[date] = None):
    facts = get_latest_facts(db, models.InventoryFact, "product_id", start, end)

    dispatched = facts.with_entities(func.sum(models.InventoryFact.dispatched_quantity)).scalar() or 0
    dispensed = facts.with_entities(func.sum(models.InventoryFact.dispensed_material_qty)).scalar() or 0
    remaining = facts.with_entities(func.sum(models.InventoryFact.remaining_stock_qty)).scalar() or 0
    avg_age = facts.with_entities(func.avg(models.InventoryFact.stock_age_days)).scalar() or 0

    return {
        "total_dispatched": dispatched,
        "total_dispensed": dispensed,
        "total_remaining_stock": remaining,
        "avg_stock_age_days": round(avg_age, 2),
    }



def get_inventory_by_product(db: Session, start: Optional[date] = None, end: Optional[date] = None) -> List[dict]:
    q = db.query(models.InventoryFact, models.Product).join(models.Product, models.InventoryFact.product_id == models.Product.id)
    q = filter_by_date_or_timestamp(q, models.InventoryFact, start, end)
    q = q.order_by(models.InventoryFact.product_id, models.InventoryFact.date.desc())

    results = []
    for fact, product in q.all():
        results.append({
            "product_id": product.id,
            "product_name": product.product_name,
            "dispatched_quantity": int(fact.dispatched_quantity or 0),
            "dispensed_material_qty": int(fact.dispensed_material_qty or 0),
            "remaining_stock_qty": int(fact.remaining_stock_qty or 0),
            "date": fact.date.isoformat() if fact.date else None,
            "created_at": fact.created_at.isoformat() if getattr(fact, "created_at", None) else None,
            "updated_at": fact.updated_at.isoformat() if getattr(fact, "updated_at", None) else None,
        })
    return results


# -------- Quality Control Analytics --------
def get_qc_analytics(db: Session, start: Optional[date] = None, end: Optional[date] = None):
    facts = get_latest_facts(db, models.QCFact, "test_id", start, end)

    total_tests = facts.count()
    completed = facts.filter(models.QCFact.test_status == "completed").count()
    failed = facts.filter(models.QCFact.test_status == "failed").count()
    avg_turnaround = facts.with_entities(func.avg(models.QCFact.turnaround_time_hr)).scalar() or 0

    return {
        "total_tests": total_tests,
        "completed_tests": completed,
        "failed_tests": failed,
        "avg_turnaround_time_hr": round(avg_turnaround, 2),
    }


# -------- Quality Assurance Analytics --------
def get_qa_analytics(db: Session, start: Optional[date] = None, end: Optional[date] = None):
    facts = get_latest_facts(db, models.QAFact, "review_id", start, end)

    total_reviews = facts.with_entities(func.coalesce(func.sum(models.QAFact.total_reviews), 0)).scalar() or 0
    completed_reviews = facts.with_entities(func.coalesce(func.sum(models.QAFact.completed_reviews), 0)).scalar() or 0
    incident_logged = facts.with_entities(func.coalesce(func.sum(models.QAFact.incident_logged), 0)).scalar() or 0
    incident_resolved = facts.with_entities(func.coalesce(func.sum(models.QAFact.incident_resolved), 0)).scalar() or 0
    avg_capa = facts.with_entities(func.avg(models.QAFact.capa_closure_rate_percent)).scalar() or 0.0
    avg_supplier_quality = facts.with_entities(func.avg(models.QAFact.supplier_quality_percent)).scalar() or 0.0

    qa_completion_rate = (completed_reviews / total_reviews * 100) if total_reviews else 0.0
    incident_resolution_rate = (incident_resolved / incident_logged * 100) if incident_logged else 0.0

    return {
        "qa_completion_rate_percent": float(round(qa_completion_rate, 2)),
        "incident_resolution_rate_percent": float(round(incident_resolution_rate, 2)),
        "avg_capa_closure_rate_percent": float(round(avg_capa, 2)),
        "avg_supplier_quality_percent": float(round(avg_supplier_quality, 2)),
    }