from fastapi import APIRouter, HTTPException, Query,status
from ...main import logger

crypto_router: APIRouter = APIRouter()


@crypto_router.get("/convert-by-slug")
async def convert_crypto_to_fiat_by_slug(slug:str = Query()):
    try:
        return {"slug":slug,"status":status.HTTP_200_OK}
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error(e)