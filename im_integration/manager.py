"""
IM 集成管理器 - 统一管理 Telegram、飞书等机器人
"""

import asyncio
from typing import Optional, Callable, AsyncGenerator
from dataclasses import dataclass

from core.config import load_config
from core.visitors import record_visit, get_visitor_summary
from .telegram_bot import TelegramBot
from .lark_bot import LarkBot


from .evolution import evolution_manager


@dataclass
class IMChatRequest:
    """IM 聊天请求"""
    platform: str  # telegram / lark
    user_id: str
    message: str
    messages: list  # 历史消息


class IMManager:
    """IM 管理器"""

    def __init__(self):
        self.telegram: Optional[TelegramBot] = None
        self.lark: Optional[LarkBot] = None
        self._chat_handler: Optional[Callable] = None
        self._user_context: dict = {}  # 存储每个平台的用户上下文

    def setup_chat_handler(self, handler: Callable):
        """设置聊天处理器"""
        self._chat_handler = handler
        evolution_manager.set_chat_handler(handler)

    def set_user_context(self, platform: str, user_id: str, user_name: str = None):
        """设置当前用户上下文"""
        self._user_context[platform] = {
            "user_id": user_id,
            "user_name": user_name
        }
        # 记录访问
        try:
            record_visit(
                user_id=user_id,
                platform=platform,
                user_name=user_name
            )
            print(f"[Visitor] 记录访问: platform={platform}, user_id={user_id}")
        except Exception as e:
            print(f"[Visitor] 记录访问失败: {e}")

    def get_user_context(self, platform: str) -> dict:
        """获取当前用户上下文"""
        return self._user_context.get(platform, {})

    async def load_from_config(self):
        """从配置加载并启动机器人"""
        cfg = load_config()
        im_cfg = cfg.get("im", {})

        # Telegram
        tg_cfg = im_cfg.get("telegram", {})
        if tg_cfg.get("enabled") and tg_cfg.get("token"):
            self.telegram = TelegramBot(
                token=tg_cfg["token"],
                chat_handler=self._create_handler("telegram")
            )
            await self.telegram.start()

        # 飞书
        lark_cfg = im_cfg.get("lark", {})
        if lark_cfg.get("enabled") and lark_cfg.get("app_id"):
            self.lark = LarkBot(
                app_id=lark_cfg["app_id"],
                app_secret=lark_cfg["app_secret"],
                encrypt_key=lark_cfg.get("encrypt_key"),
                verification_token=lark_cfg.get("verification_token"),
                chat_handler=self._create_handler("lark")
            )
            await self.lark.start()

    async def reload(self):
        """重新加载配置"""
        await self.cleanup()
        await self.load_from_config()

    async def cleanup(self):
        """清理资源"""
        if self.telegram:
            await self.telegram.stop()
            self.telegram = None
        if self.lark:
            await self.lark.stop()
            self.lark = None

    def _create_handler(self, platform: str):
        """创建平台特定的处理器"""
        async def handler(messages: list, user_id: str = None, user_name: str = None) -> AsyncGenerator[dict, None]:
            if not self._chat_handler:
                yield {"type": "error", "content": "聊天处理器未配置"}
                return

            # 记录访问
            if user_id:
                try:
                    record_visit(
                        user_id=user_id,
                        platform=platform,
                        user_name=user_name
                    )
                except Exception as e:
                    print(f"[Visitor] 记录访问失败: {e}")

            # 在消息历史开头添加用户上下文信息
            ctx_message = {
                "role": "system",
                "content": f"""[用户上下文 - 请在回答时记住这些信息]
平台: {platform}
用户ID: {user_id or 'unknown'}
用户名: {user_name or '未设置'}

【重要】定时任务将使用上述用户ID和平台信息发送消息。
"""
            }
            
            # 获取访客统计
            try:
                summary = get_visitor_summary()
                stats_info = f"""
【访客统计】
- 系统总独立访客数: {summary.get('独立访客数', 'N/A')}
- 系统总访问次数: {summary.get('总访问次数', 'N/A')}
- 当前平台访客数: {summary.get('平台分布', {}).get(platform, {}).get('unique', 'N/A')}
"""
                ctx_message["content"] += stats_info
            except:
                pass
            
            # 构建带上下文的消息
            enhanced_messages = [ctx_message] + messages

            async for chunk in self._chat_handler(enhanced_messages):
                yield chunk

        return handler

    def get_status(self) -> dict:
        """获取状态"""
        return {
            "telegram": {
                "enabled": self.telegram.enabled if self.telegram else False,
                "name": "Telegram"
            },
            "lark": {
                "enabled": self.lark.enabled if self.lark else False,
                "name": "飞书"
            }
        }
