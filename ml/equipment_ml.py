import os
import json
import joblib
import numpy as np
import pandas as pd
from datetime import datetime


from sklearn.utils import resample
from sklearn.model_selection import RandomizedSearchCV
from sklearn.ensemble import RandomForestRegressor, RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import root_mean_squared_error, mean_absolute_error, accuracy_score, f1_score

from skl2onnx import convert_sklearn
from skl2onnx.common.data_types import FloatTensorType

from database import SessionLocal
from ml.feature_utils import load_equipment_facts_as_df, create_lag_and_rolling_features, build_training_dataframe, make_recal_features



def update_metadata_timestamp(meta):
    META_PATH = "models/downtime/metadata_downtime.json"

    meta["last_trained_at"] = datetime.now().isoformat()
    with open(META_PATH, "w") as f:
        json.dump(meta, f, indent=2)




def train_export_downtime_model(output_dir="models/downtime", start=None, end=None):

    os.makedirs(output_dir, exist_ok=True)
    db = SessionLocal()
    try:
        # 1) loading the data
        df = load_equipment_facts_as_df(db, start, end)
        if df.empty:
            raise SystemExit("No equipment facts found for the given date range.")
        
        # 2) Feature engineering the data
        df_feat = create_lag_and_rolling_features(df)
        df_train = build_training_dataframe(df_feat, target_col="downtime_hours")

        # 3) choose feature columns 
        feature_cols = [
            "downtime_hours_lag_1", "downtime_hours_lag_2", "downtime_hours_lag_3",
            "downtime_hours_roll_mean_3", "mtbf_hours_lag_1", "mtbf_hours_roll_mean_3",
            "spare_parts_requested", "spare_parts_used",
            "day_of_week", "month",
            "status_live", "status_idle", "status_out_of_service",
            "is_maintenance_corrective", "is_maintenance_preventive"
        ]
        # keeping only columns present
        feature_cols = [c for c in feature_cols if c in df_train.columns]

        # dropping any rows with missing features
        df_train[feature_cols] = df_train[feature_cols].fillna(0)

        # 4) time-based split: use date
        cutoff = df_train["date"].quantile(0.8)
        train = df_train[df_train["date"] <= cutoff]
        test = df_train[df_train["date"] > cutoff]

        X_train = train[feature_cols].astype(float)
        y_train = train["target_next"].astype(float)
        X_test = test[feature_cols].astype(float)
        y_test = test["target_next"].astype(float)


        if X_train.empty:
            raise SystemExit("No training rows after processing - adjust lags/window or date range")
        

        param_dist = {
            "rf__n_estimators": [200, 300, 400, 500],
            "rf__max_depth": [None, 5, 10, 15, 20],
            "rf__min_samples_split": [2, 5, 10],
            "rf__min_samples_leaf": [1, 2, 4],
            "rf__max_features": ["sqrt", "log2"],
            "rf__bootstrap": [True, False],
        }


        # 5) Build a pipeline: scaler + model 
        pipeline = Pipeline([
            ("scaler", StandardScaler()),
            ("rf", RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=-1))
        ])

        rf_random = RandomizedSearchCV(
            estimator=pipeline,
            param_distributions=param_dist,
            n_iter=25,                # Try 25 random combos
            cv=3,                     # 3-fold cross-validation
            verbose=1,
            random_state=42,
            n_jobs=-1
        )

        rf_random.fit(X_train, y_train)

        rf_model = rf_random.best_estimator_
        print("Best parameters found:", rf_random.best_params_)

        # 6) Evaluate
        preds = rf_model.predict(X_test)
        rmse = root_mean_squared_error(y_test, preds)
        mae = mean_absolute_error(y_test, preds)
        print (f" Test RMSE: {rmse:.4f}, MAE: {mae:.4f}")


        # 7) persist sklearn pipeline via joblib and export to ONNX
        joblib.dump(rf_model, os.path.join(output_dir, "rf_downtime.joblib"))

        # ONNX export (supply input shape)

        initial_type = [("float_input", FloatTensorType([None, X_train.shape[1]]))]
        onnx_model = convert_sklearn(rf_model, initial_types=initial_type)
        with open(os.path.join(output_dir, "rf_downtime.onnx"), "wb") as f:
            f.write(onnx_model.SerializeToString())


        # Save metadata
        meta = {
            "feature_columns": feature_cols,
            "best_params": rf_random.best_params_,
            "rmse": float(rmse),
            "mae": float(mae),
            "rows_train": int(len(X_train)),
            "rows_test": int(len(X_test)),
        }
        with open(os.path.join(output_dir, "metadata_downtime.json"), "w") as f:
            json.dump(meta, f, indent=2)
        update_metadata_timestamp(meta)

        print("Model and ONNX exported to", output_dir)
        return meta
    finally:
        db.close()



