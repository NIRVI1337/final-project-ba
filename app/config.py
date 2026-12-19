from pydantic import Field
from pydantic_settings import BaseSettings
from sqlalchemy import URL


class Settings(BaseSettings):
    postgres_password: str
    jwt_secret: str = Field(min_length=32)
    calendar_base_url: str = "http://calendar:9000"
    postgres_host: str = "db"

    @property
    def database_url(self):
        return URL.create("postgresql+asyncpg", username="booking",
                          password=self.postgres_password, host=self.postgres_host,
                          database="booking")


settings = Settings()
