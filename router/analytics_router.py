from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import date
from typing import Optional
import models


import crud
from database import get_db

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get("/latest-dates")
def get_latest_dates(db: Session = Depends(get_db)):
    """
    Return the latest available date for each fact table.
    Useful for initializing date filters in analytics dashboards.
    """
    equipment_date = db.query(func.max(models.EquipmentFact.date)).scalar()
    inventory_date = db.query(func.max(models.InventoryFact.date)).scalar()
    production_date = db.query(func.max(models.ProductionFact.date)).scalar()
    qc_date = db.query(func.max(models.QCFact.date)).scalar()
    qa_date = db.query(func.max(models.QAFact.date)).scalar()

    return {
        "equipment_latest_date": equipment_date,
        "inventory_latest_date": inventory_date,
        "production_latest_date": production_date,
        "qc_latest_date": qc_date,
        "qa_latest_date": qa_date,
    }

#  getting the equipment analytics side
@router.get("/equipment")
def equipment_analytics(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    db: Session = Depends(get_db)
):
    try:
        return crud.get_equipment_analytics(db, start, end)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    


# getting a list of equipment and their details
@router.get("/equipment/list")
def equipment_list(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    db: Session = Depends(get_db)
):
    return crud.get_per_equipment_list(db, start, end)


# getting inventory analytics 
@router.get("/inventory")
def inventory_analytics(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    db: Session = Depends(get_db),
):
    return crud.get_inventory_analytics(db, start, end)


@router.get("/inventory/list")
def inventory_list(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    db: Session = Depends(get_db)
):
    return crud.get_inventory_by_product(db, start, end)


@router.get("/production")
def production_analytics(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    db: Session = Depends(get_db)
):
    return crud.get_production_analytics(db, start, end)


@router.get("/qc")
def qc_anaytics(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    db: Session = Depends(get_db)
):
    return crud.get_qc_analytics(db, start, end)



@router.get("/qa")
def qa_analytics(
    start: Optional[date] = Query(None),
    end: Optional[date] = Query(None),
    db: Session = Depends(get_db)
):
    return crud.get_qa_analytics(db, start, end)

