from pydantic import BaseModel, Field, ConfigDict

class CryptoFiatRequest(BaseModel):
    from_currency: str = Field(..., description="The crypto asset name or symbol")
    to_currency: str = Field(..., description="The target fiat currency code")
    amount: float = Field(..., description="The volume of crypto to convert")

    # Pydantic v2 configuration dictionary
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "from_currency": "ETH",
                "to_currency": "PKR",
                "amount": "0.0012"
            }
        }
    )