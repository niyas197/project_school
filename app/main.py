from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from .database import Base, engine
from .routers import auth as auth_router, health as health_router


app = FastAPI(title="Expense API")


# Create tables on startup (simple alternative to Alembic for this prototype)
Base.metadata.create_all(bind=engine)

# Routers
app.include_router(health_router.router)
app.include_router(auth_router.router)

# Serve minimal HTML/CSS/JS
app.mount("/", StaticFiles(directory="web", html=True), name="static")