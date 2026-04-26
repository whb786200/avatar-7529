"""
飞书(Lark) Bot 集成 - 长连接模式，使用交互式卡"""

import asyncio
import json
import re
import os
import time
from typing import Callable, Optional

try:
    import lark_oapi as lark
    from lark_oapi import Client
    from lark_oapi.ws import Client as WSClient
    from lark_oapi.event.dispatcher_handler import EventDispatcherHandler
    from lark_oapi.api.im.v1 import (
        CreateMessageRequest, CreateMessageRequestBody,
        UpdateMessageRequest, UpdateMessageRequestBody,
        CreateImageRequest, CreateImageRequestBody,
        CreateFileRequest, CreateFileRequestBody
    )
    LARK_AVAILABLE = True
except ImportError as e:
    print(f"[Lark] lark-oapi 瀵煎叆澶辫触: {e}")
    LARK_AVAILABLE = False

import requests

from core.config import DATA_DIR, load_conversation, save_conversation
from core.tts import (
    text_to_speech,
    is_tts_enabled_for_user,
    set_user_ttsPreference,
    get_user_voice,
    tts_available,
    VOICES as TTS_VOICES,
)


class FeishuFileClient:
    """
    飞书文件发送客户端 - 基于 HTTP API 实现，支?token 缓存

    鏂囨。: https://open.feishu.cn/document/uAjLw4CM/ukTMukTMukTM/reference/im-v1/file/upload
    """

    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self._token = None
        self._token_expire_at = 0

    def _get_tenant_access_token(self) -> str:
        """鑾峰彇 tenant_access_token锛屽甫缂撳瓨鏈哄埗"""
        now = time.time()
        if self._token and now < self._token_expire_at - 60:
            return self._token

        resp = requests.post(
            "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
            json={"app_id": self.app_id, "app_secret": self.app_secret},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != 0:
            raise RuntimeError(f"鑾峰彇 token 澶辫触: {data}")

        self._token = data["tenant_access_token"]
        self._token_expire_at = now + data.get("expire", 7200)
        return self._token

    def _auth_headers(self) -> dict:
        """认证请求头"""
        return {"Authorization": f"Bearer {self._get_tenant_access_token()}"}

    def upload_audio(self, audio_path: str) -> str:
        """
        上传音频文件，获取 file_key

        使用 im/v1/media/upload_all 接口，file_type=audio
        Feishu 会将其作为语音消息处理
        Args:
            audio_path: 音频文件本地路径（.mp3/.m4a/.wav）
        Returns:
            file_key 字符串
        """
        file_name = os.path.basename(audio_path)

        with open(audio_path, "rb") as f:
            resp = requests.post(
                "https://open.feishu.cn/open-apis/im/v1/media/upload_all",
                headers=self._auth_headers(),
                files={"file": (file_name, f)},
                data={
                    "file_type": "audio",
                    "file_name": file_name,
                },
                timeout=60,
            )

        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != 0:
            raise RuntimeError(f"上传音频失败: {data}")

        return data["data"]["file_key"]

    def _json_headers(self) -> dict:
        """JSON 璇锋眰澶"""
        return {
            "Authorization": f"Bearer {self._get_tenant_access_token()}",
            "Content-Type": "application/json",
        }

    def upload_file(self, file_path: str) -> str:
        """
        上传普通文件，获取 file_key

        适用? PDF、Word、Excel、ZIP、音频、视??
        Args:
            file_path: 文件本地路径

        Returns:
            file_key 字符?        """
        file_name = os.path.basename(file_path)

        with open(file_path, "rb") as f:
            resp = requests.post(
                "https://open.feishu.cn/open-apis/im/v1/files",
                headers=self._auth_headers(),
                files={"file": (file_name, f)},
                data={
                    "file_type": "stream",
                    "file_name": file_name,
                },
                timeout=60,
            )

        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != 0:
            raise RuntimeError(f"涓婁紶鏂囦欢澶辫触: {data}")

        return data["data"]["file_key"]

    def upload_image(self, image_path: str) -> str:
        """
        涓婁紶鍥剧墖锛岃幏鍙?image_key

        閫傜敤浜? JPG銆丳NG銆丟IF銆乄ebP 绛?
        Args:
            image_path: 图片本地路径

        Returns:
            image_key 字符?        """
        with open(image_path, "rb") as f:
            resp = requests.post(
                "https://open.feishu.cn/open-apis/im/v1/images",
                headers=self._auth_headers(),
                files={"image": f},
                data={"image_type": "message"},
                timeout=60,
            )

        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != 0:
            raise RuntimeError(f"涓婁紶鍥剧墖澶辫触: {data}")

        return data["data"]["image_key"]

    def send_file_message(self, receive_id: str, receive_id_type: str, file_key: str) -> dict:
        """
        发送文件消?
        Args:
            receive_id: 鎺ユ敹鏂?ID (chat_id 鎴?open_id)
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴"open_id")
            file_key: 鏂囦欢 key

        Returns:
            API 鍝嶅簲
        """
        resp = requests.post(
            "https://open.feishu.cn/open-apis/im/v1/messages",
            params={"receive_id_type": receive_id_type},
            headers=self._json_headers(),
            json={
                "receive_id": receive_id,
                "msg_type": "file",
                "content": json.dumps({"file_key": file_key}),
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != 0:
            raise RuntimeError(f"发送文件消息失? {data}")

        return data

    def send_image_message(self, receive_id: str, receive_id_type: str, image_key: str) -> dict:
        """
        发送图片消?
        Args:
            receive_id: 鎺ユ敹鏂?ID (chat_id 鎴?open_id)
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴"open_id")
            image_key: 鍥剧墖 key

        Returns:
            API 鍝嶅簲
        """
        resp = requests.post(
            "https://open.feishu.cn/open-apis/im/v1/messages",
            params={"receive_id_type": receive_id_type},
            headers=self._json_headers(),
            json={
                "receive_id": receive_id,
                "msg_type": "image",
                "content": json.dumps({"image_key": image_key}),
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != 0:
            raise RuntimeError(f"发送图片消息失? {data}")

        return data

    def send_text_message(self, receive_id: str, receive_id_type: str, text: str) -> dict:
        """
        发送文本消?
        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷
            text: 文本内容

        Returns:
            API 鍝嶅簲
        """
        resp = requests.post(
            "https://open.feishu.cn/open-apis/im/v1/messages",
            params={"receive_id_type": receive_id_type},
            headers=self._json_headers(),
            json={
                "receive_id": receive_id,
                "msg_type": "text",
                "content": json.dumps({"text": text}, ensure_ascii=False),
            },
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()

        if data.get("code") != 0:
            raise RuntimeError(f"发送文本消息失? {data}")

        return data

    def download_message_resource(self, message_id: str, file_key: str, file_type: str = "image") -> Optional[bytes]:
        """
        下载消息中的资源（图片、文件等?
        Args:
            message_id: 娑堟伅 ID
            file_key: 鏂囦欢 key
            file_type: 璧勬簮绫诲瀷 (image/file/audio/video)

        Returns:
            鏂囦欢浜岃繘鍒跺唴瀹癸紝澶辫触杩斿洖 None
        """
        try:
            token = self._get_tenant_access_token()
            url = f"https://open.feishu.cn/open-apis/im/v1/messages/{message_id}/resources/{file_key}"
            params = {"type": file_type}

            resp = requests.get(
                url,
                headers={"Authorization": f"Bearer {token}"},
                params=params,
                timeout=30,
            )
            resp.raise_for_status()
            return resp.content
        except Exception as e:
            print(f"[FeishuFileClient] 涓嬭浇璧勬簮澶辫触: {e}")
            return None


class LarkBot:
    """飞书机器人，长连接模式，使用交互式卡"""

    def __init__(
        self,
        app_id: str,
        app_secret: str,
        encrypt_key: Optional[str] = None,
        verification_token: Optional[str] = None,
        chat_handler: Optional[Callable] = None
    ):
        self.app_id = app_id
        self.app_secret = app_secret
        self.encrypt_key = encrypt_key
        self.verification_token = verification_token
        self.chat_handler = chat_handler
        self.client: Optional[Client] = None
        self.ws_client = None
        self._enabled = False
        self._task: Optional[asyncio.Task] = None
        self._file_client: Optional[FeishuFileClient] = None

    @property
    def enabled(self) -> bool:
        return self._enabled and LARK_AVAILABLE

    async def start(self):
        """启动飞书机器"""
        if not LARK_AVAILABLE:
            print("[Lark] lark-oapi 未安装，跳过")
            return
        if not self.app_id or not self.app_secret:
            print("[Lark] AppID 或 AppSecret 未配置")
            return

        try:
            self.client = lark.Client.builder() \
                .app_id(self.app_id) \
                .app_secret(self.app_secret) \
                .log_level(lark.LogLevel.INFO) \
                .build()

            # 初始化文件发送客户端
            self._file_client = FeishuFileClient(self.app_id, self.app_secret)

            self._task = asyncio.create_task(self._run_ws())
            self._enabled = True
            print(f"[Lark] 机器人已启动 (AppID: {self.app_id[:8]}...)")

        except Exception as e:
            print(f"[Lark] 启动失败: {e}")

    async def stop(self):
        """停止机器"""
        if self._task and self._enabled:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._enabled = False
            print("[Lark] 机器人已停止")

    async def _run_ws(self):
        """运行 WebSocket 长连"""
        try:
            def on_message(data):
                try:
                    asyncio.create_task(self._handle_ws_event(data))
                except Exception as e:
                    print(f"[Lark] 消息处理错误: {e}")

            def on_message_recalled(data):
                try:
                    asyncio.create_task(self._handle_ws_event(data))
                except Exception as e:
                    print(f"[Lark] 消息撤回处理错误: {e}")

            builder = EventDispatcherHandler.builder(
                self.encrypt_key or "",
                self.verification_token or ""
            )
            event_handler = builder \
                .register_p2_im_message_receive_v1(on_message) \
                .register_p2_im_message_recalled_v1(on_message_recalled) \
                .build()

            self.ws_client = WSClient(
                app_id=self.app_id,
                app_secret=self.app_secret,
                log_level=lark.LogLevel.INFO,
                event_handler=event_handler,
            )

            await asyncio.to_thread(self.ws_client.start)

        except Exception as e:
            print(f"[Lark] WebSocket 运行失败: {e}")
            await asyncio.sleep(5)
            if self._enabled:
                self._task = asyncio.create_task(self._run_ws())

    async def _handle_ws_event(self, event):
        """澶勭悊 WebSocket 浜嬩欢"""
        try:
            event_type = ""
            if hasattr(event, "header") and event.header:
                event_type = getattr(event.header, "event_type", "")
            elif isinstance(event, dict):
                event_type = event.get("header", {}).get("event_type", "")

            if event_type == "im.message.receive_v1":
                await self._handle_message(event)
            elif event_type == "im.message.recalled_v1":
                await self._handle_recalled_message(event)

        except Exception as e:
            print(f"[Lark] 事件处理错误: {e}")

    async def _handle_message(self, event_data):
        """澶勭悊鐢ㄦ埛娑堟伅"""
        if not self.chat_handler:
            return

        # 鎻愬彇娑堟伅鍩烘湰淇℃伅
        message_id = ""
        if isinstance(event_data, dict):
            event = event_data.get("event", {})
            message = event.get("message", {})
            sender = event.get("sender", {}).get("sender_id", {}).get("open_id", "")
            chat_id = message.get("chat_id", "")
            chat_type = message.get("chat_type", "group")  # "group" 鎴"p2p"
            msg_type = message.get("msg_type", "text")
            content = json.loads(message.get("content", "{}"))
            text = content.get("text", "").strip()
            message_id = message.get("message_id", "")
        else:
            event = getattr(event_data, "event", None)
            if not event:
                return
            sender = getattr(getattr(event, "sender", None), "sender_id", None)
            sender = getattr(sender, "open_id", "") or ""
            message = getattr(event, "message", None)
            if not message:
                return
            chat_id = getattr(message, "chat_id", "") or ""
            chat_type = getattr(message, "chat_type", "group") or "group"
            msg_type = getattr(message, "msg_type", "text") or "text"
            raw_content = getattr(message, "content", "{}") or "{}"
            content = json.loads(raw_content)
            text = content.get("text", "").strip()
            message_id = getattr(message, "message_id", "") or ""

        # 确定发送目标：群聊?chat_id，私信用 open_id
        if chat_type == "p2p":
            receive_id = sender
            receive_id_type = "open_id"
        else:
            receive_id = chat_id
            receive_id_type = "chat_id"

        # 处理文件消息（图片、文档等?
        if msg_type in ("file", "image", "audio", "video") and not text:
            await self._handle_file_message(receive_id, receive_id_type, msg_type, content, sender, message_id)
            return

        # 处理 text 类型的图?文件消息（飞书把图片作为 text 消息发送，内容?image_key/file_key?
        if msg_type == "text" and content:
            if "image_key" in content:
                await self._handle_file_message(receive_id, receive_id_type, "image", content, sender, message_id)
                return
            if "file_key" in content:
                await self._handle_file_message(receive_id, receive_id_type, "file", content, sender, message_id)
                return

        # 忽略非文本消息（除非是文件）
        if not text:
            print(f"[Lark] 收到未知消息类型: msg_type={msg_type}, content={content}")
            return

        # 澶勭悊鍛戒护
        if text == "/new":
            self._clear_conversation(sender)
            await self._send_text(receive_id, receive_id_type, "✅ 已新建对话")
            return

        if text in ["/help", "帮助"]:
            card = self._build_help_card()
            await self._send_card(receive_id, receive_id_type, card)
            return

        if text in ["/压缩", "/compress"]:
            # 启动后台压缩任务
            asyncio.create_task(self._compress_context_task(sender, receive_id, receive_id_type))
            return

        if text == "/evolve":
            # 启动进化模式
            from im_integration.evolution import evolution_manager
            if evolution_manager.active:
                await self._send_text(receive_id, receive_id_type, "已经在进化模式中，发送任意消息退出")
                return
            result = await evolution_manager.start("lark", sender)
            await self._send_text(receive_id, receive_id_type, result)
            return

        # /tts 命令 - 开?关闭语音朗读
        if text.startswith("/tts"):
            await self._handle_tts_command(text, sender, receive_id, receive_id_type)
            return

        # 检查是否需要打断进化模?
        from im_integration.evolution import evolution_manager
        if evolution_manager.active and evolution_manager._platform == "lark" and evolution_manager._user_id == sender:
            result = await evolution_manager.stop()
            await self._send_text(receive_id, receive_id_type, f"已退出进化模式。{result}")
            # 缁х画澶勭悊鐢ㄦ埛娑堟伅

        # 鍔犺浇瀵硅瘽鍘嗗彶
        messages = self._load_conversation(sender)

        # 在消息开头插入用户信息（?chat_stream_handler 检测平台）
        messages.insert(0, {
            "role": "system",
            "content": f"[鐢ㄦ埛淇℃伅] platform=lark, user_id={sender}"
        })

        messages.append({"role": "user", "content": text})

        # 设置全局平台信息（供 tools.py 中的定时任务等工具使用）
        from core.tools import set_current_user
        set_current_user("lark", sender)

        # 流式处理 - 使用文本消息进行流式更新
        full_response = ""
        thinking_content = []
        current_tool = None
        streaming_msg_id = None  # 鏂囨湰娑堟伅 ID锛岀敤浜庢洿鏂?        last_update_time = 0
        update_interval = 1.5  # 1.5绉掓洿鏂颁竴娆?        tool_call_msg_id = None  # 宸ュ叿璋冪敤娑堟伅 ID

        try:
            # 1. 先创建初始文本消?            print(f"[Lark] 创建流式消息, receive_id={receive_id}, type={receive_id_type}")
            streaming_msg_id = await self._send_text(receive_id, receive_id_type, "正在思?..")
            print(f"[Lark] 娴佸紡娑堟伅鍒涘缓缁撴灉: {streaming_msg_id}")

            # 2. 娴佸紡澶勭悊鍝嶅簲
            async for chunk in self.chat_handler(messages, user_id=sender, user_name=sender):
                chunk_type = chunk.get("type")
                print(f"[Lark] chunk: type={chunk_type}")

                if chunk_type == "delta":
                    delta = chunk.get("content", "")
                    full_response += delta
                    self._extract_thinking(delta, thinking_content)

                    # 鑺傛祦鏇存柊鏂囨湰娑堟伅锛堟瘡 1.5绉掓渶澶氫竴娆★級
                    current_time = asyncio.get_event_loop().time()
                    if current_time - last_update_time >= update_interval and streaming_msg_id:
                        display_text = self._remove_thinking_tags(full_response)
                        display_text = display_text[-2000:] if len(display_text) > 2000 else display_text
                        if display_text:
                            print(f"[Lark] 更新消息, 内容长度={len(display_text)}")
                            await self._update_text_message(streaming_msg_id, display_text + "\n\n思考中...")
                        last_update_time = current_time

                elif chunk_type == "tool_call":
                    tool_name = chunk.get("name", "")
                    current_tool = tool_name
                    thinking_content.append(f"璋冪敤宸ュ叿: {tool_name}")

                    # 宸ュ叿璋冪敤鏃舵洿鏂版秷鎭?
                    if streaming_msg_id:
                        display_text = self._remove_thinking_tags(full_response)
                        update_text = (display_text[-1500:] if len(display_text) > 1500 else display_text) if display_text else ""
                        update_text += f"\n\n浣跨敤宸ュ叿: {tool_name}..."
                        await self._update_text_message(streaming_msg_id, update_text)

                elif chunk_type == "tool_result":
                    result_content = str(chunk.get("result", ""))
                    print(f"[Lark] 宸ュ叿缁撴灉: {result_content[:200]}")

                    # 检?send_to_lark 工具返回?[LARK_FILE:xxx] 标记
                    lark_file_match = re.search(r'\[LARK_FILE:([^\]]+)\]', result_content)
                    if lark_file_match:
                        file_path = lark_file_match.group(1)
                        await self._send_file(receive_id, receive_id_type, file_path)

                    thinking_content.append("工具执行完成")
                    current_tool = None

                    # 宸ュ叿缁撴灉鍚庢洿鏂版秷鎭?
                    if streaming_msg_id:
                        display_text = self._remove_thinking_tags(full_response)
                        update_text = (display_text[-1500:] if len(display_text) > 1500 else display_text) if display_text else ""
                        update_text += "\n\n工具执行完成，继续思?.."
                        await self._update_text_message(streaming_msg_id, update_text)

                elif chunk_type == "file":
                    file_path = chunk.get("url", "")
                    await self._send_file(receive_id, receive_id_type, file_path)

                elif chunk_type == "error":
                    error_text = f"错误: {chunk.get('content', '')}"
                    if streaming_msg_id:
                        await self._update_text_message(streaming_msg_id, error_text)
                    else:
                        await self._send_text(receive_id, receive_id_type, error_text)
                    return

            # 3. 最终结果 - 发送结果卡片
            print(f"[Lark] 流式处理完成")
            final_display = self._remove_thinking_tags(full_response)

            # 发送结果卡片
            result_card = self._build_result_card(
                final_display,
                thinking_content,
                None,
                "green"
            )
            await self._send_card(receive_id, receive_id_type, result_card)

            # 如果用户开启了 TTS，自动合成语音发?
            if is_tts_enabled_for_user(sender, "lark") and final_display:
                asyncio.create_task(
                    self._send_tts_for_text(receive_id, receive_id_type, final_display, sender)
                )

            # 删除中间的流式消?
            if streaming_msg_id:
                try:
                    from lark_oapi.api.im.v1 import DeleteMessageRequest
                    delete_request = DeleteMessageRequest.builder() \
                        .message_id(streaming_msg_id) \
                        .build()
                    self.client.im.v1.message.delete(delete_request)
                    print(f"[Lark] 删除中间消息成功")
                except Exception as e:
                    print(f"[Lark] 删除中间消息失败: {e}")

        except Exception as e:
            print(f"[Lark] 娴佸紡澶勭悊寮傚父: {e}")
            import traceback
            traceback.print_exc()
            await self._send_text(receive_id, receive_id_type, f"澶勭悊寮傚父: {str(e)[:200]}")

        # 淇濆瓨瀵硅瘽
        print(f"[Lark] 淇濆瓨瀵硅瘽: sender={sender}, messages鏁伴噺={len(messages)}")
        messages.append({"role": "assistant", "content": full_response})
        self._save_conversation(sender, messages[-20:])

        # 楠岃瘉淇濆瓨
        saved = load_conversation(platform="lark", user_id=sender)
        print(f"[Lark] 验证保存: 加载到 {len(saved)} 条消息")

    async def _handle_recalled_message(self, event):
        """澶勭悊娑堟伅鎾ゅ洖浜嬩欢"""
        try:
            if isinstance(event, dict):
                message = event.get("event", {}).get("message", {})
                operator = event.get("event", {}).get("operator", {})
                operator_id = operator.get("operator_id", {}).get("open_id", "")
            else:
                ev = getattr(event, "event", None)
                if not ev:
                    return
                message = getattr(ev, "message", None)
                if not message:
                    return
                operator = getattr(ev, "operator", None)
                operator_id = ""
                if operator:
                    op_id = getattr(operator, "operator_id", None)
                    if op_id:
                        operator_id = getattr(op_id, "open_id", "") or ""

            if message:
                msg_id = getattr(message, "message_id", "") or message.get("message_id", "")
                print(f"[Lark] 消息被撤? message_id={msg_id}, 操作?{operator_id}")
        except Exception as e:
            print(f"[Lark] 澶勭悊鎾ゅ洖娑堟伅寮傚父: {e}")

    async def _handle_file_message(self, receive_id: str, receive_id_type: str, msg_type: str, content: dict, sender: str, message_id: str = ""):
        """处理用户发送的文件消息

        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷
            msg_type: 娑堟伅绫诲瀷 (file/image/audio/video)
            content: 消息内容
            sender: 发送?open_id
            message_id: 娑堟伅 ID锛岀敤浜庝笅杞借祫婧?        """
        try:
            print(f"[Lark] 鏀跺埌鏂囦欢娑堟伅: type={msg_type}, receive_id={receive_id}, message_id={message_id}")

            # 提取文件 key（图片消息用 image_key，普通文件用 file_key?            file_key = content.get("file_key", "") or content.get("image_key", "")
            if not file_key:
                print(f"[Lark] 鏂囦欢娑堟伅缂哄皯 file_key, content={content}")
                return

            # 涓嬭浇鏂囦欢鍒版湰鍦?            local_file_path = None
            if message_id and self._file_client:
                try:
                    file_bytes = self._file_client.download_message_resource(message_id, file_key, msg_type)
                    if file_bytes:
                        # 确定文件扩展?                        ext = "bin"
                        if msg_type == "image":
                            # 灏濊瘯鏍规嵁 image_key 鍒ゆ柇绫诲瀷锛岄粯璁?png
                            ext = "png"
                        elif msg_type == "file":
                            ext = "bin"
                        elif msg_type == "audio":
                            ext = "mp3"
                        elif msg_type == "video":
                            ext = "mp4"

                        # 保存?data/2222 目录
                        import uuid
                        file_dir = DATA_DIR / "2222"
                        file_dir.mkdir(exist_ok=True)
                        local_file_path = file_dir / f"{uuid.uuid4().hex}.{ext}"
                        local_file_path.write_bytes(file_bytes)
                        print(f"[Lark] 鏂囦欢宸蹭繚瀛? {local_file_path}")
                except Exception as e:
                    print(f"[Lark] 涓嬭浇鏂囦欢澶辫触: {e}")

            # 鍔犺浇瀵硅瘽鍘嗗彶
            messages = self._load_conversation(sender)

            # 在消息开头插入用户信息（?chat_stream_handler 检测平台）
            messages.insert(0, {
                "role": "system",
                "content": f"[鐢ㄦ埛淇℃伅] platform=lark, user_id={sender}"
            })

            # 构建文件描述（如果是图片且已下载，附上本地路径供多模态处理）
            if local_file_path and msg_type == "image":
                file_desc = f"[用户发送了图片，本地路? {local_file_path}]"
            elif local_file_path:
                file_desc = f"[用户发送了 {msg_type} 文件，本地路? {local_file_path}]"
            else:
                file_desc = f"[用户发送了 {msg_type} 文件，file_key={file_key}]"
            messages.append({"role": "user", "content": file_desc})

            # 璁剧疆鍏ㄥ眬骞冲彴淇℃伅
            from core.tools import set_current_user
            set_current_user("lark", sender)

            # 娴佸紡澶勭悊鍝嶅簲
            full_response = ""
            thinking_content = []
            streaming_msg_id = None

            try:
                # 1. 鍏堝垱寤哄垵濮嬫秷鎭?                streaming_msg_id = await self._send_text(receive_id, receive_id_type, "姝ｅ湪澶勭悊鏂囦欢...")

                print(f"[Lark] 开始调?chat_handler, messages 数量={len(messages)}")

                # 2. 娴佸紡澶勭悊鍝嶅簲
                async for chunk in self.chat_handler(messages, user_id=sender, user_name=sender):
                    chunk_type = chunk.get("type")
                    if chunk_type == "delta":
                        delta = chunk.get("content", "")
                        full_response += delta
                        self._extract_thinking(delta, thinking_content)

                # 3. 发送结果
                final_display = self._remove_thinking_tags(full_response)
                result_card = self._build_result_card(
                    final_display if final_display else "文件已收到",
                    thinking_content,
                    None,
                    "green"
                )
                await self._send_card(receive_id, receive_id_type, result_card)

                # 删除中间消息
                if streaming_msg_id:
                    try:
                        from lark_oapi.api.im.v1 import DeleteMessageRequest
                        delete_request = DeleteMessageRequest.builder().message_id(streaming_msg_id).build()
                        self.client.im.v1.message.delete(delete_request)
                    except:
                        pass

            except Exception as e:
                print(f"[Lark] 澶勭悊鏂囦欢娑堟伅寮傚父: {e}")

            # 淇濆瓨瀵硅瘽
            messages.append({"role": "assistant", "content": full_response or "文件已收到"})
            self._save_conversation(sender, messages[-20:])

        except Exception as e:
            print(f"[Lark] 澶勭悊鏂囦欢娑堟伅澶辫触: {e}")

    def _extract_thinking(self, text: str, thinking_content: list):
        """提取思考标签内"""
        # 鎻愬彇 <result>...</result>
        for match in re.finditer(r'<result>([\s\S]*)</result>', text):
            content = match.group(1).strip()
            if content:
                thinking_content.append(content)
        # 鎻愬彇 <thinking>...</thinking>
        for match in re.finditer(r'<thinking>([\s\S]*)</thinking>', text):
            content = match.group(1).strip()
            if content:
                thinking_content.append(content)
        # 鎻愬彇 <think>...</think> ( Anthropic 鏍煎紡)
        for match in re.finditer(r'<think>([\s\S]*)</think>', text):
            content = match.group(1).strip()
            if content:
                thinking_content.append(content)

    def _build_streaming_card(self, content: str, thinking: list, tool_name: str = None, header_color: str = "blue") -> dict:
        """构建流式输出卡片（简化版，兼容飞书）"""
        main_content = self._remove_thinking_tags(content)

        elements = []

        # 状态栏
        if tool_name:
            status_text = f"浣跨敤宸ュ叿: {tool_name}"
        elif content:
            status_text = "鐢熸垚鍥炵瓟涓?.."
        else:
            status_text = "正在思?.."
        elements.append({
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": status_text
            }
        })

        # 主内?- 限制?2000 字符以内
        if main_content.strip():
            display_content = main_content[:2000]
            if len(main_content) > 2000:
                display_content += "\n\n(内容过长已截"
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": display_content
                }
            })
        else:
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": "绛夊緟鍝嶅簲..."
                }
            })

        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": "AI 思考中"},
                "template": header_color
            },
            "elements": elements
        }

    def _build_result_card(self, content: str, thinking: list, tool_name: str = None, header_color: str = "green") -> dict:
        """构建结果卡片（简化版，兼容飞书）"""
        main_content = self._remove_thinking_tags(content)

        elements = []

        # 成功状?
        if tool_name:
            status_text = f"鍥炵瓟瀹屾垚 (浣跨敤宸ュ叿: {tool_name})"
        else:
            status_text = "鍥炵瓟瀹屾垚"
        elements.append({
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": status_text
            }
        })

        elements.append({"tag": "hr"})

        # 主内?- 限制?2500 字符以内
        if main_content.strip():
            display_content = main_content[:2500]
            if len(main_content) > 2500:
                display_content += "\n\n(内容过长已截"
            elements.append({
                "tag": "div",
                "text": {
                    "tag": "lark_md",
                    "content": display_content
                }
            })

        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": "鍥炵瓟瀹屾垚"},
                "template": header_color
            },
            "elements": elements
        }

    def _build_help_card(self) -> dict:
        """构建帮助卡片（简化版"""
        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": "1052 AI 鍔╃悊"},
                "template": "blue"
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": "**欢迎使用 1052 AI 助理?*\n\n直接发送消息开始对话，支持：\n\n- 文字对话\n- 图片分析\n- 文件处理\n- 工具调用"
                    }
                },
                {"tag": "hr"},
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": "**命令?*\n\n- /new - 新建对话\n- /compress - 压缩对话历史\n- /evolve - 开启进化模式\n- /help - 显示帮助"
                    }
                }
            ]
        }

    def _remove_thinking_tags(self, text: str) -> str:
        """移除思考标"""
        text = re.sub(r'<result>[\s\S]*?</result>', '', text)
        text = re.sub(r'<thinking>[\s\S]*?</thinking>', '', text)
        text = re.sub(r'<think>[\s\S]*?</think>', '', text)
        return text.strip()

    async def _send_card(self, receive_id: str, receive_id_type: str = "chat_id", card: dict = None) -> str:
        """发送卡片消
        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴"open_id")
            card: 卡片内容 dict，如果为 None 则发送默认思考卡?        """
        if card is None:
            card = self._build_streaming_card("💭 正在思?..", [], "blue")
        try:
            body = CreateMessageRequestBody.builder() \
                .receive_id(receive_id) \
                .msg_type("interactive") \
                .content(json.dumps(card, ensure_ascii=False)) \
                .build()

            request = CreateMessageRequest.builder() \
                .receive_id_type(receive_id_type) \
                .request_body(body) \
                .build()

            response = self.client.im.v1.message.create(request)

            if response.success():
                return response.data.message_id
            else:
                print(f"[Lark] 发送卡片失? {response.msg}")
                return ""

        except Exception as e:
            print(f"[Lark] 发送卡片异? {e}")
            return ""

    async def _update_card(self, message_id: str, card: dict):
        """更新卡片（通过删除+重建实现"""
        if not message_id:
            return False

        try:
            # 1. 鍒犻櫎鏃у崱鐗?
            from lark_oapi.api.im.v1 import DeleteMessageRequest
            delete_request = DeleteMessageRequest.builder() \
                .message_id(message_id) \
                .build()
            delete_response = self.client.im.v1.message.delete(delete_request)

            if not delete_response.success():
                print(f"[Lark] 鍒犻櫎鏃у崱鐗囧け璐? {delete_response.msg}")
                return False

            return True

        except Exception as e:
            print(f"[Lark] 鏇存柊鍗＄墖寮傚父: {e}")
            return False

    async def _update_text_message(self, message_id: str, text: str):
        """鏇存柊鏂囨湰娑堟伅"""
        if not message_id:
            return

        try:
            if len(text) > 3000:
                text = text[:3000] + "\n...(内容已截"

            body = UpdateMessageRequestBody.builder() \
                .msg_type("text") \
                .content(json.dumps({"text": text}, ensure_ascii=False)) \
                .build()

            request = UpdateMessageRequest.builder() \
                .message_id(message_id) \
                .request_body(body) \
                .build()

            response = self.client.im.v1.message.update(request)

            if not response.success():
                print(f"[Lark] 鏇存柊鏂囨湰澶辫触: {response.msg}")

        except Exception as e:
            print(f"[Lark] 鏇存柊鏂囨湰寮傚父: {e}")

    async def _send_text(self, receive_id: str, receive_id_type: str, text: str) -> str:
        """发送纯文本消息

        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴"open_id")
            text: 文本内容
        """
        try:
            body = CreateMessageRequestBody.builder() \
                .receive_id(receive_id) \
                .msg_type("text") \
                .content(json.dumps({"text": text}, ensure_ascii=False)) \
                .build()

            request = CreateMessageRequest.builder() \
                .receive_id_type(receive_id_type) \
                .request_body(body) \
                .build()

            response = self.client.im.v1.message.create(request)

            if response.success():
                return response.data.message_id
            else:
                print(f"[Lark] 发送文本失? {response.msg}")
                return ""

        except Exception as e:
            print(f"[Lark] 发送文本异? {e}")
            return ""

    async def _send_file(self, receive_id: str, receive_id_type: str, file_path: str):
        """发送文
        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴"open_id")
            file_path: 文件路径（来自工具返回的 [LARK_FILE:xxx] 格式?        """
        if not file_path:
            return

        # 处理文件路径 - 来自 send_to_lark 工具的路径格?
        if file_path.startswith("/files/"):
            # 鏉ヨ嚜 URL 鐨勬枃浠惰矾寰? /files/xxx
            local_path = str(DATA_DIR / "1111" / file_path[8:])
        elif file_path.startswith("data/1111/"):
            # 鏉ヨ嚜 send_to_lark 宸ュ叿鐨勮矾寰? data/1111/xxx
            # "data/1111/" 共 11 个字符，索引 11 及之后是文件名
            local_path = str(DATA_DIR / "1111" / file_path[11:])
        elif file_path.startswith("data/1111"):
            # 杈圭紭鎯呭喌: data/1111xxx (鏃犳枩鏉?
            local_path = str(DATA_DIR / "1111" / file_path[10:])
        elif not os.path.isabs(file_path):
            # 其他相对路径
            local_path = str(DATA_DIR / "1111" / file_path)
        else:
            local_path = file_path

        local_path = os.path.normpath(local_path)

        print(f"[Lark] 准备发送文? {local_path}")

        if not os.path.exists(local_path):
            print(f"[Lark] 鏂囦欢涓嶅瓨鍦? {local_path}")
            return

        try:
            filename_lower = local_path.lower()

            if filename_lower.endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                await self._send_image(receive_id, local_path, receive_id_type)
            else:
                await self._send_document(receive_id, local_path, receive_id_type)

        except Exception as e:
            print(f"[Lark] 发送文件失? {e}")

    async def _send_image(self, receive_id: str, image_path: str, receive_id_type: str = "chat_id"):
        """发送图
        Args:
            receive_id: 鎺ユ敹鏂?ID (chat_id 鎴?open_id)
            image_path: 图片路径
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴"open_id")
        """
        if not self._file_client:
            print("[Lark] 文件客户端未初始化")
            return

        try:
            # 涓婁紶鍥剧墖鑾峰彇 image_key
            image_key = self._file_client.upload_image(image_path)
            print(f"[Lark] 鍥剧墖涓婁紶鎴愬姛: {image_key}")

            # 发送图片消?            result = self._file_client.send_image_message(receive_id, receive_id_type, image_key)
            print(f"[Lark] 图片发送成? {result.get('data', {}).get('message_id', '')}")

        except Exception as e:
            print(f"[Lark] 发送图片异? {e}")

    async def _send_document(self, receive_id: str, file_path: str, receive_id_type: str = "chat_id"):
        """发送文
        Args:
            receive_id: 鎺ユ敹鏂?ID (chat_id 鎴?open_id)
            file_path: 文件路径
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴"open_id")
        """
        if not self._file_client:
            print("[Lark] 文件客户端未初始化")
            return

        try:
            # 涓婁紶鏂囦欢鑾峰彇 file_key
            file_key = self._file_client.upload_file(file_path)
            print(f"[Lark] 鏂囦欢涓婁紶鎴愬姛: {file_key}")

            # 发送文件消?            result = self._file_client.send_file_message(receive_id, receive_id_type, file_key)
            print(f"[Lark] 文件发送成? {result.get('data', {}).get('message_id', '')}")

        except Exception as e:
            print(f"[Lark] 发送文件异? {e}")

    async def _send_audio(self, receive_id: str, receive_id_type: str, audio_path: str):
        """
        发送音频消息（通过上传音频文件实现?
        Args:
            receive_id: 鎺ユ敹鏂?ID (chat_id 鎴?open_id)
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴"open_id")
            audio_path: 音频文件本地路径
        """
        if not self._file_client:
            print("[Lark] 文件客户端未初始化")
            return

        if not os.path.exists(audio_path):
            print(f"[Lark] 音频文件不存? {audio_path}")
            return

        try:
            # 上传音频文件（专用音频接口）
            file_key = self._file_client.upload_audio(audio_path)
            print(f"[Lark] 音频上传成功: {file_key}")

            # 发送音频消?            result = self._file_client.send_file_message(receive_id, receive_id_type, file_key)
            print(f"[Lark] 音频发送成? {result.get('data', {}).get('message_id', '')}")
        except Exception as e:
            print(f"[Lark] 发送音频异? {e}")

    async def _send_tts_for_text(
        self,
        receive_id: str,
        receive_id_type: str,
        text: str,
        user_id: str,
    ):
        """
        合成文字为语音并发?
        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷
            text: 瑕佹湕璇荤殑鏂囧瓧
            user_id: 鐢ㄦ埛 ID锛堢敤浜庤幏鍙栭煶鑹插亸濂斤級
        """
        if not text or not text.strip():
            return

        if not tts_available():
            print("[Lark] TTS API 未配置")
            return

        # 鑾峰彇鐢ㄦ埛鍋忓ソ闊宠壊
        voice = get_user_voice(user_id, "lark")

        # 限制单次合成长度（Feishu 音频消息不要太长?        MAX_TTS_LEN = 1000
        if len(text) > MAX_TTS_LEN:
            text = text[:MAX_TTS_LEN] + "。内容过长，已截断"

        audio_path = text_to_speech(text, voice=voice)
        if audio_path and os.path.exists(audio_path):
            await self._send_audio(receive_id, receive_id_type, audio_path)
            # 娓呯悊涓存椂鏂囦欢
            try:
                os.remove(audio_path)
            except Exception:
                pass

    async def _handle_tts_command(
        self,
        text: str,
        user_id: str,
        receive_id: str,
        receive_id_type: str,
    ):
        """
        澶勭悊 /tts 鍛戒护
        用法?          /tts          - 显示当前状?          /tts on       - 开启语音朗?          /tts off      - 关闭语音朗读
          /tts voice    - 查看可用音色
          /tts voice <name> - 鍒囨崲闊宠壊
        """
        parts = text.strip().split()
        current = is_tts_enabled_for_user(user_id, "lark")
        current_voice = get_user_voice(user_id, "lark")

        if len(parts) == 1:
            # 显示状态
            status = "开启" if current else "关闭"
            voice_desc = TTS_VOICES.get(current_voice, current_voice)
            await self._send_text(
                receive_id,
                receive_id_type,
                f"🎤 **语音朗读状态：** {status}\n"
                f"🎵 当前音色：{voice_desc}\n\n"
                f"**命令：**\n"
                f"• `/tts on` - 开启朗读\n"
                f"• `/tts off` - 关闭朗读\n"
                f"• `/tts voice` - 查看音色列表\n"
                f"• `/tts voice <name>` - 切换音色"
            )
            return

        sub = parts[1].lower()

        if sub == "on":
            set_user_ttsPreference(user_id, "lark", True, current_voice)
            await self._send_text(
                receive_id,
                receive_id_type,
                "?语音朗读已开启！回复将自动生成语音"
            )
            return

        if sub == "off":
            set_user_ttsPreference(user_id, "lark", False, current_voice)
            await self._send_text(
                receive_id,
                receive_id_type,
                "🔇 语音朗读已关闭"
            )
            return

        if sub == "voice":
            if len(parts) >= 3:
                # 鍒囨崲闊宠壊
                voice_name = parts[2]
                if voice_name not in TTS_VOICES:
                    voice_list = "\n".join(f"  鈥?`{name}` - {desc}" for name, desc in TTS_VOICES.items())
                    await self._send_text(
                        receive_id,
                        receive_id_type,
                        f"?未知的音色：`{voice_name}`\n\n可用音色：\n{voice_list}"
                    )
                    return
                set_user_ttsPreference(user_id, "lark", current, voice_name)
                await self._send_text(
                    receive_id,
                    receive_id_type,
                    f"?音色已切换为：`{voice_name}` - {TTS_VOICES[voice_name]}"
                )
            else:
                # 鏄剧ず闊宠壊鍒楄〃
                voice_list = "\n".join(f"  鈥?`{name}` - {desc}" for name, desc in TTS_VOICES.items())
                await self._send_text(
                    receive_id,
                    receive_id_type,
                    f"🎵 **可用音色（当前：`{current_voice}`）：**\n\n{voice_list}\n\n"
                    f"鍒囨崲闊宠壊锛歚/tts voice <name>`"
                )
            return

        await self._send_text(
            receive_id,
            receive_id_type,
            "?未知命令。用 `/tts` 查看帮助"
        )

    def _load_conversation(self, user_id: str) -> list:
        """加载用户对话历史（统一会话"""
        messages = load_conversation(platform="lark", user_id=user_id)
        # 过滤?system 消息（避免历史数据损坏导致的问题?
        return [m for m in messages if m.get("role") != "system"]

    def _save_conversation(self, user_id: str, messages: list):
        """保存用户对话历史到统一会话"""
        save_conversation(messages, platform="lark", user_id=user_id)

    def _clear_conversation(self, user_id: str):
        """娓呯┖瀵硅瘽鍘嗗彶"""
        conv_file = DATA_DIR / "conversation.json"
        if conv_file.exists():
            try:
                all_messages = json.loads(conv_file.read_text(encoding="utf-8"))
                all_messages = [m for m in all_messages
                              if m.get("_meta", {}).get("user_id") != user_id
                              or m.get("_meta", {}).get("platform") != "lark"]
                conv_file.write_text(json.dumps(all_messages, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass

    async def _compress_context_task(self, user_id: str, receive_id: str, receive_id_type: str = "chat_id"):
        """鍚庡彴鍘嬬缉涓婁笅鏂囦换鍔
        Args:
            user_id: 鐢ㄦ埛 ID
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴"open_id")
        """
        try:
            # 1. 发送压缩开始提?
            await self._send_text(receive_id, receive_id_type,
                "馃攧 **姝ｅ湪鍘嬬缉涓婁笅鏂?..**\n\n"
                "📋 即将进行以下操作：\n"
                "?分析并理解对话历史\n"
                "?提取关键信息和要点\n"
                "?生成压缩摘要\n\n"
                "⏱️ 预计需?**1-2 分钟**，请稍?..\n\n"
                "💡 压缩期间您可以继续使用，任务会在后台完成"
            )

            # 2. 鍔犺浇瀵硅瘽鍘嗗彶
            messages = self._load_conversation(user_id)

            if not messages:
                await self._send_text(receive_id, receive_id_type,
                    "📝 **无对话历?*\n\n"
                    "当前没有对话历史可压缩"
                )
                return

            # 3. 保留最近的消息（user 最后一?+ assistant 最后一?+ 系统提示位置前的消息?            # 找到最后一?user 消息?assistant 消息
            recent_user_idx = -1
            recent_asst_idx = -1
            for i in range(len(messages) - 1, -1, -1):
                if messages[i].get("role") == "user" and recent_user_idx == -1:
                    recent_user_idx = i
                elif messages[i].get("role") == "assistant" and recent_asst_idx == -1:
                    recent_asst_idx = i
                if recent_user_idx != -1 and recent_asst_idx != -1:
                    break

            # 需要保留的消息：最近的 user + assistant 消息?            preserve_count = max(recent_user_idx, recent_asst_idx) + 1 if recent_user_idx != -1 and recent_asst_idx != -1 else len(messages)

            # 4. 调用 AI 进行摘要压缩
            old_messages = messages[:-preserve_count] if preserve_count < len(messages) else []
            compress_prompt = self._build_compress_prompt(old_messages)
            print(f"[Lark] 鍘嬬缉涓婁笅鏂? 鎬绘秷鎭?{len(messages)}, 鏃ф秷鎭?{len(old_messages)}, prompt闀垮害={len(compress_prompt)}")

            summary_done = False
            summary_text = ""

            if not compress_prompt:
                # 没有旧消息需要压?
                await self._send_text(receive_id, receive_id_type,
                    "📝 **上下文较短，无需压缩**\n\n"
                    "当前对话历史较少，无需压缩"
                )
                return

            if not self.chat_handler:
                await self._send_text(receive_id, receive_id_type,
                    "?**chat_handler 未配?*\n\n"
                    "压缩功能需要配?chat_handler"
                )
                return

            if compress_prompt and self.chat_handler:
                try:
                    # 构建摘要请求
                    summarize_messages = [
                        {"role": "system", "content": "你是一个对话历史压缩助手。你的任务是将冗长的对话历史压缩成简洁的摘要，保留关键信息和要点"},
                        {"role": "user", "content": compress_prompt}
                    ]

                    # 调用流式 handler 获取摘要
                    async for chunk in self.chat_handler(summarize_messages):
                        if chunk.get("type") == "delta":
                            summary_text += chunk.get("content", "")

                    if summary_text:
                        summary_text = self._remove_thinking_tags(summary_text).strip()
                        summary_done = True
                except Exception as e:
                    print(f"[Lark] 摘要生成失败: {e}")

            # 5. 鏇存柊瀵硅瘽鍘嗗彶
            if summary_done and summary_text:
                # 保留最新的一对对话（user + assistant），将更早的历史替换为摘要
                new_messages = []

                # 添加摘要作为 assistant 的压缩消息
                new_messages.append({
                    "role": "assistant",
                    "content": f"【上下文压缩摘要】\n\n{summary_text[:2000]}",
                    "_meta": {"platform": "lark", "user_id": user_id, "compressed": True}
                })

                # 添加保留的最近对?
                if preserve_count > 0:
                    new_messages.extend(messages[-preserve_count:])

                # 淇濆瓨鍘嬬缉鍚庣殑瀵硅瘽
                self._save_compressed_conversation(user_id, new_messages)

                await self._send_text(receive_id, receive_id_type,
                    "鉁?**涓婁笅鏂囧帇缂╁畬鎴愶紒**\n\n"
                    f"馃搳 **鍘嬬缉缁撴灉锛?*\n"
                    f"?原始消息数：{len(messages)} 条\n"
                    f"?压缩后：1 条摘?+ {preserve_count} 条最近对话\n"
                    f"鈥?鍘嬬缉姣旓細绾?{int((1 - len(new_messages)/len(messages))*100)}%\n\n"
                    "🔄 您可以继续对话，上下文已精简"
                )
            else:
                # 没有成功摘要，但已经等待了一段时间，给用户反?
                await self._send_text(receive_id, receive_id_type,
                    "鈴?**鍘嬬缉浠诲姟宸茶秴鏃?*\n\n"
                    "由于摘要生成超时，上下文未被压缩。\n"
                    "鎮ㄥ彲浠ョ◢鍚庨噸璇曪紝鎴栦娇鐢?`/new` 鏂板缓瀵硅瘽銆"
                )

        except Exception as e:
            print(f"[Lark] 鍘嬬缉涓婁笅鏂囧紓甯? {e}")
            await self._send_text(receive_id, receive_id_type, f"❌ **压缩失败**：{str(e)[:100]}")

    def _build_compress_prompt(self, messages: list) -> str:
        """鏋勫缓鍘嬬缉鎻愮ず"""
        if not messages:
            return ""

        # 将消息格式化为文?        formatted = []
        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            if content:
                role_name = {"user": "鐢ㄦ埛", "assistant": "鍔╂墜", "system": "绯荤粺"}.get(role, role)
                formatted.append(f"**{role_name}锛?*\n{content[:500]}")

        if not formatted:
            return ""

        separator = "=" * 50
        prompt = f"""请将以下对话历史压缩成简洁的摘要，保留关键信息和要点
---
{separator.join(formatted)}
---

压缩要求?1. 提取对话的主要话题和目标
2. 记录重要的结论和决定
3. 淇濈暀鍏抽敭鐨勭敤鎴峰亸濂藉拰淇℃伅
4. 使用简洁的语言，不超过 500 ?
请直接输出压缩后的摘要，不需要解释"""

        return prompt

    def _save_compressed_conversation(self, user_id: str, messages: list):
        """淇濆瓨鍘嬬缉鍚庣殑瀵硅瘽鍘嗗彶"""
        conv_file = DATA_DIR / "conversation.json"
        try:
            all_messages = []
            if conv_file.exists():
                all_messages = json.loads(conv_file.read_text(encoding="utf-8"))

            # 移除该用户的旧消息
            all_messages = [m for m in all_messages
                          if m.get("_meta", {}).get("user_id") != user_id
                          or m.get("_meta", {}).get("platform") != "lark"]

            # 娣诲姞鍘嬬缉鍚庣殑娑堟伅
            all_messages.extend(messages)

            # 保留最?200 ?            all_messages = all_messages[-200:]

            conv_file.write_text(json.dumps(all_messages, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"[Lark] 淇濆瓨鍘嬬缉瀵硅瘽澶辫触: {e}")



