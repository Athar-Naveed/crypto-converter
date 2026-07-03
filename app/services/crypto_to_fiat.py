import httpx
from fastapi import HTTPException,status
from app.core.config import settings
async def get_crypto_price(crypto_name: str) -> float:
    """
    Fetches the live price of a cryptocurrency in USD using CoinCap V3.
    Accepts full slug names or symbols like 'ethereum' or 'bitcoin'.
    """
    asset_id = crypto_name.upper().strip()
    url = f"https://rest.coincap.io/v3/price/bysymbol/{asset_id}"
    
    headers = {
        "Authorization": f"Bearer {settings.COINCAP_API_KEY}",
        "Accept": "application/json"
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, headers=headers)

            
            if response.status_code != 200:
                if response.status_code == 404:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Crypto asset '{crypto_name}' not found on CoinCap."
                    )
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Upstream crypto provider returned an error status."
                )

            data = response.json()
            # --- MATCHING YOUR DEBUG STRUCTURE ---
            
            crypto_list = data.get("data", [])
            if not crypto_list or not isinstance(crypto_list, list):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Malformed data format returned from crypto API."
                )

            price_usd = crypto_list[0]

            if price_usd is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Failed to find pricing rate data for '{crypto_name}'."
                )

            return float(price_usd)

        except httpx.HTTPError as e:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"Crypto provider unreachable: {str(e)}"
            )

async def get_fiat_price(fiat_currency: str) -> float:
    """
    Fetch the exchange rate for a fiat currency relative to USD.
    Returns the rate (e.g., 1 USD = X of the fiat currency).
    """
    fiat_upper = fiat_currency.upper().strip()
    
    # --- Provider 1: ExchangeRate-API ---
    try:
        if settings.EXCHANGE_RATE_API:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"https://v6.exchangerate-api.com/v6/{settings.EXCHANGE_RATE_API}/latest/USD",
                    timeout=10.0
                )
                if response.status_code == 200:
                    data = response.json()
                    rates = data.get("conversion_rates", {})
                    if fiat_upper in rates:
                        return float(rates[fiat_upper])
    except (httpx.TimeoutException, httpx.HTTPError):
        pass  # Fall through to next provider

    # --- Provider 2: Frankfurter ---
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                "https://api.frankfurter.dev/v1/latest",
                params={"base": "USD", "symbols": fiat_upper},
                timeout=10.0
            )
            if response.status_code == 200:
                data = response.json()
                rates = data.get("rates", {})
                if fiat_upper in rates:
                    return float(rates[fiat_upper])
    except (httpx.TimeoutException, httpx.HTTPError):
        pass

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=f"Unable to fetch fiat rate for {fiat_upper}"
    )