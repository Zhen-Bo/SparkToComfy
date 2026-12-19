from pydantic import Field
from pydantic_settings import SettingsConfigDict

from app.settings import TomlSettings


class ImageSettings(TomlSettings):
    model_config = SettingsConfigDict(
        toml_table_header=("images",), env_prefix="IMAGES__"
    )

    jpg_cache_keep_days: int = Field(default=90, ge=1)


IMAGES = ImageSettings()
