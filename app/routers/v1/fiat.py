import httpx
from typing import Optional

from datetime import datetime
from fastapi import APIRouter, HTTPException, Query, status

from app.constants.constants import COUNTRY_CURRENCY_REGISTRY, CURRENCY_SYMBOL_MAP
from ...core.config import settings

fiat_router: APIRouter = APIRouter()

@fiat_router.get("/country-to-currency", status_code=status.HTTP_200_OK)
async def country_to_currency(
    country: str = Query(
        ..., 
        description="Provide a valid ISO 3166-1 alpha-2 country code (e.g., PK, US, AE)", 
        min_length=2, 
        max_length=2
    )
):
    """
    Dynamically resolves any ISO alpha-2 country code to its currency code using 
    the authenticated v5 restcountries API, then fetches the live USD cross-rate.
    """
    country_iso = country.strip().upper()
    
    # Target API Endpoints
    country_api_url = f"https://api.restcountries.com/countries/v5/codes.alpha_2/{country_iso}"
    exchange_api_url = f"https://v6.exchangerate-api.com/v6/{settings.EXCHANGE_RATE_API}/pair/USD"

    # Authorization header using your updated configuration key
    country_api_headers = {
        "Authorization": f"Bearer {settings.REST_COUNTRIES_API_KEY}"
    }

    async with httpx.AsyncClient() as client:
        # STEP 1: Dynamically resolve the Country via the v5 authenticated API
        try:
            country_response = await client.get(
                country_api_url, 
                headers=country_api_headers, 
                timeout=5.0
            )
            
            if country_response.status_code == 404:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"ISO Alpha-2 code '{country_iso}' does not match any recognized global country."
                )
            elif country_response.status_code == 401:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Upstream country registry authentication failed. Verify REST_COUNTRIES_API_KEY."
                )
            elif country_response.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Upstream country registry returned an unhandled operational error."
                )
                
            raw_data = country_response.json().get("data",{})
            
            # Extract the core data payload out of the parent 'objects' envelope array
            objects_list = raw_data.get("objects", [])
            
            if not objects_list:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"No object records were returned for code '{country_iso}'."
                )
            country_data = objects_list[0]
            
            # Extract out the currency array profile exactly as structured in your raw JSON
            currencies = country_data.get("currencies", [])
            
            if not currencies or not isinstance(currencies, list):
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Country '{country_iso}' does not have a registered currency schema layout."
                )

            # Safe parsing targeting the standard inner index item fields
            first_currency = currencies[0]
            target_currency = first_currency.get("code", "").upper()
            currency_name = first_currency.get("name")
            currency_symbol = first_currency.get("symbol", "")
            
            if not target_currency:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Failed to parse a valid currency ticker string from registry profile."
                )
            
        except HTTPException as he:
            raise he
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed during dynamic country-to-currency resolution phase: {str(e)}"
            )

        # STEP 2: Shortcut if the currency resolved matches our USD anchor asset
        # Safely checks the nested names -> common trajectory mapping
        name_block = country_data.get("names", {})
        common_name = name_block.get("common", country_iso)

        if target_currency == "USD":
            return {
                "country_name": common_name,
                "country_iso": country_iso,
                "currency_code": "USD",
                "currency_name": currency_name,
                "currency_symbol": currency_symbol,
                "usd_exchange_rate": 1.0,
                "message": "Base anchor matched."
            }

        # STEP 3: Pipeline the code straight into ExchangeRate-API
        try:
            rate_url = f"{exchange_api_url}/{target_currency}"
            rate_response = await client.get(rate_url, timeout=5.0)
            
            if rate_response.status_code != 200:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Exchange rate source rejected currency code token: {target_currency}"
                )
                
            rate_data = rate_response.json()
            exchange_rate = rate_data.get("conversion_rate")

            return {
                "country_name": common_name,
                "country_iso": country_iso,
                "currency_code": target_currency,
                "currency_name": currency_name,
                "currency_symbol": currency_symbol,
                "usd_exchange_rate": float(exchange_rate),
                "last_market_sync": rate_data.get("time_last_update_utc")
            }
            
        except HTTPException as he:
            raise he
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed during live cross-rate calculations phase: {str(e)}"
            )

PROVIDERS = ["frankfurter", "exchangerate"]

