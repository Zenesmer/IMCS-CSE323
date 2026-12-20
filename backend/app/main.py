"""FastAPI application entry point with lifespan startup and clean shutdown."""

import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.analytics import router as analytics_router
from backend.app.api.auth import router as auth_router
from backend.app.api.chat import router as chat_router
from backend.app.api.monitoring import router as monitoring_router
from backend.app.api.simulations import router as simulations_router
from backend.app.api.users import router as users_router
from backend.app.config import get_settings
from backend.app.core.event_manager import event_manager
from backend.app.core.websocket_manager import websocket_manager
from backend.app.database.database import SessionLocal, init_db
from backend.app.database.repositories import ConversationRepository
from backend.app.os_modules.deadlock_lab import deadlock_lab
from backend.app.os_modules.producer_consumer import producer_consumer_lab
from backend.app.os_modules.resource_monitor import resource_monitor
from backend.app.os_modules.threading_lab import threading_lab
from backend.app.services.message_queue import message_queue_pipeline


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    init_db()
    with SessionLocal() as db:
        ConversationRepository.get_or_create_global_broadcast(db)

    loop = asyncio.get_running_loop()
    event_manager.set_loop(loop)
    websocket_manager.set_loop(loop)
    message_queue_pipeline.start()
    resource_monitor.start()
    event_manager.publish(
        category="system",
        message=f"{settings.app_name} backend initialized.",
        payload={"queue_capacity": settings.message_queue_capacity, "worker_pool_size": settings.worker_pool_size},
    )
    yield
    resource_monitor.stop()
    deadlock_lab.recover_and_reset()
    threading_lab.stop_all()
    producer_consumer_lab.stop()
    message_queue_pipeline.stop()
    event_manager.publish(category="system", message="IMCS backend shutting down cleanly.")
    websocket_manager.set_loop(None)
    event_manager.clear_loop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Real-time multi-user communication platform paired with an interactive "
            "Operating Systems laboratory demonstrating multithreading, producer-consumer queues, "
            "synchronization primitives, deadlock detection/prevention, psutil monitoring, and load testing."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(auth_router)
    app.include_router(users_router)
    app.include_router(chat_router)
    app.include_router(simulations_router)
    app.include_router(monitoring_router)
    app.include_router(analytics_router)
    return app


app = create_app()
