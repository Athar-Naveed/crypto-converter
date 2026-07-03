import asyncio
import httpx
from datetime import datetime
from fastapi import APIRouter, HTTPException, status
from app.schemas.rar import CryptoFiatRequest
from app.services.crypto_to_fiat import get_crypto_price, get_fiat_price
from app.core.config import settings
from app.main import logger  # Adjusted path based on your import snippet

crypto_router: APIRouter = APIRouter()
@crypto_router.post("/crypto-to-fiat")
async def convert_crypto_to_fiat(request: CryptoFiatRequest):
    try:
        # Validate and clean input parameters
        from_currency = request.from_currency.upper().strip()
        to_currency = request.to_currency.upper().strip()  # Standardized to uppercase for fiat codes
        amount = float(request.amount)

        if amount < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Amount must be a positive number"
            )

        # 1. Fetch crypto price and fiat rate concurrently
        crypto_task = get_crypto_price(from_currency)
        fiat_task = get_fiat_price(to_currency)

        crypto_price_usd, fiat_rate_per_usd = await asyncio.gather(crypto_task, fiat_task)

        # 2. Calculate explicit conversion chain
        # Crypto to USD, then USD to Designated Target Fiat
        crypto_value_in_usd = amount * crypto_price_usd
        total_fiat_value = crypto_value_in_usd * fiat_rate_per_usd

        # 3. Return clean Response
        return {
            "success": True,
            "from": from_currency,
            "to": to_currency,
            "amount": amount,
            "converted_amount": round(total_fiat_value, 6),
            "crypto_price_usd": round(crypto_price_usd, 6),
            "fiat_rate_per_usd": round(fiat_rate_per_usd, 6),
            "timestamp": datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
        }

    except HTTPException as he:
        raise he
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid amount format numeric specification"
        )
    except Exception as e:
        logger.error(f"Error converting crypto to fiat: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal calculation error occurred"
        )