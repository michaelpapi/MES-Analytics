import pandas as pd
from sqlalchemy import create_engine

# Path to your SQLite DB
engine = create_engine("sqlite:///mes_data.db")

# List of table and CSV mappings
tables = {
    "dim_supplier": "dim_supplier.csv",
    "dim_equipment": "dim_equipment.csv",
    "dim_product": "dim_product.csv",
    "dim_batch": "dim_batch.csv",
    "dim_time": "dim_time.csv",
    "equipment_fact": "equipment_fact.csv",
    "inventory_fact": "inventory_fact.csv",
    "production_fact": "production_fact.csv",
    "qc_fact": "qc_fact.csv",
    "qa_fact": "qa_fact.csv",
}

for table, csv_file in tables.items():
    df = pd.read_csv(csv_file)
    df.to_sql(table, engine, if_exists="append", index=False)
    print(f"✅ {table} loaded to database ({len(df)} rows).")

print("\n🎯 All CSVs successfully loaded into SQLite database!")