def train_export_mtbf_model(output_dir="models/mtbf", start=None, end=None):
    """
    Train a RandomForest model to predict mbtf_hours for equipment.
    """
    META_PATH = os.path.join(output_dir, "metadata_mtbf.json")
    os.makedirs(output_dir, exist_ok=True)

    db = SessionLocal()
    try:
        df = load_equipment_facts_as_df(db, start, end)
        if df.empty:
            raise SystemExit("No equipment facts found for given date range")
        
        df_feat = create_lag_and_rolling_features(df)
        df_train = build_training_dataframe(df_feat, target_col="mtbf_hours")

        feature_cols = [
            "downtime_hours_lag_1", "downtime_hours_lag_2", "downtime_hours_lag_3",
            "downtime_hours_roll_mean_3", "mtbf_hours_lag_1", "mtbf_hours_roll_mean_3",
            "spare_parts_requested", "spare_parts_used",
            "day_of_week", "month",
            "status_live", "status_idle", "status_out_of_service",
            "is_maintenance_corrective", "is_maintenance_preventive"
        ]

        feature_cols = [c for c in feature_cols if c in c in df_train.columns]
        df_train[feature_cols] = df_train[feature_cols].fillna(0)


        cutoff = df_train["date"].quantile(0.8)
        train = df_train[df_train["date"] <= cutoff]
        test = df_train[df_train["date"] > cutoff]


        X_train = train[feature_cols].astype(float)
        X_test = test[feature_cols].astype(float)
        y_train = train["target_next"].astype(float)
        y_test = test["target_next"].astype(float)


        pipeline = Pipeline([
            ("scaler", StandardScaler()),
            ("rf", RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=-1)),
        ])

        rf_random = RandomizedSearchCV(
            pipeline,
            param_distributions = {
            "rf__n_estimators": [200, 300, 400, 500],
            "rf__max_depth": [None, 5, 10, 15, 20],
            "rf__min_samples_split": [2, 5, 10],
            "rf__min_samples_leaf": [1, 2, 4],
            "rf__max_features": ["sqrt", "log2"],
            "rf__bootstrap": [True, False],
        },
            n_iter=10, cv=3, random_state=42, verbose=1, n_jobs=-1
        )
        rf_random.fit(X_train, y_train)

        rf_model = rf_random.best_estimator_
        preds = rf_model.predict(X_test)
        rmse = root_mean_squared_error(y_test, preds)
        mae = mean_absolute_error(y_test, preds)

        joblib.dump(rf_model, os.path.join(output_dir, "rf_mtbf.joblib"))

        initial_type = [("float_input", FloatTensorType([None, X_train.shape[1]]))]
        onnx_model = convert_sklearn(rf_model, initial_types=initial_type)
        with open(os.path.join(output_dir, "rf_mtbf.onnx"), "wb") as f:
            f.write(onnx_model.SerializeToString())


        meta = {
            "fetaure_columns": feature_cols,
            "best_params": rf_random.best_params_,
            "rmse": float(rmse),
            "mae": float(mae),
            "rows_train": len(X_train),
            "rows_test": len(X_test),
            "last_trained_at": datetime.now().isoformat()
        }

        with open(META_PATH, "w") as f:
            json.dump(meta, f, indent=2)

        print("MTBF models trained and exported to", output_dir)
        return meta
    
    finally:
        db.close()


