from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from channels.webchat import router as webchat_router
from channels.whatsapp_twilio import router as whatsapp_router
from config import get_settings
from routes.dashboard import router as dashboard_router

settings = get_settings()

app = FastAPI(
    title="Bhuku (Creditledger) API",
    description="Informal trader WhatsApp & WebChat bookkeeping ledger and statement generator.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=sorted(
        {*settings.cors_origin_list, "https://creditledger-zw.pages.dev", "http://localhost:3000"}
    ),
    allow_origin_regex=r"https://[a-z0-9-]+\.creditledger-zw\.pages\.dev",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(whatsapp_router)
app.include_router(webchat_router)
app.include_router(dashboard_router)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "bhuku-api",
        "llm_provider": settings.llm_provider,
    }
