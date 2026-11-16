from fastapi import APIRouter

from app.api.routes.action_outcomes import router as action_outcomes_router
from app.api.routes.business_networking import router as business_networking_router
from app.api.routes.health import router as health_router
from app.api.routes.home_feed import router as home_feed_router
from app.api.routes.interactions import router as interactions_router
from app.api.routes.me import router as me_router
from app.api.routes.network import router as network_router
from app.api.routes.network_health import router as network_health_router
from app.api.routes.network_ramp import router as network_ramp_router
from app.api.routes.people import router as people_router
from app.api.routes.recommendations import router as recommendations_router
from app.api.routes.scout import router as scout_router
from app.api.routes.skills import router as skills_router
from app.api.routes.tste import router as tste_router

api_router = APIRouter()
api_router.include_router(action_outcomes_router, prefix="/api/v1")
api_router.include_router(business_networking_router, prefix="/api/v1")
api_router.include_router(health_router)
api_router.include_router(home_feed_router, prefix="/api/v1")
api_router.include_router(interactions_router, prefix="/api/v1")
api_router.include_router(me_router, prefix="/api/v1")
api_router.include_router(network_router, prefix="/api/v1")
api_router.include_router(network_health_router, prefix="/api/v1")
api_router.include_router(network_ramp_router, prefix="/api/v1")
api_router.include_router(people_router, prefix="/api/v1")
api_router.include_router(recommendations_router, prefix="/api/v1")
api_router.include_router(scout_router, prefix="/api/v1")
api_router.include_router(skills_router, prefix="/api/v1")
api_router.include_router(tste_router, prefix="/api/v1")
