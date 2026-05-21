"""StyleMate FastAPI entrypoint — slim app + middleware + startup + mount."""
import logging
import uuid

from fastapi import FastAPI, APIRouter
from starlette.middleware.cors import CORSMiddleware

from config import CORS_ORIGINS
from db import client, db
from deps import hash_password, now_iso
from seed_data import serialize_products
from routers import auth, products, shopping, payments, ai, admin


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
log = logging.getLogger("stylemate")


app = FastAPI(title="StyleMate API")
api = APIRouter(prefix="/api")


@api.get("/")
async def root():
    return {"app": "StyleMate", "status": "ok"}


# Mount sub-routers under /api
api.include_router(auth.router)
api.include_router(products.router)
api.include_router(shopping.router)
api.include_router(payments.router)
api.include_router(ai.router)
api.include_router(admin.router)

app.include_router(api)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=CORS_ORIGINS.split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup():
    await db.products.create_index("id", unique=True)
    await db.users.create_index("email", unique=True)
    count = await db.products.count_documents({})
    if count == 0:
        await db.products.insert_many(serialize_products())
        log.info("Seeded products catalog.")
    # Seed admin (idempotent)
    admin_email = "admin@stylemate.io"
    existing = await db.users.find_one({"email": admin_email})
    if not existing:
        await db.users.insert_one({
            "id": str(uuid.uuid4()),
            "email": admin_email,
            "name": "StyleMate Admin",
            "password_hash": hash_password("admin123"),
            "role": "admin",
            "created_at": now_iso(),
        })
        log.info("Seeded admin user.")
    # Promote tester account to admin (idempotent)
    await db.users.update_one(
        {"email": "tester@stylemate.io"}, {"$set": {"role": "admin"}}
    )


@app.on_event("shutdown")
async def on_shutdown():
    client.close()
