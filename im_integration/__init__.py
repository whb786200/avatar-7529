"""
IM 集成模块 - 支持 Telegram、飞书(Lark)
"""

from .telegram_bot import TelegramBot
# from .lark_bot import LarkBot  # temporarily disabled - file has encoding issues

class LarkBot:
    """Stub class - lark_bot.py needs to be repaired"""
    def __init__(self, *args, **kwargs):
        pass

__all__ = ["TelegramBot", "LarkBot"]
