import pytest

from dl_bot.configs.settings import Settings


@pytest.mark.unit
def test_settings_accept_project_environment_variable_aliases():
    settings = Settings(
        FORMAT="png",
        OUT_PATH="downloads",
        TELEGRAM_BOT_TOKEN="TOKEN",
        TELEGRAM_CHAT_ID="-100123",
        RENDER_EXTERNAL_URL="https://service.onrender.com",
    )
    assert settings.TYPE_FORMAT == "png"
    assert settings.OUT_PATH == "downloads"
    assert settings.TELEGRAM_BOT_TOKEN == "TOKEN"
    assert settings.TELEGRAM_CHAT_ID == "-100123"
    assert settings.RENDER_EXTERNAL_URL == "https://service.onrender.com"


@pytest.mark.unit
def test_settings_default_image_extensions_are_a_tuple_of_supported_suffixes():
    settings = Settings()
    assert isinstance(settings.DEFAULT_IMAGE_EXTS, tuple)
    assert settings.DEFAULT_IMAGE_EXTS == (
        ".webp",
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".avif",
    )


@pytest.mark.unit
def test_settings_credentials_default_to_empty_strings():
    settings = Settings()
    assert settings.TELEGRAM_BOT_TOKEN == ""
    assert settings.TELEGRAM_CHAT_ID == ""