@fiat_router.get("/exchange-rate")
async def get_exchange_rates(
    base: str = Query(..., description="Base currency (e.g., USD, PKR, EUR)"),
    symbol: str = Query(..., description="Target currency (e.g., USD, PKR, EUR)")
):
    """
    Get the current exchange rate between two fiat currencies.
    Tries Frankfurter first, then falls back to ExchangeRate-API.
    Returns just the rate - client multiplies for conversion.
    """
    try:
        # Validate currency codes
        base_upper = base.upper().strip()
        symbol_upper = symbol.upper().strip()
        
        if len(base_upper) != 3 or len(symbol_upper) != 3:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Currency codes must be 3 characters (e.g., USD, PKR, EUR)"
            )
        
        # Attempt 1: Frankfurter (no API key required)
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://api.frankfurter.dev/v1/latest",
                    params={
                        "base": base_upper,
                        "symbols": symbol_upper
                    },
                    timeout=10.0
                )
                
                if response.status_code == 200:
                    data = response.json()
                    rate = data["rates"].get(symbol_upper)
                    if rate is not None:
                        return {
                            "success": True,
                            "base": data["base"],
                            "symbol": symbol_upper,
                            "rate": rate,
                            "timestamp": datetime.utcnow().isoformat() + "Z",
                            "provider": "frankfurter"
                        }
                # If we reach here, Frankfurter returned a non-200 or missing rate
        except (httpx.TimeoutException, httpx.HTTPError):
            # Frankfurter failed, we'll fall back to ExchangeRate-API
            pass
        
        # Attempt 2: ExchangeRate-API (requires API key)
        if not settings.EXCHANGE_RATE_API:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="ExchangeRate-API key not configured and Frankfurter failed"
            )
        
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"https://v6.exchangerate-api.com/v6/{settings.EXCHANGE_RATE_API}/latest/{base_upper}",
                timeout=10.0
            )
            
            if response.status_code != 200:
                error_data = response.json()
                error_type = error_data.get("error-type", "Unknown error")
                
                if error_type == "unsupported-code":
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Currency '{base_upper}' is not supported by ExchangeRate-API"
                    )
                elif error_type == "invalid-api-key":
                    raise HTTPException(
                        status_code=status.HTTP_401_UNAUTHORIZED,
                        detail="ExchangeRate-API key is invalid"
                    )
                elif error_type == "rate-limit-exceeded":
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail="ExchangeRate-API rate limit exceeded"
                    )
                else:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"ExchangeRate-API error: {error_type}"
                    )
            
            data = response.json()
            rate = data["conversion_rates"].get(symbol_upper)
            if rate is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Rate for {symbol_upper} not found in ExchangeRate-API"
                )
            
            return {
                "success": True,
                "base": data["base_code"],
                "symbol": symbol_upper,
                "rate": rate,
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "provider": "exchangerate"
            }
        
    except HTTPException:
        # Re-raise HTTP exceptions with their original status code
        raise
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="Both exchange rate providers timed out"
        )
    except httpx.HTTPError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Failed to connect to exchange rate providers: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get live exchange rate: {str(e)}"
        )
    

@fiat_router.get("/currency-symbol", status_code=status.HTTP_200_OK)
async def get_currency_symbol(
    currency_name: Optional[str] = Query(None, description="Currency name (e.g., USD, PKR, EUR)",alias="currencyName"),
    country: Optional[str] = Query(
            None, 
            description="Provide a valid ISO 3166-1 alpha-2 country code (e.g., PK, US, AE)", 
            min_length=2, 
            max_length=2
        )
):
    
    try:
        if not currency_name and not country:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Either 'currency_name' or 'country' query parameter must be provided."
            )
        # 1. Resolve via Country ISO Code
        if country:
            country_code = country.upper().strip()
            if country_code in COUNTRY_CURRENCY_REGISTRY:
                data = COUNTRY_CURRENCY_REGISTRY[country_code]
                return {
                    "country": country_code,
                    "currency_code": data["currency"],
                    "symbol": data["symbol"]
                }
            else:
                # ELSE FALLBACK: Return country_code as the symbol if unmapped
                return {
                    "country": country_code,
                    "currency_code": country_code,
                    "symbol": country_code
                }

        # 2. Resolve via Currency Code / Name directly
        if currency_name:
            curr_code = currency_name.upper().strip()
            if curr_code in CURRENCY_SYMBOL_MAP:
                return {
                    "currency_code": curr_code,
                    "symbol": CURRENCY_SYMBOL_MAP[curr_code]
                }
            else:
                # ELSE FALLBACK: Return currency code as is if no symbol match exists
                return {
                    "currency_code": curr_code,
                    "symbol": curr_code
                }
    except HTTPException:
        # Re-raise HTTP exceptions with their original status code
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get live exchange rate: {str(e)}"
        )
    