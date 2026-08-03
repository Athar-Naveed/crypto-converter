from typing import Set

from fastapi import APIRouter, HTTPException, Query,status

from app.constants.constants import COUNTRY_TO_ISO


country_router:APIRouter = APIRouter()
# Pre-computed O(1) set for rapid ISO code verification
VALID_ISO_CODES_SET: Set[str] = set(COUNTRY_TO_ISO.values())



@country_router.get("/country-iso", status_code=status.HTTP_200_OK)
async def get_country_iso(
    raw_country_input: str = Query(
        ..., 
        description="Country name or alias (e.g., Pakistan, United States, UAE)", 
        alias="countryName"
    )
):
    """
    Get the ISO 3166-1 alpha-2 country code for a given country name or alias.
    """
    try:
        normalized_country_query = raw_country_input.strip().lower()

        # 1. Match from country name / alias dictionary
        if normalized_country_query in COUNTRY_TO_ISO:
            return {
                "success": True,
                "countryName": raw_country_input,
                "isoCode": COUNTRY_TO_ISO[normalized_country_query]
            }

        # 2. Fallback: If caller passed a valid 2-letter ISO code directly (e.g., "PK" or "us")
        iso_candidate = normalized_country_query.upper()
        if len(iso_candidate) == 2 and iso_candidate in VALID_ISO_CODES_SET:
            return {
                "success": True,
                "countryName": raw_country_input,
                "isoCode": iso_candidate
            }

        # 3. Explicit 404 error when no match is found
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"ISO Alpha-2 code not found for country '{raw_country_input}'."
        )

    except HTTPException:
        # Re-raise explicit HTTP exceptions so they bypass the 500 handler
        raise
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An internal server error occurred while processing the ISO lookup."
        )