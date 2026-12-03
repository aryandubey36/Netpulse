from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import REPOSITORY_BACKEND
from app.routes.devices import configure_repository, router

shared_repository = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global shared_repository
    if REPOSITORY_BACKEND == "memory":
        from app.repositories.device_repository import InMemoryDeviceRepository
        shared_repository = InMemoryDeviceRepository()
    else:
        from app.db.mongo import close_client, get_db
        from app.db.collections import ensure_indexes
        db = get_db()
        db.command("ping")
        ensure_indexes(db)
        from app.repositories.mongo_device_repository import MongoDeviceRepository
        shared_repository = MongoDeviceRepository(db=db)

    configure_repository(shared_repository)
    yield

    from app.db.mongo import close_client
    close_client()


app = FastAPI(title="Netpulse Device API", lifespan=lifespan)
app.include_router(router)
