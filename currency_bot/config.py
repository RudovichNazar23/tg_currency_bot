"""
Configuration — reads from environment variables.
Copy .env.example to .env and fill in your values.
"""

import os


class Config:
    TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
    CHECK_INTERVAL_SECONDS: int = int(os.getenv("CHECK_INTERVAL_SECONDS", "900"))  # 15 min

    # Default alert thresholds (overridden per-user via /set_* commands)
    DEFAULT_BUY_EUR: float = float(os.getenv("DEFAULT_BUY_EUR", "4.22"))
    DEFAULT_BUY_USD: float = float(os.getenv("DEFAULT_BUY_USD", "3.90"))
    DEFAULT_SELL_EUR: float = float(os.getenv("DEFAULT_SELL_EUR", "4.28"))
    DEFAULT_SELL_USD: float = float(os.getenv("DEFAULT_SELL_USD", "3.95"))
