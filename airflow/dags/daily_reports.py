import os
from datetime import timedelta
from uuid import uuid4

import pendulum
import requests
from airflow.decorators import dag, task
from airflow.operators.python import get_current_context


@dag(
    schedule="@daily",
    start_date=pendulum.datetime(2024, 1, 1, tz="UTC"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
)
def daily_reports():
    @task
    def publish_day():
        context = get_current_context()
        day = context["data_interval_start"].in_timezone("UTC").date()
        if day >= pendulum.today("UTC").date():
            raise ValueError("Можно публиковать только завершённые сутки UTC")

        stage = f"reports.stage_{uuid4().hex}"
        with requests.Session() as session:
            session.auth = ("report_job", os.environ["REPORT_ETL_PASSWORD"])

            def execute(sql):
                response = session.post(
                    "http://clickhouse:8123",
                    params={"param_day": day.isoformat(), "wait_end_of_query": "1"},
                    data=sql.encode(),
                    timeout=(10, 1800),
                )
                if not response.ok:
                    raise RuntimeError(f"ClickHouse {response.status_code}: {response.text}")

            execute(f"CREATE TABLE {stage} AS reports.daily_usage")
            try:
                execute(f"""
                    INSERT INTO {stage}
                    SELECT {{day:Date}}, toString(a.owner_sub), m.device_id,
                           count(), avg(m.response_ms)
                    FROM (
                        SELECT device_id, event_at, response_ms FROM postgresql(telemetry)
                        WHERE event_at >= toDateTime({{day:Date}}, 'UTC')
                          AND event_at < toDateTime({{day:Date}} + 1, 'UTC')
                    ) AS m
                    INNER JOIN postgresql(crm) AS a ON a.device_id = m.device_id
                    WHERE m.event_at >= a.assigned_at
                      AND (a.returned_at IS NULL OR m.event_at < a.returned_at)
                    GROUP BY a.owner_sub, m.device_id
                    -- Пустой владелец отмечает готовность суток, даже если движений не было.
                    UNION ALL
                    SELECT {{day:Date}}, '', '', 0, 0
                """)
                execute(f"""
                    ALTER TABLE reports.daily_usage
                    REPLACE PARTITION {{day:Date}} FROM {stage}
                """)
            finally:
                execute(f"DROP TABLE IF EXISTS {stage}")

    publish_day()


daily_reports()
