import os

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "Global Calculator"
    APP_VERSION: str = "0.0.1"
    EXCHANGE_RATE_API: str = Field(...,validation_alias="EXCHANGE_RATE_API")
    COINCAP_API_KEY: str = Field(...,validation_alias="COINCAP_API_KEY")
    UNIRATE_API_KEY: str = Field(...,validation_alias="UNIRATE_API_KEY")
    ETHERSCAN_API_KEY:str = Field(...,validation_alias="ETHERSCAN_API_KEY")
    REST_COUNTRIES_API_KEY:str = Field(...,validation_alias="REST_COUNTRIES_API_KEY")

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding='utf-8')


settings = Settings()