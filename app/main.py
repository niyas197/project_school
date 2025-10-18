# app/main.py
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from .database import Base, engine
<<<<<<< Updated upstream
from .routers import auth as auth_router, health as health_router


app = FastAPI(title="Expense API")


# Create tables on startup (simple alternative to Alembic for this prototype)
Base.metadata.create_all(bind=engine)

# Routers
app.include_router(health_router.router)
app.include_router(auth_router.router)

# Serve minimal HTML/CSS/JS
app.mount("/", StaticFiles(directory="web", html=True), name="static")
=======

# Routers
from .routers import auth as auth_router
from .routers import health as health_router
from .routers import groups as groups_router
from .routers import expenses as expenses_router
from .routers import payments as payments_router
from .routers import balances as balances_router
from .routers import audit as audit_router

app = FastAPI(title="Expense API")

# --- Database setup ---
# OK for prototype; switch to Alembic later
Base.metadata.create_all(bind=engine)

# --- API Routers ---
app.include_router(health_router.router)
app.include_router(auth_router.router)
app.include_router(groups_router.router)
app.include_router(expenses_router.router)
app.include_router(payments_router.router)
app.include_router(balances_router.router)
app.include_router(audit_router.router)

# --- Static files (optional) ---
# Use a non-root prefix so it doesn't shadow API routes
# Comment this out entirely if you don't need static right now
# app.mount("/static", StaticFiles(directory="web", html=True), name="static")
>>>>>>> Stashed changes
