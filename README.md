# 🏭 MES Analytics and Predictive Maintenance Platform

A **Modular Manufacturing Execution System (MES) Analytics and Predictive Maintenance Platform** built with **FastAPI**, **Streamlit**, and **scikit-learn**.  
The system integrates data warehousing, API orchestration, model lifecycle automation, and visualization to deliver actionable insights for production, equipment, inventory, and quality operations.

---

## 🚀 Overview

This project is designed to serve as a **centralized analytics and prediction system** for manufacturing environments.  
It ingests equipment and production data, performs machine learning–based predictions, and provides dashboards for monitoring operations and decision-making.

### 🔧 Core Features

- **Automated ETL + Analytics**
  - Periodically fetches and updates data from MES replicas or APIs
  - Aggregates data into analytics tables and KPIs

- **Machine Learning Models**
  - Predict **equipment downtime**, **mean time between failures (MTBF)**, and **recalibration needs**
  - Exported in both `.joblib` and `.onnx` formats for portability

- **Model Lifecycle Automation**
  - Scheduler triggers model retraining every 4 weeks
  - Metadata tracking ensures stale models are automatically refreshed

- **FastAPI Backend**
  - Serves prediction and analytics endpoints
  - Hosts automated retraining jobs
  - Central API layer for dashboard and integrations

- **Streamlit Dashboard**
  - Real-time visualization of production KPIs and model outputs
  - Interactive date filters and metric views for each analytics domain

---

## 🧩 System Architecture
    ┌──────────────────────┐
    │  Manufacturing Data  │
    │ (Replica DB / APIs)  │
    └─────────┬────────────┘
              │
      ETL + Transformations
              │
              ▼
    ┌──────────────────────┐
    │   Analytics Database │
    └─────────┬────────────┘
              │
      ┌───────┴────────┐
      │ FastAPI Backend │
      │  /analytics     │
      │  /predict       │
      │  /retrain       │
      │  Scheduler      │
      └───────┬─────────┘
              │
      ┌───────┴────────┐
      │ Streamlit UI    │
      │ Dashboards, KPIs│
      └─────────────────┘


---

## 🧠 Machine Learning Models

| Model | Type | Target | Purpose |
|--------|------|---------|----------|
| **Downtime** | Regression | `downtime_hours` | Predict total downtime hours for equipment |
| **MTBF** | Regression | `mtbf_hours` | Predict mean time between failures |
| **Recalibration** | Classification | `needs_recalibration` | Predict if equipment requires recalibration soon |

Each model:
- Uses time-based train/test split
- Includes lag and rolling-window statistical features
- Is trained with `RandomForestRegressor` or `RandomForestClassifier`
- Saves both model weights and metadata:
  - RMSE / MAE / F1 scores
  - Training time
  - Feature columns
  - Data window used

Example export:
models/
├── downtime/
│ ├── rf_downtime.joblib
│ ├── rf_downtime.onnx
│ └── metadata_downtime.json
├── mtbf/
│ ├── rf_mtbf.joblib
│ ├── rf_mtbf.onnx
│ └── metadata_mtbf.json
└── recalibration/
├── rf_recalibration.joblib
├── rf_recalibration.onnx
└── metadata_recalibration.json



---

## ⚙️ Scheduler and Automation

### 🕒 Retraining Jobs
The platform includes an automated retraining scheduler implemented via **APScheduler**.

- **Interval:** Every 4 weeks
- **Condition:** If model metadata is missing or older than 4 weeks
- **Tasks:** Re-trains the model, evaluates metrics, updates metadata, and saves the new `.joblib` + `.onnx`

Example (`scheduler.py`):
```python
scheduler.add_job(retrain_downtime_job, "interval", weeks=4)
scheduler.add_job(retrain_mtbf_job, "interval", weeks=4)
scheduler.add_job(retrain_recalibration_job, "interval", weeks=4)
```
Retraining can also be triggered manually via the /retrain API endpoint.

## 🌐 FastAPI Backend
### Endpoints
Endpoint	Method	Description
/analytics	GET	Returns summarized KPIs for production, equipment, inventory, QC, and QA
/predict/downtime	POST	Predicts downtime hours for a given equipment dataset
/predict/mtbf	POST	Predicts mean time between failures
/predict/recalibration	POST	Predicts whether an equipment needs recalibration
/retrain/{model_name}	POST	Manually retrains a specific model

Lifespan Context:
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    start_scheduler()
    yield
    stop_scheduler()
```
Ensures:

Database tables are created on startup

Retraining jobs are launched automatically

Scheduler is gracefully stopped on shutdown

## 📊 Streamlit Dashboard

The dashboard serves as the visual analytics interface.

### Features

- Displays real-time KPIs for:
- Equipment utilization
- Production performance
- Inventory movement
- Quality control & assurance
- Allows date range filtering and multi-metric comparison
- Fetches live data from FastAPI endpoints
- Built with Plotly and Streamlit native components

Example usage:
```python 
data = safe_get(f"{API_BASE}/production")
st.metric("Planned", data["planned"])
st.metric("Completed", data["completed"])

```

## ⚙️ Setup Instructions
### 1️⃣ Clone Repository
```python
git clone https://github.com/yourusername/mes-analytics-platform.git
cd mes-analytics-platform
```

### 2️⃣ Create Virtual Environment
```python
python -m venv venv
source venv/bin/activate   # on macOS/Linux
venv\Scripts\activate      # on Windows
```

### 3️⃣ Install Dependencies
``` python
pip install -r requirements.txt
```

### 4️⃣ Set Environment Variables

Create a .env file in the project root:
``` python
DATABASE_URL=postgresql+psycopg2://user:password@localhost:5432/mes_analytics
MODEL_DIR=models
```

### 5️⃣ Initialize Database
``` python
alembic upgrade head
```

### 6️⃣ Run the FastAPI Backend
```python
uvicorn backend.main:app --reload
```

### 7️⃣ Launch the Streamlit Dashboard
``` python
streamlit run dashboard/app.py
```

## 🧮 Tech Stack
Layer	Technology
Backend	FastAPI
Frontend	Streamlit
ML Frameworks	Scikit-learn, ONNX, Joblib
Scheduling	APScheduler
Database	PostgreSQL (SQLAlchemy ORM)
Visualization	Plotly, Streamlit Components

## 📜 License

MIT License © 2025 Michael Chijioke

## 👥 Authors

Michael Chijoke — Data Engineer & ML Developer
Built for predictive manufacturing insights and operational intelligence.
