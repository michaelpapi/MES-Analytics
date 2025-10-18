from fastapi import FastAPI, Depends, HTTPException, Query, status
from contextlib import asynccontextmanager


from database import engine, SessionLocal, Base
from router import analytics_router, predict_router, retrain_api
from scheduler import start_scheduler, stop_scheduler



@asynccontextmanager
async def lifespan(app: FastAPI):
    """Ensure database tables are created on startup."""
    Base.metadata.create_all(bind=engine)
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(title="MES Analytics API",description="API for manufacturing analytics and operational KPIs",
    version="1.0.0", lifespan=lifespan)



# Register routers
app.include_router(analytics_router.router)
app.include_router(predict_router.router)
app.include_router(retrain_api.router)


@app.get("/")
def root():
    return {"message": "Welcome to MES Analytics API"}


