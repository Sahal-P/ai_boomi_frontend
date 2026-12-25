from fastapi import APIRouter

from finboy.api.v1.account import router as account_router
from finboy.api.v1.admin import router as admin_router
from finboy.api.v1.assistant import router as assistant_router
from finboy.api.v1.auth import router as auth_router
from finboy.api.v1.billing import router as billing_router
from finboy.api.v1.budgets import router as budgets_router
from finboy.api.v1.coach import router as coach_router
from finboy.api.v1.connections import router as connections_router
from finboy.api.v1.demo import router as demo_router
from finboy.api.v1.entries import router as entries_router
from finboy.api.v1.exports import router as exports_router
from finboy.api.v1.feedback import router as feedback_router
from finboy.api.v1.fund import router as fund_router
from finboy.api.v1.health import router as health_router
from finboy.api.v1.imports import router as imports_router
from finboy.api.v1.memory import router as memory_router
from finboy.api.v1.money import router as money_router
from finboy.api.v1.personal_categories import router as personal_categories_router
from finboy.api.v1.privacy import router as privacy_router
from finboy.api.v1.readiness import router as readiness_router
from finboy.api.v1.transactions import router as transactions_router
from finboy.api.v1.visits import router as visits_router
from finboy.api.v1.whatsapp import router as whatsapp_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(auth_router)
api_router.include_router(health_router)
api_router.include_router(visits_router)
api_router.include_router(connections_router)
api_router.include_router(imports_router)
api_router.include_router(privacy_router)
api_router.include_router(assistant_router)
api_router.include_router(memory_router)
api_router.include_router(feedback_router)
api_router.include_router(coach_router)
api_router.include_router(money_router)
api_router.include_router(budgets_router)
api_router.include_router(personal_categories_router)
api_router.include_router(transactions_router)
api_router.include_router(exports_router)
api_router.include_router(entries_router)
api_router.include_router(fund_router)
api_router.include_router(account_router)
api_router.include_router(billing_router)
api_router.include_router(admin_router)

api_router.include_router(whatsapp_router)

api_router.include_router(readiness_router)

api_router.include_router(demo_router)
