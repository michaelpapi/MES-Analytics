# we are going to create  astar schema type of Database, with one fact table per module
# and dimension tables that describe entities 
from sqlalchemy import Column, Integer, String, Date, ForeignKey, Boolean, Enum, Float, DateTime, func
from sqlalchemy.orm import relationship
from database import Base

#----- DIMENSION TABLES -----


class Supplier(Base):
    __tablename__ = "dim_supplier"

    id = Column(Integer, primary_key=True, autoincrement=True)
    supplier_name = Column(String(100))
    supplier_category = Column(String(50))
    country = Column(String(50))


    # relationships
    products = relationship("Product", back_populates="supplier", cascade="all, delete-orphan")
    qa_facts = relationship("QAFact", back_populates="supplier")



class Equipment(Base):
    __tablename__ = "dim_equipment"

    id = Column(Integer, primary_key=True, autoincrement=True)
    equipment_name = Column(String(100), nullable=False)
    equipment_type = Column(String(50))
    location = Column(String(100))
    manufacturer = Column(String(100))
    install_date = Column(Date)

    # relationships
    equipment_facts = relationship("EquipmentFact", back_populates="equipment")



class Product(Base):
    __tablename__ = "dim_product"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_name = Column(String(100), nullable=False)
    product_type = Column(Enum("raw_material", "finished_good", name="product_type_enum"), nullable=False)
    unit = Column(String(20))
    supplier_id = Column(Integer, ForeignKey("dim_supplier.id"))

    # relationships
    supplier = relationship("Supplier", back_populates="products")
    batches = relationship("Batch", back_populates="product", cascade="all, delete-orphan")
    inventory_facts = relationship("InventoryFact", back_populates="product")



class Batch(Base):
    __tablename__ = "dim_batch"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("dim_product.id"))
    start_date = Column(Date)
    end_date = Column(Date)

    # relationships
    product = relationship("Product", back_populates="batches")
    production_facts = relationship("ProductionFact", back_populates="batch")


class Time(Base):
    __tablename__ = "dim_time"

    date = Column(Date, primary_key=True)
    day = Column(Integer)
    week = Column(Integer)
    month = Column(Integer)
    quarter = Column(Integer)
    year = Column(Integer)


class EquipmentFact(Base):
    __tablename__ = "equipment_fact"

    id = Column(Integer, primary_key=True, autoincrement=True)
    equipment_id = Column(Integer, ForeignKey("dim_equipment.id"), nullable=False)
    date = Column(Date, nullable=False)
    status = Column(Enum("live", "idle", "out_of_service", name="equipment_status_enum"))
    downtime_hours = Column(Float)
    maintenance_type = Column(Enum("preventive", "corrective", "calibration", name="maintenance_type_enum"))
    repair_start_time = Column(DateTime)
    repair_end_time = Column(DateTime)
    recalibration_due = Column(Boolean, default=False)
    recalibration_done = Column(Boolean, default=False)
    mtbf_hours = Column(Float)
    spare_parts_requested = Column(Integer)
    spare_parts_used = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


    # relationship to dimension
    equipment = relationship("Equipment", back_populates="equipment_facts")


class InventoryFact(Base):
    __tablename__ = "inventory_fact"

    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey("dim_product.id"), nullable=False)
    date = Column(Date, nullable=False)
    dispatched_quantity = Column(Integer)
    dispensed_material_qty = Column(Integer)
    remaining_stock_qty = Column(Integer)
    inbound_value = Column(Float)
    outbound_value = Column(Float)
    stock_age_days = Column(Integer)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # relationshuip 
    product = relationship("Product", back_populates="inventory_facts")


class ProductionFact(Base):
    __tablename__ = "production_fact"

    id = Column(Integer, primary_key=True, autoincrement=True)
    batch_id = Column(Integer, ForeignKey("dim_batch.id"), nullable=False)
    date = Column(Date, nullable=False)
    planned_batches = Column(Integer)
    completed_batches = Column(Integer)
    cancelled_batches = Column(Integer)
    in_progress_batches = Column(Integer)
    avg_task_duration_min = Column(Float)
    allocated_time_min = Column(Float)
    avg_cycle_time_hr = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


    # relationship
    batch = relationship("Batch", back_populates="production_facts")



class QCFact(Base):
    __tablename__ = "qc_fact"

    id = Column(Integer, primary_key=True, autoincrement=True)
    test_id = Column(String(50))
    test_type = Column(Enum("raw", "in_process", "finished", name="test_type_enum"))
    date = Column(Date, nullable=False)
    priority = Column(Enum("high", "medium", "low", name="priority_enum"))
    sampling_status = Column(Enum("completed", "pending", name="sampling_status_enum"))
    test_status = Column(Enum("in_progress", "completed", "failed", name="test_status_enum"))
    turnaround_time_hr = Column(Float)
    retest_required = Column(Boolean, default=False)
    re_test_rate_percent = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class QAFact(Base):
    __tablename__ = "qa_fact"

    id = Column(Integer, primary_key=True, autoincrement=True)
    review_id = Column(String(50))
    date = Column(Date, nullable=False)
    review_type = Column(Enum("rm", "fp", name="review_type_enum"))
    completed_reviews = Column(Integer)
    total_reviews = Column(Integer)
    incident_logged = Column(Integer)
    incident_resolved = Column(Integer)
    unplanned_deviations = Column(Integer)
    planned_deviations = Column(Integer)
    severity_level = Column(Enum("low", "medium", "high", "critical", name="severity_level_enum"))
    capa_closure_rate_percent = Column(Float)
    supplier_id = Column(Integer, ForeignKey("dim_supplier.id"))
    supplier_quality_percent = Column(Float)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # relationship
    supplier = relationship("Supplier", back_populates="qa_facts")