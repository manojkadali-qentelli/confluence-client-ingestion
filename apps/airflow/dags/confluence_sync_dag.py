from __future__ import annotations

from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from confluence_batch_ingestion.sync_service import ConfluenceSyncService


def run_confluence_sync() -> dict:
    service = ConfluenceSyncService()
    return service.sync()


default_args = {
    "owner": "airflow",
    "depends_on_past": False,
    "retries": 3,
    "retry_delay": timedelta(minutes=5),
}

with DAG(
    dag_id="confluence_sync_dag",
    default_args=default_args,
    description="Synchronize Confluence MCP data into PostgreSQL",
    schedule_interval=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["confluence", "mcp", "ingestion"],
) as dag:
    sync_task = PythonOperator(
        task_id="sync_confluence",
        python_callable=run_confluence_sync,
    )