def train_export_recalibration_model(output_dir="models/recalibration", start=None, end=None):
    """
    Train a RandomForest classifier to predict recalibration_due (boolean).
    """
    META_PATH = os.path.join(output_dir, "metadata_recal.json")
    os.makedirs(output_dir, exist_ok=True)

    db = SessionLocal()

    try:
        df = load_equipment_facts_as_df(db, start, end)
        if df.empty:
            raise SystemExit("No equipment facts found for given date range.")
        
        # generate recalibration metric for if MTBF drops below 1000
        df_feat = make_recal_features(df)
        threshold = df_feat["mtbf_hours"].quantile(0.25)  # bottom 25%
        df_feat["recalibration_due"] = (
            (df_feat["mtbf_hours"] < threshold) &
            (df_feat["mtbf_diff_1"] < 0)
        ).astype(int)


        df_train = df_feat.dropna(subset=["mtbf_hours"]).copy()


        feature_cols = [
            # Core reliability indicators
            "mtbf_hours", "mtbf_hours_lag_1", "mtbf_hours_roll_mean_3", "mtbf_roll_std_7",
            "mtbf_pct_change_3", "mtbf_diff_1",

            # Downtime trends
            "downtime_hours", "downtime_hours_lag_1", "downtime_roll_mean_3", "downtime_roll_std_7",

            # Spare parts and maintenance
            "spare_parts_used", "spare_parts_requested",
            "spare_parts_per_failure_30d", "num_failures_30d",
            "is_maintenance_corrective", "is_maintenance_preventive",

            # Flags and categorical signals
            "mtbf_below_100_recent",
            "status_live", "status_idle", "status_out_of_service",

            # Time features
            "day_of_week", "month", "is_weekend",

            # Missing indicators (robustness)
            "mtbf_hours_missing", "downtime_hours_missing"
        ]

        feature_cols = [c for c in feature_cols if c in df_train.columns]
        df_train[feature_cols] = df_train[feature_cols].fillna(0)

        cutoff = df_train["date"].quantile(0.8)
        train = df_train[df_train["date"] <= cutoff]
        test = df_train[df_train["date"] > cutoff]

        train_majority = train[train["recalibration_due"] == 0]
        train_minority = train[train["recalibration_due"] == 1]
        train_minority_upsampled = resample(train_minority, replace=True, n_samples=len(train_majority), random_state=42)
        train_balanced = pd.concat([train_majority, train_minority_upsampled])

        X_train = train_balanced[feature_cols].astype(float)
        y_train = train_balanced["recalibration_due"].astype(float)
        X_test = test[feature_cols].astype(float)
        y_test = test["recalibration_due"].astype(float)

        pipeline = Pipeline([
            ("scaler", StandardScaler()),
            ("rf", RandomForestClassifier(n_estimators=200, random_state=42, n_jobs=-1))
        ])

        rf_random = RandomizedSearchCV(
            pipeline,
            param_distributions= {
            "rf__n_estimators": [200, 300, 400, 500],
            "rf__max_depth": [None, 5, 10, 15, 20],
            "rf__min_samples_split": [2, 5, 10],
            "rf__min_samples_leaf": [1, 2, 4],
            "rf__max_features": ["sqrt", "log2"],
            "rf__bootstrap": [True, False],
        },
            n_iter=10, cv=3, random_state=42, verbose=1, n_jobs=-1
        )

        rf_random.fit(X_train, y_train)

        rf_model = rf_random.best_estimator_
        preds = rf_model.predict(X_test)
        acc = accuracy_score(y_test, preds)
        f1 = f1_score(y_test, preds)


        joblib.dump(rf_model, os.path.join(output_dir, "rf_recal.joblib"))

        initial_type = [("float_input", FloatTensorType([None, X_train.shape[1]]))]
        onnx_model = convert_sklearn(rf_model, initial_types=initial_type)
        with open(os.path.join(output_dir, "rf_recal.onnx"), "wb") as f:
            f.write(onnx_model.SerializeToString())


        meta = {
            "feature_columns": feature_cols,
            "best_params": rf_random.best_params_,
            "accuracy": float(acc),
            "f1_score": float(f1),
            "rows_train": len(X_train),
            "last_trained_at": datetime.now().isoformat()
        }

        with open(META_PATH, "w") as f:
            json.dump(meta, f, indent=2)

        print("Recalibration classification model trained and exported to", output_dir)
        return meta
    finally:
        db.close()










if __name__ == "__main__":
    # set env vars or parse args to specify start/end ranges
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default=None)
    parser.add_argument("--end", default=None)
    parser.add_argument("--out", default="models")
    args = parser.parse_args()
    train_export_downtime_model(output_dir=args.out, start=args.start, end=args.end)



