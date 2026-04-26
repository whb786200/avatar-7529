"""
飞书(Lark) Bot 集成 - 长连接ģʽ，ʹ用交互ʽ卡鐗?"""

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
    print(f"[Lark] lark-oapi 导入失败: {e}")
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
    飞书文件鍙戦€佸鎴风 - 基于 HTTP API ʵ现，֧鎸?token 缓存

    文档: https://open.feishu.cn/document/uAjLw4CM/ukTMukTMukTM/reference/im-v1/file/upload
    """

    def __init__(self, app_id: str, app_secret: str):
        self.app_id = app_id
        self.app_secret = app_secret
        self._token = None
        self._token_expire_at = 0

    def _get_tenant_access_token(self) -> str:
        """获取 tenant_access_token，带缓存机制"""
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
            raise RuntimeError(f"获取 token 失败: {data}")

        self._token = data["tenant_access_token"]
        self._token_expire_at = now + data.get("expire", 7200)
        return self._token

    def _auth_headers(self) -> dict:
        """认֤请求ͷ"""
        return {"Authorization": f"Bearer {self._get_tenant_access_token()}"}

    def upload_audio(self, audio_path: str) -> str:
        """
        上传音Ƶ文件，获ȡ file_key

        ʹ用 im/v1/media/upload_all 接口，file_type=audio
        Feishu 会将其作Ϊ语音消Ϣ处理
        Args:
            audio_path: 音Ƶ文件本地·径（.mp3/.m4a/.wav）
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
            raise RuntimeError(f"上传音Ƶʧ败: {data}")

        return data["data"]["file_key"]

    def _json_headers(self) -> dict:
        """JSON 请求澶?""
        return {
            "Authorization": f"Bearer {self._get_tenant_access_token()}",
            "Content-Type": "application/json",
        }

    def upload_file(self, file_path: str) -> str:
        """
        上传鏅€氭枃件，获ȡ file_key

        适用浜? PDF、Word、Excel、ZIP、音棰戙€佽棰?绛?
        Args:
            file_path: 文件鏈湴璺緞

        Returns:
            file_key 瀛楃涓?        """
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
            raise RuntimeError(f"上传文件失败: {data}")

        return data["data"]["file_key"]

    def upload_image(self, image_path: str) -> str:
        """
        上传图片，获鍙?image_key

        适用浜? JPG、PNG、GIF、WebP 绛?
        Args:
            image_path: ͼƬ鏈湴璺緞

        Returns:
            image_key 瀛楃涓?        """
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
            raise RuntimeError(f"上传图片失败: {data}")

        return data["data"]["image_key"]

    def send_file_message(self, receive_id: str, receive_id_type: str, file_key: str) -> dict:
        """
        鍙戦€佹枃件消鎭?
        Args:
            receive_id: 接收鏂?ID (chat_id 鎴?open_id)
            receive_id_type: 接收ID类型 ("chat_id" 鎴?"open_id")
            file_key: 文件 key

        Returns:
            API 响应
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
            raise RuntimeError(f"鍙戦€佹枃件消鎭け璐? {data}")

        return data

    def send_image_message(self, receive_id: str, receive_id_type: str, image_key: str) -> dict:
        """
        鍙戦€佸浘Ƭ消鎭?
        Args:
            receive_id: 接收鏂?ID (chat_id 鎴?open_id)
            receive_id_type: 接收ID类型 ("chat_id" 鎴?"open_id")
            image_key: 图片 key

        Returns:
            API 响应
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
            raise RuntimeError(f"鍙戦€佸浘Ƭ消鎭け璐? {data}")

        return data

    def send_text_message(self, receive_id: str, receive_id_type: str, text: str) -> dict:
        """
        鍙戦€佹枃鏈秷鎭?
        Args:
            receive_id: 接收鏂?ID
            receive_id_type: 接收ID类型
            text: 文本鍐呭

        Returns:
            API 响应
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
            raise RuntimeError(f"鍙戦€佹枃鏈秷鎭け璐? {data}")

        return data

    def download_message_resource(self, message_id: str, file_key: str, file_type: str = "image") -> Optional[bytes]:
        """
        下载消Ϣ涓殑资Դ（ͼ鐗囥€佹枃件等锛?
        Args:
            message_id: 消息 ID
            file_key: 文件 key
            file_type: 资源类型 (image/file/audio/video)

        Returns:
            文件二进制内容，失败返回 None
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
            print(f"[FeishuFileClient] 下载资源失败: {e}")
            return None


class LarkBot:
    """飞书机器人，长连接ģʽ，ʹ用交互ʽ卡鐗?""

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
        """鍚姩飞书机器浜?""
        if not LARK_AVAILABLE:
            print("[Lark] lark-oapi 鏈畨װ，跳过")
            return
        if not self.app_id or not self.app_secret:
            print("[Lark] AppID 鎴?AppSecret 鏈厤缃?)
            return

        try:
            self.client = lark.Client.builder() \
                .app_id(self.app_id) \
                .app_secret(self.app_secret) \
                .log_level(lark.LogLevel.INFO) \
                .build()

            # 初廯文件发閫佸鎴风
            self._file_client = FeishuFileClient(self.app_id, self.app_secret)

            self._task = asyncio.create_task(self._run_ws())
            self._enabled = True
            print(f"[Lark] 机器人已鍚姩 (AppID: {self.app_id[:8]}...)")

        except Exception as e:
            print(f"[Lark] 鍚姩ʧ败: {e}")

    async def stop(self):
        """鍋滄机器浜?""
        if self._task and self._enabled:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._enabled = False
            print("[Lark] 机器人已鍋滄")

    async def _run_ws(self):
        """杩愯 WebSocket 长连鎺?""
        try:
            def on_message(data):
                try:
                    asyncio.create_task(self._handle_ws_event(data))
                except Exception as e:
                    print(f"[Lark] 消Ϣ处理閿欒: {e}")

            def on_message_recalled(data):
                try:
                    asyncio.create_task(self._handle_ws_event(data))
                except Exception as e:
                    print(f"[Lark] 消Ϣ撤回处理閿欒: {e}")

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
            print(f"[Lark] WebSocket 杩愯ʧ败: {e}")
            await asyncio.sleep(5)
            if self._enabled:
                self._task = asyncio.create_task(self._run_ws())

    async def _handle_ws_event(self, event):
        """处理 WebSocket 事件"""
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
            print(f"[Lark] 事件处理閿欒: {e}")

    async def _handle_message(self, event_data):
        """处理用户消息"""
        if not self.chat_handler:
            return

        # 提取消息基本信息
        message_id = ""
        if isinstance(event_data, dict):
            event = event_data.get("event", {})
            message = event.get("message", {})
            sender = event.get("sender", {}).get("sender_id", {}).get("open_id", "")
            chat_id = message.get("chat_id", "")
            chat_type = message.get("chat_type", "group")  # "group" 鎴?"p2p"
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

        # 纭畾鍙戦€佺洰标：Ⱥ聊鐢?chat_id锛岀信用 open_id
        if chat_type == "p2p":
            receive_id = sender
            receive_id_type = "open_id"
        else:
            receive_id = chat_id
            receive_id_type = "chat_id"

        # 处理文件消Ϣ（ͼ鐗囥€佹枃档等锛?        if msg_type in ("file", "image", "audio", "video") and not text:
            await self._handle_file_message(receive_id, receive_id_type, msg_type, content, sender, message_id)
            return

        # 处理 text 类型的ͼ鐗?文件消Ϣ锛堥书把ͼƬ作Ϊ text 消Ϣ鍙戦€侊紝鍐呭鍚?image_key/file_key锛?        if msg_type == "text" and content:
            if "image_key" in content:
                await self._handle_file_message(receive_id, receive_id_type, "image", content, sender, message_id)
                return
            if "file_key" in content:
                await self._handle_file_message(receive_id, receive_id_type, "file", content, sender, message_id)
                return

        # 忽略非文鏈秷鎭紙除非鏄枃件）
        if not text:
            print(f"[Lark] 收到鏈煡消Ϣ类型: msg_type={msg_type}, content={content}")
            return

        # 处理命令
        if text == "/new":
            self._clear_conversation(sender)
            await self._send_text(receive_id, receive_id_type, "鉁?已新寤哄璇?)
            return

        if text in ["/help", "甯姪"]:
            card = self._build_help_card()
            await self._send_card(receive_id, receive_id_type, card)
            return

        if text in ["/压缩上下鏂?, "/compress"]:
            # 鍚姩后̨ѹ缩任务
            asyncio.create_task(self._compress_context_task(sender, receive_id, receive_id_type))
            return

        if text == "/evolve":
            # 鍚姩进化ģʽ
            from im_integration.evolution import evolution_manager
            if evolution_manager.active:
                await self._send_text(receive_id, receive_id_type, "已经在进化ģʽ中，发送任意消鎭€€鍑?)
                return
            result = await evolution_manager.start("lark", sender)
            await self._send_text(receive_id, receive_id_type, result)
            return

        # /tts 命令 - 寮€鍚?关闭璇煶鏈楄
        if text.startswith("/tts"):
            await self._handle_tts_command(text, sender, receive_id, receive_id_type)
            return

        # 妫€查是否需Ҫ打鏂繘化ģ寮?        from im_integration.evolution import evolution_manager
        if evolution_manager.active and evolution_manager._platform == "lark" and evolution_manager._user_id == sender:
            result = await evolution_manager.stop()
            await self._send_text(receive_id, receive_id_type, f"宸查€€出进化ģ寮忋€倇result}")
            # 继续处理用户消息

        # 加载对话历史
        messages = self._load_conversation(sender)

        # 在消鎭紑ͷ插入用户信鎭紙渚?chat_stream_handler 妫€测ƽ̨）
        messages.insert(0, {
            "role": "system",
            "content": f"[用户信息] platform=lark, user_id={sender}"
        })

        messages.append({"role": "user", "content": text})

        # 设置ȫ局ƽ̨信Ϣ（供 tools.py 涓殑定ʱ任务等工具ʹ鐢級
        from core.tools import set_current_user
        set_current_user("lark", sender)

        # 流ʽ处理 - ʹ用文本消Ϣ杩涜流ʽ更新
        full_response = ""
        thinking_content = []
        current_tool = None
        streaming_msg_id = None  # 文本消息 ID，用于更鏂?        last_update_time = 0
        update_interval = 1.5  # 1.5秒更新一娆?        tool_call_msg_id = None  # 工具调用消息 ID

        try:
            # 1. 先创建初ʼ文鏈秷鎭?            print(f"[Lark] 创建流ʽ消Ϣ, receive_id={receive_id}, type={receive_id_type}")
            streaming_msg_id = await self._send_text(receive_id, receive_id_type, "正在鎬濊€?..")
            print(f"[Lark] 流式消息创建结果: {streaming_msg_id}")

            # 2. 流式处理响应
            async for chunk in self.chat_handler(messages, user_id=sender, user_name=sender):
                chunk_type = chunk.get("type")
                print(f"[Lark] chunk: type={chunk_type}")

                if chunk_type == "delta":
                    delta = chunk.get("content", "")
                    full_response += delta
                    self._extract_thinking(delta, thinking_content)

                    # 节流更新文本消息（每 1.5秒最多一次）
                    current_time = asyncio.get_event_loop().time()
                    if current_time - last_update_time >= update_interval and streaming_msg_id:
                        display_text = self._remove_thinking_tags(full_response)
                        display_text = display_text[-2000:] if len(display_text) > 2000 else display_text
                        if display_text:
                            print(f"[Lark] 更新消Ϣ, 内峤度={len(display_text)}")
                            await self._update_text_message(streaming_msg_id, display_text + "\n\n鎬濊€冧腑...")
                        last_update_time = current_time

                elif chunk_type == "tool_call":
                    tool_name = chunk.get("name", "")
                    current_tool = tool_name
                    thinking_content.append(f"调用工具: {tool_name}")

                    # 工具调用时更新消鎭?                    if streaming_msg_id:
                        display_text = self._remove_thinking_tags(full_response)
                        update_text = (display_text[-1500:] if len(display_text) > 1500 else display_text) if display_text else ""
                        update_text += f"\n\n使用工具: {tool_name}..."
                        await self._update_text_message(streaming_msg_id, update_text)

                elif chunk_type == "tool_result":
                    result_content = str(chunk.get("result", ""))
                    print(f"[Lark] 工具结果: {result_content[:200]}")

                    # 妫€娴?send_to_lark 工具返回鐨?[LARK_FILE:xxx] 鏍囪
                    lark_file_match = re.search(r'\[LARK_FILE:([^\]]+)\]', result_content)
                    if lark_file_match:
                        file_path = lark_file_match.group(1)
                        await self._send_file(receive_id, receive_id_type, file_path)

                    thinking_content.append("工具鎵ц完成")
                    current_tool = None

                    # 工具结果后更新消鎭?                    if streaming_msg_id:
                        display_text = self._remove_thinking_tags(full_response)
                        update_text = (display_text[-1500:] if len(display_text) > 1500 else display_text) if display_text else ""
                        update_text += "\n\n工具鎵ц完成，继缁€濊€?.."
                        await self._update_text_message(streaming_msg_id, update_text)

                elif chunk_type == "file":
                    file_path = chunk.get("url", "")
                    await self._send_file(receive_id, receive_id_type, file_path)

                elif chunk_type == "error":
                    error_text = f"閿欒: {chunk.get('content', '')}"
                    if streaming_msg_id:
                        await self._update_text_message(streaming_msg_id, error_text)
                    else:
                        await self._send_text(receive_id, receive_id_type, error_text)
                    return

            # 3. 鏈€终结鏋?- 鍙戦€佺粨果卡鐗?            print(f"[Lark] 流ʽ处理完成")
            final_display = self._remove_thinking_tags(full_response)

            # 鍙戦€佺粨果卡鐗?            result_card = self._build_result_card(
                final_display,
                thinking_content,
                None,
                "green"
            )
            await self._send_card(receive_id, receive_id_type, result_card)

            # 如果用户寮€鍚簡 TTS，自动合鎴愯音发閫?            if is_tts_enabled_for_user(sender, "lark") and final_display:
                asyncio.create_task(
                    self._send_tts_for_text(receive_id, receive_id_type, final_display, sender)
                )

            # ɾ除涓棿的流ʽ消鎭?            if streaming_msg_id:
                try:
                    from lark_oapi.api.im.v1 import DeleteMessageRequest
                    delete_request = DeleteMessageRequest.builder() \
                        .message_id(streaming_msg_id) \
                        .build()
                    self.client.im.v1.message.delete(delete_request)
                    print(f"[Lark] ɾ除涓棿消Ϣ成功")
                except Exception as e:
                    print(f"[Lark] ɾ除涓棿消Ϣʧ败: {e}")

        except Exception as e:
            print(f"[Lark] 流式处理异常: {e}")
            import traceback
            traceback.print_exc()
            await self._send_text(receive_id, receive_id_type, f"处理异常: {str(e)[:200]}")

        # 保存对话
        print(f"[Lark] 保存对话: sender={sender}, messages数量={len(messages)}")
        messages.append({"role": "assistant", "content": full_response})
        self._save_conversation(sender, messages[-20:])

        # 验证保存
        saved = load_conversation(platform="lark", user_id=sender)
        print(f"[Lark] 验证保存: 加载鍒?{len(saved)} 条消鎭?)

    async def _handle_recalled_message(self, event):
        """处理消息撤回事件"""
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
                print(f"[Lark] 消Ϣ琚挙鍥? message_id={msg_id}, 操作鑰?{operator_id}")
        except Exception as e:
            print(f"[Lark] 处理撤回消息异常: {e}")

    async def _handle_file_message(self, receive_id: str, receive_id_type: str, msg_type: str, content: dict, sender: str, message_id: str = ""):
        """处理用户鍙戦€佺殑文件消Ϣ

        Args:
            receive_id: 接收鏂?ID
            receive_id_type: 接收ID类型
            msg_type: 消息类型 (file/image/audio/video)
            content: 消Ϣ鍐呭
            sender: 鍙戦€佽€?open_id
            message_id: 消息 ID，用于下载资婧?        """
        try:
            print(f"[Lark] 收到文件消息: type={msg_type}, receive_id={receive_id}, message_id={message_id}")

            # 提ȡ文件 key（ͼƬ消鎭敤 image_key，普ͨ文件用 file_key锛?            file_key = content.get("file_key", "") or content.get("image_key", "")
            if not file_key:
                print(f"[Lark] 文件消息缺少 file_key, content={content}")
                return

            # 下载文件到本鍦?            local_file_path = None
            if message_id and self._file_client:
                try:
                    file_bytes = self._file_client.download_message_resource(message_id, file_key, msg_type)
                    if file_bytes:
                        # 纭畾文件扩չ鍚?                        ext = "bin"
                        if msg_type == "image":
                            # 尝试根据 image_key 判断类型，默璁?png
                            ext = "png"
                        elif msg_type == "file":
                            ext = "bin"
                        elif msg_type == "audio":
                            ext = "mp3"
                        elif msg_type == "video":
                            ext = "mp4"

                        # 保存鍒?data/2222 鐩綍
                        import uuid
                        file_dir = DATA_DIR / "2222"
                        file_dir.mkdir(exist_ok=True)
                        local_file_path = file_dir / f"{uuid.uuid4().hex}.{ext}"
                        local_file_path.write_bytes(file_bytes)
                        print(f"[Lark] 文件已保瀛? {local_file_path}")
                except Exception as e:
                    print(f"[Lark] 下载文件失败: {e}")

            # 加载对话历史
            messages = self._load_conversation(sender)

            # 在消鎭紑ͷ插入用户信鎭紙渚?chat_stream_handler 妫€测ƽ̨）
            messages.insert(0, {
                "role": "system",
                "content": f"[用户信息] platform=lark, user_id={sender}"
            })

            # 构建文件描述锛堝果是ͼƬ且已下载，附上本地·径供多ģ鎬佸理）
            if local_file_path and msg_type == "image":
                file_desc = f"[用户鍙戦€佷簡ͼƬ，本地·寰? {local_file_path}]"
            elif local_file_path:
                file_desc = f"[用户鍙戦€佷簡 {msg_type} 文件，本地·寰? {local_file_path}]"
            else:
                file_desc = f"[用户鍙戦€佷簡 {msg_type} 文件，file_key={file_key}]"
            messages.append({"role": "user", "content": file_desc})

            # 设置全局平台信息
            from core.tools import set_current_user
            set_current_user("lark", sender)

            # 流式处理响应
            full_response = ""
            thinking_content = []
            streaming_msg_id = None

            try:
                # 1. 先创建初始消鎭?                streaming_msg_id = await self._send_text(receive_id, receive_id_type, "正在处理文件...")

                print(f"[Lark] 寮€ʼ调鐢?chat_handler, messages 数量={len(messages)}")

                # 2. 流式处理响应
                async for chunk in self.chat_handler(messages, user_id=sender, user_name=sender):
                    chunk_type = chunk.get("type")
                    if chunk_type == "delta":
                        delta = chunk.get("content", "")
                        full_response += delta
                        self._extract_thinking(delta, thinking_content)

                # 3. 鍙戦€佺粨鏋?                final_display = self._remove_thinking_tags(full_response)
                result_card = self._build_result_card(
                    final_display if final_display else "文件已收鍒?,
                    thinking_content,
                    None,
                    "green"
                )
                await self._send_card(receive_id, receive_id_type, result_card)

                # ɾ除涓棿消Ϣ
                if streaming_msg_id:
                    try:
                        from lark_oapi.api.im.v1 import DeleteMessageRequest
                        delete_request = DeleteMessageRequest.builder().message_id(streaming_msg_id).build()
                        self.client.im.v1.message.delete(delete_request)
                    except:
                        pass

            except Exception as e:
                print(f"[Lark] 处理文件消息异常: {e}")

            # 保存对话
            messages.append({"role": "assistant", "content": full_response or "文件已收鍒?})
            self._save_conversation(sender, messages[-20:])

        except Exception as e:
            print(f"[Lark] 处理文件消息失败: {e}")

    def _extract_thinking(self, text: str, thinking_content: list):
        """提ȡ鎬濊€冩爣ǩ内瀹?""
        # 提取 <result>...</result>
        for match in re.finditer(r'<result>([\s\S]*?)</result>', text):
            content = match.group(1).strip()
            if content:
                thinking_content.append(content)
        # 提取 <thinking>...</thinking>
        for match in re.finditer(r'<thinking>([\s\S]*?)</thinking>', text):
            content = match.group(1).strip()
            if content:
                thinking_content.append(content)
        # 提取 <think>...</think> ( Anthropic 格式)
        for match in re.finditer(r'<think>([\s\S]*?)</think>', text):
            content = match.group(1).strip()
            if content:
                thinking_content.append(content)

    def _build_streaming_card(self, content: str, thinking: list, tool_name: str = None, header_color: str = "blue") -> dict:
        """构建流ʽ输出卡Ƭ（简化版，兼瀹归书）"""
        main_content = self._remove_thinking_tags(content)

        elements = []

        # 鐘舵€佹爮
        if tool_name:
            status_text = f"使用工具: {tool_name}"
        elif content:
            status_text = "生成回答涓?.."
        else:
            status_text = "正在鎬濊€?.."
        elements.append({
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": status_text
            }
        })

        # 主内瀹?- 限制鍦?2000 瀛楃以内
        if main_content.strip():
            display_content = main_content[:2000]
            if len(main_content) > 2000:
                display_content += "\n\n(鍐呭过长已截鏂?"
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
                    "content": "等待响应..."
                }
            })

        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": "AI 鎬濊€冧腑"},
                "template": header_color
            },
            "elements": elements
        }

    def _build_result_card(self, content: str, thinking: list, tool_name: str = None, header_color: str = "green") -> dict:
        """构建结果卡Ƭ（简化版，兼瀹归书）"""
        main_content = self._remove_thinking_tags(content)

        elements = []

        # 成功鐘舵€?        if tool_name:
            status_text = f"回答完成 (使用工具: {tool_name})"
        else:
            status_text = "回答完成"
        elements.append({
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": status_text
            }
        })

        elements.append({"tag": "hr"})

        # 主内瀹?- 限制鍦?2500 瀛楃以内
        if main_content.strip():
            display_content = main_content[:2500]
            if len(main_content) > 2500:
                display_content += "\n\n(鍐呭过长已截鏂?"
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
                "title": {"tag": "plain_text", "content": "回答完成"},
                "template": header_color
            },
            "elements": elements
        }

    def _build_help_card(self) -> dict:
        """构建甯姪卡Ƭ（简化版锛?""
        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": "1052 AI 助理"},
                "template": "blue"
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": "**欢ӭʹ用 1052 AI 助理锛?*\n\nֱ接鍙戦€佹秷鎭紑始廰，鏀寔：\n\n- 文字对话\n- ͼƬ分析\n- 文件处理\n- 工具调用"
                    }
                },
                {"tag": "hr"},
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": "**命令锛?*\n\n- /new - 新建对话\n- /compress - ѹ缩对话历ʷ\n- /evolve - 寮€鍚繘化ģʽ\n- /help - 显ʾ甯姪"
                    }
                }
            ]
        }

    def _remove_thinking_tags(self, text: str) -> str:
        """移除鎬濊€冩爣绛?""
        text = re.sub(r'<result>[\s\S]*?</result>', '', text)
        text = re.sub(r'<thinking>[\s\S]*?</thinking>', '', text)
        text = re.sub(r'<think>[\s\S]*?</think>', '', text)
        return text.strip()

    async def _send_card(self, receive_id: str, receive_id_type: str = "chat_id", card: dict = None) -> str:
        """鍙戦€佸崱Ƭ消鎭?
        Args:
            receive_id: 接收鏂?ID
            receive_id_type: 接收ID类型 ("chat_id" 鎴?"open_id")
            card: 卡Ƭ鍐呭 dict锛屽果Ϊ None 则发送Ĭ璁ゆ€濊€冨崱鐗?        """
        if card is None:
            card = self._build_streaming_card("💭 正在鎬濊€?..", [], "blue")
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
                print(f"[Lark] 鍙戦€佸崱Ƭʧ璐? {response.msg}")
                return ""

        except Exception as e:
            print(f"[Lark] 鍙戦€佸崱Ƭ异甯? {e}")
            return ""

    async def _update_card(self, message_id: str, card: dict):
        """更新卡Ƭ锛堥€氳繃ɾ除+重建ʵ现锛?""
        if not message_id:
            return False

        try:
            # 1. 删除旧卡鐗?            from lark_oapi.api.im.v1 import DeleteMessageRequest
            delete_request = DeleteMessageRequest.builder() \
                .message_id(message_id) \
                .build()
            delete_response = self.client.im.v1.message.delete(delete_request)

            if not delete_response.success():
                print(f"[Lark] 删除旧卡片失璐? {delete_response.msg}")
                return False

            return True

        except Exception as e:
            print(f"[Lark] 更新卡片异常: {e}")
            return False

    async def _update_text_message(self, message_id: str, text: str):
        """更新文本消息"""
        if not message_id:
            return

        try:
            if len(text) > 3000:
                text = text[:3000] + "\n...(鍐呭已截鏂?"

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
                print(f"[Lark] 更新文本失败: {response.msg}")

        except Exception as e:
            print(f"[Lark] 更新文本异常: {e}")

    async def _send_text(self, receive_id: str, receive_id_type: str, text: str) -> str:
        """鍙戦€佺函文本消Ϣ

        Args:
            receive_id: 接收鏂?ID
            receive_id_type: 接收ID类型 ("chat_id" 鎴?"open_id")
            text: 文本鍐呭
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
                print(f"[Lark] 鍙戦€佹枃鏈け璐? {response.msg}")
                return ""

        except Exception as e:
            print(f"[Lark] 鍙戦€佹枃鏈紓甯? {e}")
            return ""

    async def _send_file(self, receive_id: str, receive_id_type: str, file_path: str):
        """鍙戦€佹枃浠?
        Args:
            receive_id: 接收鏂?ID
            receive_id_type: 接收ID类型 ("chat_id" 鎴?"open_id")
            file_path: 文件璺緞（来鑷伐具返回的 [LARK_FILE:xxx] 格ʽ锛?        """
        if not file_path:
            return

        # 处理文件璺緞 - 来自 send_to_lark 工具的·径格寮?        if file_path.startswith("/files/"):
            # 来自 URL 的文件路寰? /files/xxx
            local_path = str(DATA_DIR / "1111" / file_path[8:])
        elif file_path.startswith("data/1111/"):
            # 来自 send_to_lark 工具的路寰? data/1111/xxx
            # "data/1111/" 鏄?11 涓瓧符，索引 11 及֮后是文件鍚?            local_path = str(DATA_DIR / "1111" / file_path[11:])
        elif file_path.startswith("data/1111"):
            # 边缘情况: data/1111xxx (无斜鏉?
            local_path = str(DATA_DIR / "1111" / file_path[10:])
        elif not os.path.isabs(file_path):
            # 其他鐩稿璺緞
            local_path = str(DATA_DIR / "1111" / file_path)
        else:
            local_path = file_path

        local_path = os.path.normpath(local_path)

        print(f"[Lark] 鍑嗗鍙戦€佹枃浠? {local_path}")

        if not os.path.exists(local_path):
            print(f"[Lark] 文件不存鍦? {local_path}")
            return

        try:
            filename_lower = local_path.lower()

            if filename_lower.endswith(('.png', '.jpg', '.jpeg', '.gif', '.webp')):
                await self._send_image(receive_id, local_path, receive_id_type)
            else:
                await self._send_document(receive_id, local_path, receive_id_type)

        except Exception as e:
            print(f"[Lark] 鍙戦€佹枃件ʧ璐? {e}")

    async def _send_image(self, receive_id: str, image_path: str, receive_id_type: str = "chat_id"):
        """鍙戦€佸浘鐗?
        Args:
            receive_id: 接收鏂?ID (chat_id 鎴?open_id)
            image_path: ͼƬ璺緞
            receive_id_type: 接收ID类型 ("chat_id" 鎴?"open_id")
        """
        if not self._file_client:
            print("[Lark] 文件客户绔湭鍒濆鍖?)
            return

        try:
            # 上传图片获取 image_key
            image_key = self._file_client.upload_image(image_path)
            print(f"[Lark] 图片上传成功: {image_key}")

            # 鍙戦€佸浘Ƭ消鎭?            result = self._file_client.send_image_message(receive_id, receive_id_type, image_key)
            print(f"[Lark] ͼƬ鍙戦€佹垚鍔? {result.get('data', {}).get('message_id', '')}")

        except Exception as e:
            print(f"[Lark] 鍙戦€佸浘Ƭ异甯? {e}")

    async def _send_document(self, receive_id: str, file_path: str, receive_id_type: str = "chat_id"):
        """鍙戦€佹枃浠?
        Args:
            receive_id: 接收鏂?ID (chat_id 鎴?open_id)
            file_path: 文件璺緞
            receive_id_type: 接收ID类型 ("chat_id" 鎴?"open_id")
        """
        if not self._file_client:
            print("[Lark] 文件客户绔湭鍒濆鍖?)
            return

        try:
            # 上传文件获取 file_key
            file_key = self._file_client.upload_file(file_path)
            print(f"[Lark] 文件上传成功: {file_key}")

            # 鍙戦€佹枃件消鎭?            result = self._file_client.send_file_message(receive_id, receive_id_type, file_key)
            print(f"[Lark] 文件鍙戦€佹垚鍔? {result.get('data', {}).get('message_id', '')}")

        except Exception as e:
            print(f"[Lark] 鍙戦€佹枃件异甯? {e}")

    async def _send_audio(self, receive_id: str, receive_id_type: str, audio_path: str):
        """
        鍙戦€侀煶Ƶ消鎭紙ͨ过上传闊抽文件ʵ现锛?
        Args:
            receive_id: 接收鏂?ID (chat_id 鎴?open_id)
            receive_id_type: 接收ID类型 ("chat_id" 鎴?"open_id")
            audio_path: 闊抽文件鏈湴璺緞
        """
        if not self._file_client:
            print("[Lark] 文件客户绔湭鍒濆鍖?)
            return

        if not os.path.exists(audio_path):
            print(f"[Lark] 闊抽文件不存鍦? {audio_path}")
            return

        try:
            # 上传闊抽文件（ר用音Ƶ接口）
            file_key = self._file_client.upload_audio(audio_path)
            print(f"[Lark] 闊抽上传成功: {file_key}")

            # 鍙戦€侀煶Ƶ消鎭?            result = self._file_client.send_file_message(receive_id, receive_id_type, file_key)
            print(f"[Lark] 闊抽鍙戦€佹垚鍔? {result.get('data', {}).get('message_id', '')}")
        except Exception as e:
            print(f"[Lark] 鍙戦€侀煶Ƶ异甯? {e}")

    async def _send_tts_for_text(
        self,
        receive_id: str,
        receive_id_type: str,
        text: str,
        user_id: str,
    ):
        """
        合成文字涓鸿音并鍙戦€?
        Args:
            receive_id: 接收鏂?ID
            receive_id_type: 接收ID类型
            text: 要朗读的文字
            user_id: 用户 ID（用于获取音色偏好）
        """
        if not text or not text.strip():
            return

        if not tts_available():
            print("[Lark] TTS API 鏈厤缃?)
            return

        # 获取用户偏好音色
        voice = get_user_voice(user_id, "lark")

        # 限制鍗曟合成长度（Feishu 闊抽消Ϣ涓嶈澶暱锛?        MAX_TTS_LEN = 1000
        if len(text) > MAX_TTS_LEN:
            text = text[:MAX_TTS_LEN] + "。内容过长，已截鏂€?

        audio_path = text_to_speech(text, voice=voice)
        if audio_path and os.path.exists(audio_path):
            await self._send_audio(receive_id, receive_id_type, audio_path)
            # 清理临时文件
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
        处理 /tts 命令
        用法锛?          /tts          - 显ʾ当ǰ鐘舵€?          /tts on       - 寮€鍚音朗璇?          /tts off      - 关闭璇煶鏈楄
          /tts voice    - 查看鍙敤音ɫ
          /tts voice <name> - 切换音色
        """
        parts = text.strip().split()
        current = is_tts_enabled_for_user(user_id, "lark")
        current_voice = get_user_voice(user_id, "lark")

        if len(parts) == 1:
            # 显ʾ鐘舵€?            status = "寮€鍚? if current else "关闭"
            voice_desc = TTS_VOICES.get(current_voice, current_voice)
            await self._send_text(
                receive_id,
                receive_id_type,
                f"🎤 **璇煶鏈楄鐘舵€侊細** {status}\n"
                f"🎵 当前音色：{voice_desc}\n\n"
                f"**命令锛?*\n"
                f"鈥?`/tts on` - 寮€鍚湕读\n"
                f"鈥?`/tts off` - 关闭鏈楄\n"
                f"鈥?`/tts voice` - 查看音色列表\n"
                f"鈥?`/tts voice <name>` - 切换音色"
            )
            return

        sub = parts[1].lower()

        if sub == "on":
            set_user_ttsPreference(user_id, "lark", True, current_voice)
            await self._send_text(
                receive_id,
                receive_id_type,
                "鉁?璇煶鏈楄已开鍚紒回彫自动生鎴愯闊炽€?
            )
            return

        if sub == "off":
            set_user_ttsPreference(user_id, "lark", False, current_voice)
            await self._send_text(
                receive_id,
                receive_id_type,
                "🔇 璇煶鏈楄已关闂€?
            )
            return

        if sub == "voice":
            if len(parts) >= 3:
                # 切换音色
                voice_name = parts[2]
                if voice_name not in TTS_VOICES:
                    voice_list = "\n".join(f"  鈥?`{name}` - {desc}" for name, desc in TTS_VOICES.items())
                    await self._send_text(
                        receive_id,
                        receive_id_type,
                        f"鉂?鏈煡的音ɫ：`{voice_name}`\n\n鍙敤音ɫ：\n{voice_list}"
                    )
                    return
                set_user_ttsPreference(user_id, "lark", current, voice_name)
                await self._send_text(
                    receive_id,
                    receive_id_type,
                    f"鉁?音ɫ已切鎹负：`{voice_name}` - {TTS_VOICES[voice_name]}"
                )
            else:
                # 显示音色列表
                voice_list = "\n".join(f"  鈥?`{name}` - {desc}" for name, desc in TTS_VOICES.items())
                await self._send_text(
                    receive_id,
                    receive_id_type,
                    f"🎵 **鍙敤音ɫ（当ǰ：`{current_voice}`）：**\n\n{voice_list}\n\n"
                    f"切换音色：`/tts voice <name>`"
                )
            return

        await self._send_text(
            receive_id,
            receive_id_type,
            "鉂?鏈煡命令。用 `/tts` 查看甯姪銆?
        )

    def _load_conversation(self, user_id: str) -> list:
        """加载用户对话历ʷ（ͳ涓€会话锛?""
        messages = load_conversation(platform="lark", user_id=user_id)
        # 过滤鎺?system 消Ϣ（避免历ʷ数鎹崯鍧忓致的闂锛?        return [m for m in messages if m.get("role") != "system"]

    def _save_conversation(self, user_id: str, messages: list):
        """保存用户对话历ʷ到ͳ涓€会话"""
        save_conversation(messages, platform="lark", user_id=user_id)

    def _clear_conversation(self, user_id: str):
        """清空对话历史"""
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
        """后台压缩上下文任鍔?
        Args:
            user_id: 用户 ID
            receive_id: 接收鏂?ID
            receive_id_type: 接收ID类型 ("chat_id" 鎴?"open_id")
        """
        try:
            # 1. 鍙戦€佸帇缩开ʼ提绀?            await self._send_text(receive_id, receive_id_type,
                "🔄 **正在压缩上下鏂?..**\n\n"
                "📋 即将杩涜以下操作：\n"
                "鈥?分析并理解廰历ʷ\n"
                "鈥?提ȡ关键信Ϣ鍜岃点\n"
                "鈥?生成ѹ缩鎽樿\n\n"
                "⏱️ 棰勮闇€瑕?**1-2 分钟**锛岃绋嶅€?..\n\n"
                "💡 ѹ缩期间您可以继缁娇鐢紝任务会在后̨完成銆?
            )

            # 2. 加载对话历史
            messages = self._load_conversation(user_id)

            if not messages:
                await self._send_text(receive_id, receive_id_type,
                    "📝 **无廰历鍙?*\n\n"
                    "当ǰû有对话历ʷ鍙帇缂┿€?
                )
                return

            # 3. 保留鏈€近的消Ϣ（user 鏈€后һ鏉?+ assistant 鏈€后һ鏉?+ ϵͳ提ʾλ置ǰ的消Ϣ锛?            # 找到鏈€后һ涓?user 消Ϣ鍜?assistant 消Ϣ
            recent_user_idx = -1
            recent_asst_idx = -1
            for i in range(len(messages) - 1, -1, -1):
                if messages[i].get("role") == "user" and recent_user_idx == -1:
                    recent_user_idx = i
                elif messages[i].get("role") == "assistant" and recent_asst_idx == -1:
                    recent_asst_idx = i
                if recent_user_idx != -1 and recent_asst_idx != -1:
                    break

            # 闇€Ҫ保留的消Ϣ：最近的 user + assistant 消Ϣ瀵?            preserve_count = max(recent_user_idx, recent_asst_idx) + 1 if recent_user_idx != -1 and recent_asst_idx != -1 else len(messages)

            # 4. 调用 AI 杩涜鎽樿ѹ缩
            old_messages = messages[:-preserve_count] if preserve_count < len(messages) else []
            compress_prompt = self._build_compress_prompt(old_messages)
            print(f"[Lark] 压缩上下鏂? 总消鎭?{len(messages)}, 旧消鎭?{len(old_messages)}, prompt长度={len(compress_prompt)}")

            summary_done = False
            summary_text = ""

            if not compress_prompt:
                # û有旧消鎭渶Ҫѹ缂?                await self._send_text(receive_id, receive_id_type,
                    "📝 **上下文较鐭紝无需ѹ缩**\n\n"
                    "当ǰ对话历ʷ较少，无闇€ѹ缩銆?
                )
                return

            if not self.chat_handler:
                await self._send_text(receive_id, receive_id_type,
                    "鉂?**chat_handler 鏈厤缃?*\n\n"
                    "ѹ缩功能闇€Ҫ配缃?chat_handler銆?
                )
                return

            if compress_prompt and self.chat_handler:
                try:
                    # 构建鎽樿请求
                    summarize_messages = [
                        {"role": "system", "content": "你是涓€涓话历ʷѹ缩助鎵嬨€備綘的任务是将冗长的对话历ʷѹ缩成简洁的摘裬保留关閿俊鎭拰Ҫ点銆?},
                        {"role": "user", "content": compress_prompt}
                    ]

                    # 调用流ʽ handler 获ȡ鎽樿
                    async for chunk in self.chat_handler(summarize_messages):
                        if chunk.get("type") == "delta":
                            summary_text += chunk.get("content", "")

                    if summary_text:
                        summary_text = self._remove_thinking_tags(summary_text).strip()
                        summary_done = True
                except Exception as e:
                    print(f"[Lark] 鎽樿生成ʧ败: {e}")

            # 5. 更新对话历史
            if summary_done and summary_text:
                # 保留鏈€新的涓€对廰（user + assistant），将更早的历ʷ替换Ϊժ瑕?                new_messages = []

                # 添加鎽樿作Ϊ assistant 的ѹ缩消鎭?                new_messages.append({
                    "role": "assistant",
                    "content": f"【上下文ѹ缩摘衿\n\n{summary_text[:2000]}",
                    "_meta": {"platform": "lark", "user_id": user_id, "compressed": True}
                })

                # 添加保留的最杩戝璇?                if preserve_count > 0:
                    new_messages.extend(messages[-preserve_count:])

                # 保存压缩后的对话
                self._save_compressed_conversation(user_id, new_messages)

                await self._send_text(receive_id, receive_id_type,
                    "鉁?**上下文压缩完成！**\n\n"
                    f"📊 **压缩结果锛?*\n"
                    f"鈥?鍘熷消Ϣ数：{len(messages)} 鏉n"
                    f"鈥?ѹ缩后：1 条ժ瑕?+ {preserve_count} 条最近廰\n"
                    f"鈥?压缩比：绾?{int((1 - len(new_messages)/len(messages))*100)}%\n\n"
                    "🔄 您可以继缁话，上下文已精简銆?
                )
            else:
                # û有成功摘裬但已经等待了һ段ʱ间，给用户反棣?                await self._send_text(receive_id, receive_id_type,
                    "鈴?**压缩任务已超鏃?*\n\n"
                    "由于鎽樿生成超ʱ，上下文鏈ѹ缩。\n"
                    "您可以稍后重试，或使鐢?`/new` 新建对话銆?
                )

        except Exception as e:
            print(f"[Lark] 压缩上下文异甯? {e}")
            await self._send_text(receive_id, receive_id_type, f"鉂?**压缩失败**：{str(e)[:100]}")

    def _build_compress_prompt(self, messages: list) -> str:
        """构建压缩提示"""
        if not messages:
            return ""

        # 将消鎭牸ʽ化Ϊ文鏈?        formatted = []
        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            if content:
                role_name = {"user": "用户", "assistant": "助手", "system": "系统"}.get(role, role)
                formatted.append(f"**{role_name}锛?*\n{content[:500]}")

        if not formatted:
            return ""

        separator = "=" * 50
        prompt = f"""请将以下对话历ʷѹ缩成简洁的摘裬保留关閿俊鎭拰Ҫ点锛?
---
{separator.join(formatted)}
---

ѹ缩Ҫ求锛?1. 提ȡ对话的主Ҫ话题和鐩爣
2. 记¼閲嶈的结论和决定
3. 保留关键的用户偏好和信息
4. ʹ用绠€洁的璇█，不超过 500 瀛?
请ֱ接输出ѹ缩后的ժҪ，不需Ҫ解閲娿€?""

        return prompt

    def _save_compressed_conversation(self, user_id: str, messages: list):
        """保存压缩后的对话历史"""
        conv_file = DATA_DIR / "conversation.json"
        try:
            all_messages = []
            if conv_file.exists():
                all_messages = json.loads(conv_file.read_text(encoding="utf-8"))

            # 移除该用户的旧消鎭?            all_messages = [m for m in all_messages
                          if m.get("_meta", {}).get("user_id") != user_id
                          or m.get("_meta", {}).get("platform") != "lark"]

            # 添加压缩后的消息
            all_messages.extend(messages)

            # 保留鏈€杩?200 鏉?            all_messages = all_messages[-200:]

            conv_file.write_text(json.dumps(all_messages, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"[Lark] 保存压缩对话失败: {e}")



