from fastapi import APIRouter
from ..routers.v1.crypto import crypto_router


api_router:APIRouter = APIRouter()
api_router.include_router(crypto_router,tags=["crypto"])