import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Settings:
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "9261541381:AAFZy-JRUcSf28BOKroHGlI8YCB1DbDdwMk")
    WEBAPP_URL: str = os.getenv("WEBAPP_URL", "https://playerok-market-g.onrender.com")
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8080"))

    DATABASE_PATH: str = os.getenv("DATABASE_PATH", str(BASE_DIR / "data" / "market.db"))

    TON_WALLET_ADDRESS: str = os.getenv(
        "TON_WALLET_ADDRESS",
        "UQCSDNSJSSOoqEkgyGSvua8u2I-d6ZDyIgxLdKisn_suj4Ru",
    )
    TONAPI_KEY: str = os.getenv("TONAPI_KEY", "")
    TON_EXCHANGE_RATE_RUB: float = float(os.getenv("TON_EXCHANGE_RATE_RUB", "80.81"))
    STARS_PER_TON: float = float(os.getenv("STARS_PER_TON", "47.619"))  # 100 Stars ≈ 2.1 TON

    ADMIN_IDS: list[int] = [
        int(x.strip())
        for x in os.getenv("ADMIN_IDS", "8810519081,9280263385").split(",")
        if x.strip().isdigit()
    ]
    ALLOW_DEV_AUTH: bool = os.getenv("ALLOW_DEV_AUTH", "true").lower() == "true"


settings = Settings()
