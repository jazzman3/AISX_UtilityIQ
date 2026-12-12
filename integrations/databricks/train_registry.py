"""Optional MLflow tracking and artifact export. Run from repository root with mlflow installed."""
import mlflow, mlflow.xgboost, mlflow.sklearn
from app.models import Models
m=Models()
mlflow.set_experiment('utilityiq-synthetic')
with mlflow.start_run(run_name=m.version):
    mlflow.log_param('provenance','synthetic')
    mlflow.log_metrics({**m.asset_metrics,**m.forecast_metrics})
    mlflow.xgboost.log_model(m.asset,artifact_path='asset-risk')
    mlflow.sklearn.log_model(m.demand,artifact_path='demand-forecast')
