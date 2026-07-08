from fastapi import FastAPI
from backend.api.crawl import router as crawl_router
from backend.api.ask import router as ask_router

app = FastAPI(title="Documentation AI")

app.include_router(crawl_router)
app.include_router(ask_router)

@app.get("/")
def home():
    return {
        "message": "Documentation AI is running"
    }