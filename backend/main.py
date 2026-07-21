from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api.crawl import router as crawl_router
from backend.api.ask import router as ask_router

app = FastAPI(title="Documentation AI")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(crawl_router)
app.include_router(ask_router)

@app.get("/")
def home():
    return {
        "message": "Documentation AI is running"
    }