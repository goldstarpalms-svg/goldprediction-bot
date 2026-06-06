"""
PulseBet — Configuration Module
"""
import os
from dotenv import load_dotenv
load_dotenv()

class Config:
    BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")
    ADMIN_ID: int = int(os.getenv("ADMIN_ID", "0"))
    SPORTS_API_KEY: str = os.getenv("SPORTS_API_KEY", "")
    SPORTS_API_BASE: str = "https://v3.football.api-sports.io"
    DB_PATH: str = os.getenv("DB_PATH", "pulsebet.db")
    TIPS_PER_DAY: int = 5
    MAX_ALERTS_PER_USER: int = 10
    PREMIUM_PRICE_MONTHLY: float = 9.99
    PREMIUM_PRICE_YEARLY: float = 79.99
    BROADCAST_TIMES: list = [8, 12, 18, 22]

    @classmethod
    def validate(cls) -> list:
        missing = []
        if not cls.BOT_TOKEN: missing.append("BOT_TOKEN")
        if not cls.ADMIN_ID: missing.append("ADMIN_ID")
        if not cls.SPORTS_API_KEY: missing.append("SPORTS_API_KEY")
        return missing
