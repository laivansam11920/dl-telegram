from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, computed_field
from dotenv import load_dotenv, find_dotenv

from datetime import datetime

__all__ = ["Configs"]

load_dotenv(find_dotenv(), override=True)


class Settings(BaseSettings):

    LINK: str = Field(..., alias="LINK")
    DEFAULT_IMAGE_EXTS: tuple[str, ...] = Field(
        (".webp", ".jpg", ".jpeg", ".png", ".gif", ".avif"), alias="DEFAULT_IMAGE_EXTS"
    )
    TYPE_FORMAT: str = Field(default="webp", alias="FORMAT")
    OUT_PATH: str = Field(default="imgs", alias="OUT_PATH")

    TELEGRAM_BOT_TOKEN: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")
    TELEGRAM_CHAT_ID: str = Field(default="", alias="TELEGRAM_CHAT_ID")

    model_config = SettingsConfigDict(populate_by_name=True)


Configs = Settings()
