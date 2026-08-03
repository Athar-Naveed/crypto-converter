from fastapi import APIRouter

from ..routers.v1.crypto import crypto_router
from ..routers.v1.fiat import fiat_router
from ..routers.v1.country import country_router


api_router:APIRouter = APIRouter()
api_router.include_router(crypto_router,prefix="/v1",tags=["crypto"])
api_router.include_router(fiat_router,prefix="/v1",tags=["fiat"])
api_router.include_router(country_router,prefix="/v1",tags=["country"])