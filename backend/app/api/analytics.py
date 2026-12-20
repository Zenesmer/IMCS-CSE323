"""Performance analytics, load testing execution, SQLite persistence, and CSV export."""

import asyncio
import csv
import io
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.database.database import get_db
from backend.app.database.repositories import PerformanceRunRepository
from backend.app.os_modules.load_testing import load_tester

router = APIRouter(prefix="/api/analytics", tags=["Performance Analytics"])


class LoadTestRequest(BaseModel):
    client_count: int = Field(default=10, ge=1, le=100)
    messages_per_client: int = Field(default=5, ge=1, le=20)
    run_name: str | None = Field(default=None, max_length=120)
    transport: str = Field(default="websocket")  # websocket | direct_pipeline


@router.get("/runs")
def list_performance_runs(db: Session = Depends(get_db)) -> dict:
    runs = PerformanceRunRepository.list_all(db, limit=50)
    return {
        "runs": [load_tester.serialize_run(r) for r in runs],
        "progress": load_tester.get_progress(),
    }


@router.post("/load-test")
async def run_load_test(payload: LoadTestRequest, request: Request) -> dict:
    # Derive the live server host:port so WebSocket load bots hit the active server port
    host = request.url.hostname or "127.0.0.1"
    port = request.url.port or 8000
    ws_base = f"ws://{host}:{port}"
    try:
        result = await asyncio.to_thread(
            load_tester.run_load_test,
            client_count=payload.client_count,
            messages_per_client=payload.messages_per_client,
            run_name=payload.run_name,
            ws_base_url=ws_base,
            transport=payload.transport if payload.transport in ("websocket", "direct_pipeline") else "websocket",
        )
        return {"run": result}
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.delete("/runs/{run_id}")
def delete_performance_run(run_id: int, db: Session = Depends(get_db)) -> dict:
    ok = PerformanceRunRepository.delete(db, run_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")
    return {"deleted": True, "id": run_id}


@router.get("/runs/export/csv")
def export_runs_csv(db: Session = Depends(get_db)) -> StreamingResponse:
    runs = PerformanceRunRepository.list_all(db, limit=200)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "id",
            "run_name",
            "client_count",
            "messages_per_client",
            "avg_processing_ms",
            "avg_latency_ms",
            "min_latency_ms",
            "max_latency_ms",
            "throughput_mps",
            "total_success",
            "total_failed",
            "avg_queue_wait_ms",
            "peak_cpu_pct",
            "peak_memory_mb",
            "created_at",
        ]
    )
    for r in runs:
        writer.writerow(
            [
                r.id,
                r.run_name,
                r.client_count,
                r.messages_per_client,
                r.avg_processing_ms,
                r.avg_latency_ms,
                r.min_latency_ms,
                r.max_latency_ms,
                r.throughput_mps,
                r.total_success,
                r.total_failed,
                r.avg_queue_wait_ms,
                r.peak_cpu_pct,
                r.peak_memory_mb,
                r.created_at.isoformat(),
            ]
        )

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=imcs_performance_runs.csv"},
    )
