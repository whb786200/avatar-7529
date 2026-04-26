""""
椋炰功(Lark) Bot 闆嗘垚 - 闀胯繛鎺ユā寮忥紝浣跨敤浜や簰寮忓崱鐗?""""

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
    """"
    椋炰功鏂囦欢鍙戦佸鎴风 - 鍩轰簬 HTTP API 瀹炵幇锛屾敮鎸?token 缂撳瓨

    鏂囨。: https://open.feishu.cn/document/uAjLw4CM/ukTMukTMukTM/reference/im-v1/file/upload
    """"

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
        """"
        上传音频文件，获取 file_key

        使用 im/v1/media/upload_all 接口，file_type=audio
        Feishu 会将其作为语音消息处理
        Args:
            audio_path: 音频文件本地路径（.mp3/.m4a/.wav）
        Returns:
            file_key 字符串
        """"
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
        """JSON 请求头"""
        return {
            "Authorization": f"Bearer {self._get_tenant_access_token()}",
            "Content-Type": "application/json",
        }

    def upload_file(self, file_path: str) -> str:
        """"
        涓婁紶鏅氭枃浠讹紝鑾峰彇 file_key

        閫傜敤浜? PDF銆乄ord銆丒xcel銆乑IP銆侀煶棰戙佽棰?绛?
        Args:
            file_path: 鏂囦欢鏈湴璺緞

        Returns:
            file_key 瀛楃涓?        """"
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
        """"
        涓婁紶鍥剧墖锛岃幏鍙?image_key

        閫傜敤浜? JPG銆丳NG銆丟IF銆乄ebP 绛?
        Args:
            image_path: 鍥剧墖鏈湴璺緞

        Returns:
            image_key 瀛楃涓?        """"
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
        """"
        鍙戦佹枃浠舵秷鎭?
        Args:
            receive_id: 鎺ユ敹鏂?ID (chat_id 鎴?open_id)
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴?"open_id")
            file_key: 鏂囦欢 key

        Returns:
            API 鍝嶅簲
        """"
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
            raise RuntimeError(f"鍙戦佹枃浠舵秷鎭け璐? {data}")

        return data

    def send_image_message(self, receive_id: str, receive_id_type: str, image_key: str) -> dict:
        """"
        鍙戦佸浘鐗囨秷鎭?
        Args:
            receive_id: 鎺ユ敹鏂?ID (chat_id 鎴?open_id)
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴?"open_id")
            image_key: 鍥剧墖 key

        Returns:
            API 鍝嶅簲
        """"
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
            raise RuntimeError(f"鍙戦佸浘鐗囨秷鎭け璐? {data}")

        return data

    def send_text_message(self, receive_id: str, receive_id_type: str, text: str) -> dict:
        """"
        鍙戦佹枃鏈秷鎭?
        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷
            text: 鏂囨湰鍐呭

        Returns:
            API 鍝嶅簲
        """"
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
            raise RuntimeError(f"鍙戦佹枃鏈秷鎭け璐? {data}")

        return data

    def download_message_resource(self, message_id: str, file_key: str, file_type: str = "image") -> Optional[bytes]:
        """"
        涓嬭浇娑堟伅涓殑璧勬簮锛堝浘鐗囥佹枃浠剁瓑锛?
        Args:
            message_id: 娑堟伅 ID
            file_key: 鏂囦欢 key
            file_type: 璧勬簮绫诲瀷 (image/file/audio/video)

        Returns:
            鏂囦欢浜岃繘鍒跺唴瀹癸紝澶辫触杩斿洖 None
        """"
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
    """椋炰功鏈哄櫒浜猴紝闀胯繛鎺ユā寮忥紝浣跨敤浜や簰寮忓崱鐗?"""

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
        """鍚姩椋炰功鏈哄櫒浜?"""
        if not LARK_AVAILABLE:
            print("[Lark] lark-oapi 鏈畨瑁咃紝璺宠繃")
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

            # 鍒濆鍖栨枃浠跺彂閫佸鎴风
            self._file_client = FeishuFileClient(self.app_id, self.app_secret)

            self._task = asyncio.create_task(self._run_ws())
            self._enabled = True
            print(f"[Lark] 鏈哄櫒浜哄凡鍚姩 (AppID: {self.app_id[:8]}...)")

        except Exception as e:
            print(f"[Lark] 鍚姩澶辫触: {e}")

    async def stop(self):
        """鍋滄鏈哄櫒浜?"""
        if self._task and self._enabled:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._enabled = False
            print("[Lark] 鏈哄櫒浜哄凡鍋滄")

    async def _run_ws(self):
        """杩愯 WebSocket 闀胯繛鎺?"""
        try:
            def on_message(data):
                try:
                    asyncio.create_task(self._handle_ws_event(data))
                except Exception as e:
                    print(f"[Lark] 娑堟伅澶勭悊閿欒: {e}")

            def on_message_recalled(data):
                try:
                    asyncio.create_task(self._handle_ws_event(data))
                except Exception as e:
                    print(f"[Lark] 娑堟伅鎾ゅ洖澶勭悊閿欒: {e}")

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
            print(f"[Lark] WebSocket 杩愯澶辫触: {e}")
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
            print(f"[Lark] 浜嬩欢澶勭悊閿欒: {e}")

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

        # 纭畾鍙戦佺洰鏍囷細缇よ亰鐢?chat_id锛岀淇＄敤 open_id
        if chat_type == "p2p":
            receive_id = sender
            receive_id_type = "open_id"
        else:
            receive_id = chat_id
            receive_id_type = "chat_id"

        # 澶勭悊鏂囦欢娑堟伅锛堝浘鐗囥佹枃妗ｇ瓑锛?        if msg_type in ("file", "image", "audio", "video") and not text:
            await self._handle_file_message(receive_id, receive_id_type, msg_type, content, sender, message_id)
            return

        # 澶勭悊 text 绫诲瀷鐨勫浘鐗?鏂囦欢娑堟伅锛堥涔︽妸鍥剧墖浣滀负 text 娑堟伅鍙戦侊紝鍐呭鍚?image_key/file_key锛?        if msg_type == "text" and content:
            if "image_key" in content:
                await self._handle_file_message(receive_id, receive_id_type, "image", content, sender, message_id)
                return
            if "file_key" in content:
                await self._handle_file_message(receive_id, receive_id_type, "file", content, sender, message_id)
                return

        # 蹇界暐闈炴枃鏈秷鎭紙闄ら潪鏄枃浠讹級
        if not text:
            print(f"[Lark] 鏀跺埌鏈煡娑堟伅绫诲瀷: msg_type={msg_type}, content={content}")
            return

        # 澶勭悊鍛戒护
        if text == "/new":
            self._clear_conversation(sender)
            await self._send_text(receive_id, receive_id_type, "✅ 已新建对话")
            return

        if text in ["/help", "甯姪"]:
            card = self._build_help_card()
            await self._send_card(receive_id, receive_id_type, card)
            return

        if text in ["/压缩上下文", "/compress"]:
            # 鍚姩鍚庡彴鍘嬬缉浠诲姟
            asyncio.create_task(self._compress_context_task(sender, receive_id, receive_id_type))
            return

        if text == "/evolve":
            # 鍚姩杩涘寲妯″紡
            from im_integration.evolution import evolution_manager
            if evolution_manager.active:
                await self._send_text(receive_id, receive_id_type, "宸茬粡鍦ㄨ繘鍖栨ā寮忎腑锛屽彂閫佷换鎰忔秷鎭鍑?)"
                return
            result = await evolution_manager.start("lark", sender)
            await self._send_text(receive_id, receive_id_type, result)
            return

        # /tts 鍛戒护 - 寮鍚?鍏抽棴璇煶鏈楄
        if text.startswith("/tts"):
            await self._handle_tts_command(text, sender, receive_id, receive_id_type)
            return

        # 妫鏌ユ槸鍚﹂渶瑕佹墦鏂繘鍖栨ā寮?        from im_integration.evolution import evolution_manager
        if evolution_manager.active and evolution_manager._platform == "lark" and evolution_manager._user_id == sender:
            result = await evolution_manager.stop()
            await self._send_text(receive_id, receive_id_type, f"宸查鍑鸿繘鍖栨ā寮忋倇result}")
            # 缁х画澶勭悊鐢ㄦ埛娑堟伅

        # 鍔犺浇瀵硅瘽鍘嗗彶
        messages = self._load_conversation(sender)

        # 鍦ㄦ秷鎭紑澶存彃鍏ョ敤鎴蜂俊鎭紙渚?chat_stream_handler 妫娴嬪钩鍙帮級
        messages.insert(0, {
            "role": "system",
            "content": f"[鐢ㄦ埛淇℃伅] platform=lark, user_id={sender}"
        })

        messages.append({"role": "user", "content": text})

        # 璁剧疆鍏ㄥ眬骞冲彴淇℃伅锛堜緵 tools.py 涓殑瀹氭椂浠诲姟绛夊伐鍏蜂娇鐢級
        from core.tools import set_current_user
        set_current_user("lark", sender)

        # 娴佸紡澶勭悊 - 浣跨敤鏂囨湰娑堟伅杩涜娴佸紡鏇存柊
        full_response = ""
        thinking_content = []
        current_tool = None
        streaming_msg_id = None  # 鏂囨湰娑堟伅 ID锛岀敤浜庢洿鏂?        last_update_time = 0
        update_interval = 1.5  # 1.5绉掓洿鏂颁竴娆?        tool_call_msg_id = None  # 宸ュ叿璋冪敤娑堟伅 ID

        try:
            # 1. 鍏堝垱寤哄垵濮嬫枃鏈秷鎭?            print(f"[Lark] 鍒涘缓娴佸紡娑堟伅, receive_id={receive_id}, type={receive_id_type}")
            streaming_msg_id = await self._send_text(receive_id, receive_id_type, "姝ｅ湪鎬濊?..")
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
                            print(f"[Lark] 鏇存柊娑堟伅, 鍐呭闀垮害={len(display_text)}")
                            await self._update_text_message(streaming_msg_id, display_text + "\n\n鎬濊冧腑...")
                        last_update_time = current_time

                elif chunk_type == "tool_call":
                    tool_name = chunk.get("name", "")
                    current_tool = tool_name
                    thinking_content.append(f"璋冪敤宸ュ叿: {tool_name}")

                    # 宸ュ叿璋冪敤鏃舵洿鏂版秷鎭?                    if streaming_msg_id:
                        display_text = self._remove_thinking_tags(full_response)
                        update_text = (display_text[-1500:] if len(display_text) > 1500 else display_text) if display_text else ""
                        update_text += f"\n\n浣跨敤宸ュ叿: {tool_name}..."
                        await self._update_text_message(streaming_msg_id, update_text)

                elif chunk_type == "tool_result":
                    result_content = str(chunk.get("result", ""))
                    print(f"[Lark] 宸ュ叿缁撴灉: {result_content[:200]}")

                    # 妫娴?send_to_lark 宸ュ叿杩斿洖鐨?[LARK_FILE:xxx] 鏍囪
                    lark_file_match = re.search(r'\[LARK_FILE:([^\]]+)\]', result_content)
                    if lark_file_match:
                        file_path = lark_file_match.group(1)
                        await self._send_file(receive_id, receive_id_type, file_path)

                    thinking_content.append("宸ュ叿鎵ц瀹屾垚")
                    current_tool = None

                    # 宸ュ叿缁撴灉鍚庢洿鏂版秷鎭?                    if streaming_msg_id:
                        display_text = self._remove_thinking_tags(full_response)
                        update_text = (display_text[-1500:] if len(display_text) > 1500 else display_text) if display_text else ""
                        update_text += "\n\n宸ュ叿鎵ц瀹屾垚锛岀户缁濊?.."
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

            # 3. 鏈缁堢粨鏋?- 鍙戦佺粨鏋滃崱鐗?            print(f"[Lark] 娴佸紡澶勭悊瀹屾垚")
            final_display = self._remove_thinking_tags(full_response)

            # 鍙戦佺粨鏋滃崱鐗?            result_card = self._build_result_card(
                final_display,
                thinking_content,
                None,
                "green"
            )
            await self._send_card(receive_id, receive_id_type, result_card)

            # 濡傛灉鐢ㄦ埛寮鍚簡 TTS锛岃嚜鍔ㄥ悎鎴愯闊冲彂閫?            if is_tts_enabled_for_user(sender, "lark") and final_display:
                asyncio.create_task(
                    self._send_tts_for_text(receive_id, receive_id_type, final_display, sender)
                )

            # 鍒犻櫎涓棿鐨勬祦寮忔秷鎭?            if streaming_msg_id:
                try:
                    from lark_oapi.api.im.v1 import DeleteMessageRequest
                    delete_request = DeleteMessageRequest.builder() \
                        .message_id(streaming_msg_id) \
                        .build()
                    self.client.im.v1.message.delete(delete_request)
                    print(f"[Lark] 鍒犻櫎涓棿娑堟伅鎴愬姛")
                except Exception as e:
                    print(f"[Lark] 鍒犻櫎涓棿娑堟伅澶辫触: {e}")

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
        print(f"[Lark] 楠岃瘉淇濆瓨: 鍔犺浇鍒?{len(saved)} 鏉℃秷鎭?)"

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
                print(f"[Lark] 娑堟伅琚挙鍥? message_id={msg_id}, 鎿嶄綔鑰?{operator_id}")
        except Exception as e:
            print(f"[Lark] 澶勭悊鎾ゅ洖娑堟伅寮傚父: {e}")

    async def _handle_file_message(self, receive_id: str, receive_id_type: str, msg_type: str, content: dict, sender: str, message_id: str = ""):
        """澶勭悊鐢ㄦ埛鍙戦佺殑鏂囦欢娑堟伅"

        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷
            msg_type: 娑堟伅绫诲瀷 (file/image/audio/video)
            content: 娑堟伅鍐呭
            sender: 鍙戦佽?open_id
            message_id: 娑堟伅 ID锛岀敤浜庝笅杞借祫婧?        """"
        try:
            print(f"[Lark] 鏀跺埌鏂囦欢娑堟伅: type={msg_type}, receive_id={receive_id}, message_id={message_id}")

            # 鎻愬彇鏂囦欢 key锛堝浘鐗囨秷鎭敤 image_key锛屾櫘閫氭枃浠剁敤 file_key锛?            file_key = content.get("file_key", "") or content.get("image_key", "")
            if not file_key:
                print(f"[Lark] 鏂囦欢娑堟伅缂哄皯 file_key, content={content}")
                return

            # 涓嬭浇鏂囦欢鍒版湰鍦?            local_file_path = None
            if message_id and self._file_client:
                try:
                    file_bytes = self._file_client.download_message_resource(message_id, file_key, msg_type)
                    if file_bytes:
                        # 纭畾鏂囦欢鎵╁睍鍚?                        ext = "bin"
                        if msg_type == "image":
                            # 灏濊瘯鏍规嵁 image_key 鍒ゆ柇绫诲瀷锛岄粯璁?png
                            ext = "png"
                        elif msg_type == "file":
                            ext = "bin"
                        elif msg_type == "audio":
                            ext = "mp3"
                        elif msg_type == "video":
                            ext = "mp4"

                        # 淇濆瓨鍒?data/2222 鐩綍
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

            # 鍦ㄦ秷鎭紑澶存彃鍏ョ敤鎴蜂俊鎭紙渚?chat_stream_handler 妫娴嬪钩鍙帮級
            messages.insert(0, {
                "role": "system",
                "content": f"[鐢ㄦ埛淇℃伅] platform=lark, user_id={sender}"
            })

            # 鏋勫缓鏂囦欢鎻忚堪锛堝鏋滄槸鍥剧墖涓斿凡涓嬭浇锛岄檮涓婃湰鍦拌矾寰勪緵澶氭ā鎬佸鐞嗭級
            if local_file_path and msg_type == "image":
                file_desc = f"[鐢ㄦ埛鍙戦佷簡鍥剧墖锛屾湰鍦拌矾寰? {local_file_path}]"
            elif local_file_path:
                file_desc = f"[鐢ㄦ埛鍙戦佷簡 {msg_type} 鏂囦欢锛屾湰鍦拌矾寰? {local_file_path}]"
            else:
                file_desc = f"[鐢ㄦ埛鍙戦佷簡 {msg_type} 鏂囦欢锛宖ile_key={file_key}]"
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

                print(f"[Lark] 寮濮嬭皟鐢?chat_handler, messages 鏁伴噺={len(messages)}")

                # 2. 娴佸紡澶勭悊鍝嶅簲
                async for chunk in self.chat_handler(messages, user_id=sender, user_name=sender):
                    chunk_type = chunk.get("type")
                    if chunk_type == "delta":
                        delta = chunk.get("content", "")
                        full_response += delta
                        self._extract_thinking(delta, thinking_content)

                # 3. 鍙戦佺粨鏋?                final_display = self._remove_thinking_tags(full_response)
                result_card = self._build_result_card(
                    final_display if final_display else "鏂囦欢宸叉敹鍒?,"
                    thinking_content,
                    None,
                    "green"
                )
                await self._send_card(receive_id, receive_id_type, result_card)

                # 鍒犻櫎涓棿娑堟伅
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
            messages.append({"role": "assistant", "content": full_response or "鏂囦欢宸叉敹鍒?})"
            self._save_conversation(sender, messages[-20:])

        except Exception as e:
            print(f"[Lark] 澶勭悊鏂囦欢娑堟伅澶辫触: {e}")

    def _extract_thinking(self, text: str, thinking_content: list):
        """鎻愬彇鎬濊冩爣绛惧唴瀹?"""
        # 鎻愬彇 <result>...</result>
        for match in re.finditer(r'<result>([\s\S]*?)</result>', text):
            content = match.group(1).strip()
            if content:
                thinking_content.append(content)
        # 鎻愬彇 <thinking>...</thinking>
        for match in re.finditer(r'<thinking>([\s\S]*?)</thinking>', text):
            content = match.group(1).strip()
            if content:
                thinking_content.append(content)
        # 鎻愬彇 <think>...</think> ( Anthropic 鏍煎紡)
        for match in re.finditer(r'<think>([\s\S]*?)</think>', text):
            content = match.group(1).strip()
            if content:
                thinking_content.append(content)

    def _build_streaming_card(self, content: str, thinking: list, tool_name: str = None, header_color: str = "blue") -> dict:
        """鏋勫缓娴佸紡杈撳嚭鍗＄墖锛堢畝鍖栫増锛屽吋瀹归涔︼級"""
        main_content = self._remove_thinking_tags(content)

        elements = []

        # 鐘舵佹爮
        if tool_name:
            status_text = f"浣跨敤宸ュ叿: {tool_name}"
        elif content:
            status_text = "鐢熸垚鍥炵瓟涓?.."
        else:
            status_text = "姝ｅ湪鎬濊?.."
        elements.append({
            "tag": "div",
            "text": {
                "tag": "lark_md",
                "content": status_text
            }
        })

        # 涓诲唴瀹?- 闄愬埗鍦?2000 瀛楃浠ュ唴
        if main_content.strip():
            display_content = main_content[:2000]
            if len(main_content) > 2000:
                display_content += "\n\n(鍐呭杩囬暱宸叉埅鏂?"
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
                "title": {"tag": "plain_text", "content": "AI 鎬濊冧腑"},
                "template": header_color
            },
            "elements": elements
        }

    def _build_result_card(self, content: str, thinking: list, tool_name: str = None, header_color: str = "green") -> dict:
        """鏋勫缓缁撴灉鍗＄墖锛堢畝鍖栫増锛屽吋瀹归涔︼級"""
        main_content = self._remove_thinking_tags(content)

        elements = []

        # 鎴愬姛鐘舵?        if tool_name:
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

        # 涓诲唴瀹?- 闄愬埗鍦?2500 瀛楃浠ュ唴
        if main_content.strip():
            display_content = main_content[:2500]
            if len(main_content) > 2500:
                display_content += "\n\n(鍐呭杩囬暱宸叉埅鏂?"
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
        """鏋勫缓甯姪鍗＄墖锛堢畝鍖栫増锛?"""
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
                        "content": "**娆㈣繋浣跨敤 1052 AI 鍔╃悊锛?*\n\n鐩存帴鍙戦佹秷鎭紑濮嬪璇濓紝鏀寔锛歕n\n- 鏂囧瓧瀵硅瘽\n- 鍥剧墖鍒嗘瀽\n- 鏂囦欢澶勭悊\n- 宸ュ叿璋冪敤"
                    }
                },
                {"tag": "hr"},
                {
                    "tag": "div",
                    "text": {
                        "tag": "lark_md",
                        "content": "**鍛戒护锛?*\n\n- /new - 鏂板缓瀵硅瘽\n- /compress - 鍘嬬缉瀵硅瘽鍘嗗彶\n- /evolve - 寮鍚繘鍖栨ā寮廫n- /help - 鏄剧ず甯姪"
                    }
                }
            ]
        }

    def _remove_thinking_tags(self, text: str) -> str:
        """绉婚櫎鎬濊冩爣绛?"""
        text = re.sub(r'<result>[\s\S]*?</result>', '', text)
        text = re.sub(r'<thinking>[\s\S]*?</thinking>', '', text)
        text = re.sub(r'<think>[\s\S]*?</think>', '', text)
        return text.strip()

    async def _send_card(self, receive_id: str, receive_id_type: str = "chat_id", card: dict = None) -> str:
        """鍙戦佸崱鐗囨秷鎭?"
        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴?"open_id")
            card: 鍗＄墖鍐呭 dict锛屽鏋滀负 None 鍒欏彂閫侀粯璁ゆ濊冨崱鐗?        """"
        if card is None:
            card = self._build_streaming_card("馃挱 姝ｅ湪鎬濊?..", [], "blue")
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
                print(f"[Lark] 鍙戦佸崱鐗囧け璐? {response.msg}")
                return ""

        except Exception as e:
            print(f"[Lark] 鍙戦佸崱鐗囧紓甯? {e}")
            return ""

    async def _update_card(self, message_id: str, card: dict):
        """鏇存柊鍗＄墖锛堥氳繃鍒犻櫎+閲嶅缓瀹炵幇锛?"""
        if not message_id:
            return False

        try:
            # 1. 鍒犻櫎鏃у崱鐗?            from lark_oapi.api.im.v1 import DeleteMessageRequest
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
                text = text[:3000] + "\n...(鍐呭宸叉埅鏂?"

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
        """鍙戦佺函鏂囨湰娑堟伅"

        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴?"open_id")
            text: 鏂囨湰鍐呭
        """"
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
                print(f"[Lark] 鍙戦佹枃鏈け璐? {response.msg}")
                return ""

        except Exception as e:
            print(f"[Lark] 鍙戦佹枃鏈紓甯? {e}")
            return ""

    async def _send_file(self, receive_id: str, receive_id_type: str, file_path: str):
        """鍙戦佹枃浠?"
        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴?"open_id")
            file_path: 鏂囦欢璺緞锛堟潵鑷伐鍏疯繑鍥炵殑 [LARK_FILE:xxx] 鏍煎紡锛?        """"
        if not file_path:
            return

        # 澶勭悊鏂囦欢璺緞 - 鏉ヨ嚜 send_to_lark 宸ュ叿鐨勮矾寰勬牸寮?        if file_path.startswith("/files/"):
            # 鏉ヨ嚜 URL 鐨勬枃浠惰矾寰? /files/xxx
            local_path = str(DATA_DIR / "1111" / file_path[8:])
        elif file_path.startswith("data/1111/"):
            # 鏉ヨ嚜 send_to_lark 宸ュ叿鐨勮矾寰? data/1111/xxx
            # "data/1111/" 鏄?11 涓瓧绗︼紝绱㈠紩 11 鍙婁箣鍚庢槸鏂囦欢鍚?            local_path = str(DATA_DIR / "1111" / file_path[11:])
        elif file_path.startswith("data/1111"):
            # 杈圭紭鎯呭喌: data/1111xxx (鏃犳枩鏉?
            local_path = str(DATA_DIR / "1111" / file_path[10:])
        elif not os.path.isabs(file_path):
            # 鍏朵粬鐩稿璺緞
            local_path = str(DATA_DIR / "1111" / file_path)
        else:
            local_path = file_path

        local_path = os.path.normpath(local_path)

        print(f"[Lark] 鍑嗗鍙戦佹枃浠? {local_path}")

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
            print(f"[Lark] 鍙戦佹枃浠跺け璐? {e}")

    async def _send_image(self, receive_id: str, image_path: str, receive_id_type: str = "chat_id"):
        """鍙戦佸浘鐗?"
        Args:
            receive_id: 鎺ユ敹鏂?ID (chat_id 鎴?open_id)
            image_path: 鍥剧墖璺緞
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴?"open_id")
        """"
        if not self._file_client:
            print("[Lark] 鏂囦欢瀹㈡埛绔湭鍒濆鍖?)"
            return

        try:
            # 涓婁紶鍥剧墖鑾峰彇 image_key
            image_key = self._file_client.upload_image(image_path)
            print(f"[Lark] 鍥剧墖涓婁紶鎴愬姛: {image_key}")

            # 鍙戦佸浘鐗囨秷鎭?            result = self._file_client.send_image_message(receive_id, receive_id_type, image_key)
            print(f"[Lark] 鍥剧墖鍙戦佹垚鍔? {result.get('data', {}).get('message_id', '')}")

        except Exception as e:
            print(f"[Lark] 鍙戦佸浘鐗囧紓甯? {e}")

    async def _send_document(self, receive_id: str, file_path: str, receive_id_type: str = "chat_id"):
        """鍙戦佹枃浠?"
        Args:
            receive_id: 鎺ユ敹鏂?ID (chat_id 鎴?open_id)
            file_path: 鏂囦欢璺緞
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴?"open_id")
        """"
        if not self._file_client:
            print("[Lark] 鏂囦欢瀹㈡埛绔湭鍒濆鍖?)"
            return

        try:
            # 涓婁紶鏂囦欢鑾峰彇 file_key
            file_key = self._file_client.upload_file(file_path)
            print(f"[Lark] 鏂囦欢涓婁紶鎴愬姛: {file_key}")

            # 鍙戦佹枃浠舵秷鎭?            result = self._file_client.send_file_message(receive_id, receive_id_type, file_key)
            print(f"[Lark] 鏂囦欢鍙戦佹垚鍔? {result.get('data', {}).get('message_id', '')}")

        except Exception as e:
            print(f"[Lark] 鍙戦佹枃浠跺紓甯? {e}")

    async def _send_audio(self, receive_id: str, receive_id_type: str, audio_path: str):
        """"
        鍙戦侀煶棰戞秷鎭紙閫氳繃涓婁紶闊抽鏂囦欢瀹炵幇锛?
        Args:
            receive_id: 鎺ユ敹鏂?ID (chat_id 鎴?open_id)
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴?"open_id")
            audio_path: 闊抽鏂囦欢鏈湴璺緞
        """"
        if not self._file_client:
            print("[Lark] 鏂囦欢瀹㈡埛绔湭鍒濆鍖?)"
            return

        if not os.path.exists(audio_path):
            print(f"[Lark] 闊抽鏂囦欢涓嶅瓨鍦? {audio_path}")
            return

        try:
            # 涓婁紶闊抽鏂囦欢锛堜笓鐢ㄩ煶棰戞帴鍙ｏ級
            file_key = self._file_client.upload_audio(audio_path)
            print(f"[Lark] 闊抽涓婁紶鎴愬姛: {file_key}")

            # 鍙戦侀煶棰戞秷鎭?            result = self._file_client.send_file_message(receive_id, receive_id_type, file_key)
            print(f"[Lark] 闊抽鍙戦佹垚鍔? {result.get('data', {}).get('message_id', '')}")
        except Exception as e:
            print(f"[Lark] 鍙戦侀煶棰戝紓甯? {e}")

    async def _send_tts_for_text(
        self,
        receive_id: str,
        receive_id_type: str,
        text: str,
        user_id: str,
    ):
        """"
        鍚堟垚鏂囧瓧涓鸿闊冲苟鍙戦?
        Args:
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷
            text: 瑕佹湕璇荤殑鏂囧瓧
            user_id: 鐢ㄦ埛 ID锛堢敤浜庤幏鍙栭煶鑹插亸濂斤級
        """"
        if not text or not text.strip():
            return

        if not tts_available():
            print("[Lark] TTS API 鏈厤缃?)"
            return

        # 鑾峰彇鐢ㄦ埛鍋忓ソ闊宠壊
        voice = get_user_voice(user_id, "lark")

        # 闄愬埗鍗曟鍚堟垚闀垮害锛團eishu 闊抽娑堟伅涓嶈澶暱锛?        MAX_TTS_LEN = 1000
        if len(text) > MAX_TTS_LEN:
            text = text[:MAX_TTS_LEN] + "銆傚唴瀹硅繃闀匡紝宸叉埅鏂?"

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
        """"
        澶勭悊 /tts 鍛戒护
        鐢ㄦ硶锛?          /tts          - 鏄剧ず褰撳墠鐘舵?          /tts on       - 寮鍚闊虫湕璇?          /tts off      - 鍏抽棴璇煶鏈楄
          /tts voice    - 鏌ョ湅鍙敤闊宠壊
          /tts voice <name> - 鍒囨崲闊宠壊
        """"
        parts = text.strip().split()
        current = is_tts_enabled_for_user(user_id, "lark")
        current_voice = get_user_voice(user_id, "lark")

        if len(parts) == 1:
            # 鏄剧ず鐘舵?            status = "寮鍚? if current else "鍏抽棴""
            voice_desc = TTS_VOICES.get(current_voice, current_voice)
            await self._send_text(
                receive_id,
                receive_id_type,
                f"馃帳 **璇煶鏈楄鐘舵侊細** {status}\n"
                f"馃幍 褰撳墠闊宠壊锛歿voice_desc}\n\n"
                f"**鍛戒护锛?*\n"
                f"鈥?`/tts on` - 寮鍚湕璇籠n"
                f"鈥?`/tts off` - 鍏抽棴鏈楄\n"
                f"鈥?`/tts voice` - 鏌ョ湅闊宠壊鍒楄〃\n"
                f"鈥?`/tts voice <name>` - 鍒囨崲闊宠壊"
            )
            return

        sub = parts[1].lower()

        if sub == "on":
            set_user_ttsPreference(user_id, "lark", True, current_voice)
            await self._send_text(
                receive_id,
                receive_id_type,
                "鉁?璇煶鏈楄宸插紑鍚紒鍥炲灏嗚嚜鍔ㄧ敓鎴愯闊炽?"
            )
            return

        if sub == "off":
            set_user_ttsPreference(user_id, "lark", False, current_voice)
            await self._send_text(
                receive_id,
                receive_id_type,
                "馃攪 璇煶鏈楄宸插叧闂?"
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
                        f"鉂?鏈煡鐨勯煶鑹诧細`{voice_name}`\n\n鍙敤闊宠壊锛歕n{voice_list}"
                    )
                    return
                set_user_ttsPreference(user_id, "lark", current, voice_name)
                await self._send_text(
                    receive_id,
                    receive_id_type,
                    f"鉁?闊宠壊宸插垏鎹负锛歚{voice_name}` - {TTS_VOICES[voice_name]}"
                )
            else:
                # 鏄剧ず闊宠壊鍒楄〃
                voice_list = "\n".join(f"  鈥?`{name}` - {desc}" for name, desc in TTS_VOICES.items())
                await self._send_text(
                    receive_id,
                    receive_id_type,
                    f"馃幍 **鍙敤闊宠壊锛堝綋鍓嶏細`{current_voice}`锛夛細**\n\n{voice_list}\n\n"
                    f"鍒囨崲闊宠壊锛歚/tts voice <name>`"
                )
            return

        await self._send_text(
            receive_id,
            receive_id_type,
            "鉂?鏈煡鍛戒护銆傜敤 `/tts` 鏌ョ湅甯姪銆?"
        )

    def _load_conversation(self, user_id: str) -> list:
        """鍔犺浇鐢ㄦ埛瀵硅瘽鍘嗗彶锛堢粺涓浼氳瘽锛?"""
        messages = load_conversation(platform="lark", user_id=user_id)
        # 杩囨护鎺?system 娑堟伅锛堥伩鍏嶅巻鍙叉暟鎹崯鍧忓鑷寸殑闂锛?        return [m for m in messages if m.get("role") != "system"]

    def _save_conversation(self, user_id: str, messages: list):
        """淇濆瓨鐢ㄦ埛瀵硅瘽鍘嗗彶鍒扮粺涓浼氳瘽"""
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
        """鍚庡彴鍘嬬缉涓婁笅鏂囦换鍔?"
        Args:
            user_id: 鐢ㄦ埛 ID
            receive_id: 鎺ユ敹鏂?ID
            receive_id_type: 鎺ユ敹ID绫诲瀷 ("chat_id" 鎴?"open_id")
        """"
        try:
            # 1. 鍙戦佸帇缂╁紑濮嬫彁绀?            await self._send_text(receive_id, receive_id_type,
                "馃攧 **姝ｅ湪鍘嬬缉涓婁笅鏂?..**\n\n"
                "馃搵 鍗冲皢杩涜浠ヤ笅鎿嶄綔锛歕n"
                "鈥?鍒嗘瀽骞剁悊瑙ｅ璇濆巻鍙瞈n"
                "鈥?鎻愬彇鍏抽敭淇℃伅鍜岃鐐筡n"
                "鈥?鐢熸垚鍘嬬缉鎽樿\n\n"
                "鈴憋笍 棰勮闇瑕?**1-2 鍒嗛挓**锛岃绋嶅?..\n\n"
                "💡 AI压缩任务已在后台启动，完成后自动更新上下文。\n"
            )

            # 2. 鍔犺浇瀵硅瘽鍘嗗彶
            messages = self._load_conversation(user_id)

            if not messages:
                await self._send_text(receive_id, receive_id_type,
                    "馃摑 **鏃犲璇濆巻鍙?*\n\n"
                    "褰撳墠娌℃湁瀵硅瘽鍘嗗彶鍙帇缂┿?"
                )
                return

            # 3. 淇濈暀鏈杩戠殑娑堟伅锛坲ser 鏈鍚庝竴鏉?+ assistant 鏈鍚庝竴鏉?+ 绯荤粺鎻愮ず浣嶇疆鍓嶇殑娑堟伅锛?            # 鎵惧埌鏈鍚庝竴涓?user 娑堟伅鍜?assistant 娑堟伅
            recent_user_idx = -1
            recent_asst_idx = -1
            for i in range(len(messages) - 1, -1, -1):
                if messages[i].get("role") == "user" and recent_user_idx == -1:
                    recent_user_idx = i
                elif messages[i].get("role") == "assistant" and recent_asst_idx == -1:
                    recent_asst_idx = i
                if recent_user_idx != -1 and recent_asst_idx != -1:
                    break

            # 闇瑕佷繚鐣欑殑娑堟伅锛氭渶杩戠殑 user + assistant 娑堟伅瀵?            preserve_count = max(recent_user_idx, recent_asst_idx) + 1 if recent_user_idx != -1 and recent_asst_idx != -1 else len(messages)

            # 4. 璋冪敤 AI 杩涜鎽樿鍘嬬缉
            old_messages = messages[:-preserve_count] if preserve_count < len(messages) else []
            compress_prompt = self._build_compress_prompt(old_messages)
            print(f"[Lark] 鍘嬬缉涓婁笅鏂? 鎬绘秷鎭?{len(messages)}, 鏃ф秷鎭?{len(old_messages)}, prompt闀垮害={len(compress_prompt)}")

            summary_done = False
            summary_text = ""

            if not compress_prompt:
                # 娌℃湁鏃ф秷鎭渶瑕佸帇缂?                await self._send_text(receive_id, receive_id_type,
                    "馃摑 **涓婁笅鏂囪緝鐭紝鏃犻渶鍘嬬缉**\n\n"
                    "褰撳墠瀵硅瘽鍘嗗彶杈冨皯锛屾棤闇鍘嬬缉銆?"
                )
                return

            if not self.chat_handler:
                await self._send_text(receive_id, receive_id_type,
                    "鉂?**chat_handler 鏈厤缃?*\n\n"
                    "鍘嬬缉鍔熻兘闇瑕侀厤缃?chat_handler銆?"
                )
                return

            if compress_prompt and self.chat_handler:
                try:
                    # 鏋勫缓鎽樿璇锋眰
                    summarize_messages = [
                        {"role": "system", "content": "浣犳槸涓涓璇濆巻鍙插帇缂╁姪鎵嬨備綘鐨勪换鍔℃槸灏嗗啑闀跨殑瀵硅瘽鍘嗗彶鍘嬬缉鎴愮畝娲佺殑鎽樿锛屼繚鐣欏叧閿俊鎭拰瑕佺偣銆?},"
                        {"role": "user", "content": compress_prompt}
                    ]

                    # 璋冪敤娴佸紡 handler 鑾峰彇鎽樿
                    async for chunk in self.chat_handler(summarize_messages):
                        if chunk.get("type") == "delta":
                            summary_text += chunk.get("content", "")

                    if summary_text:
                        summary_text = self._remove_thinking_tags(summary_text).strip()
                        summary_done = True
                except Exception as e:
                    print(f"[Lark] 鎽樿鐢熸垚澶辫触: {e}")

            # 5. 鏇存柊瀵硅瘽鍘嗗彶
            if summary_done and summary_text:
                # 淇濈暀鏈鏂扮殑涓瀵瑰璇濓紙user + assistant锛夛紝灏嗘洿鏃╃殑鍘嗗彶鏇挎崲涓烘憳瑕?                new_messages = []

                # 娣诲姞鎽樿浣滀负 assistant 鐨勫帇缂╂秷鎭?                new_messages.append({
                    "role": "assistant",
                    "content": f"銆愪笂涓嬫枃鍘嬬缉鎽樿銆慭n\n{summary_text[:2000]}",
                    "_meta": {"platform": "lark", "user_id": user_id, "compressed": True}
                })

                # 娣诲姞淇濈暀鐨勬渶杩戝璇?                if preserve_count > 0:
                    new_messages.extend(messages[-preserve_count:])

                # 淇濆瓨鍘嬬缉鍚庣殑瀵硅瘽
                self._save_compressed_conversation(user_id, new_messages)

                await self._send_text(receive_id, receive_id_type,
                    "鉁?**涓婁笅鏂囧帇缂╁畬鎴愶紒**\n\n"
                    f"馃搳 **鍘嬬缉缁撴灉锛?*\n"
                    f"鈥?鍘熷娑堟伅鏁帮細{len(messages)} 鏉n"
                    f"鈥?鍘嬬缉鍚庯細1 鏉℃憳瑕?+ {preserve_count} 鏉℃渶杩戝璇漒n"
                    f"鈥?鍘嬬缉姣旓細绾?{int((1 - len(new_messages)/len(messages))*100)}%\n\n"
                    "馃攧 鎮ㄥ彲浠ョ户缁璇濓紝涓婁笅鏂囧凡绮剧畝銆?"
                )
            else:
                # 娌℃湁鎴愬姛鎽樿锛屼絾宸茬粡绛夊緟浜嗕竴娈垫椂闂达紝缁欑敤鎴峰弽棣?                await self._send_text(receive_id, receive_id_type,
                    "鈴?**鍘嬬缉浠诲姟宸茶秴鏃?*\n\n"
                    "鐢变簬鎽樿鐢熸垚瓒呮椂锛屼笂涓嬫枃鏈鍘嬬缉銆俓n"
                    "鎮ㄥ彲浠ョ◢鍚庨噸璇曪紝鎴栦娇鐢?`/new` 鏂板缓瀵硅瘽銆?"
                )

        except Exception as e:
            print(f"[Lark] 鍘嬬缉涓婁笅鏂囧紓甯? {e}")
            await self._send_text(receive_id, receive_id_type, f"鉂?**鍘嬬缉澶辫触**锛歿str(e)[:100]}")

    def _build_compress_prompt(self, messages: list) -> str:
        """鏋勫缓鍘嬬缉鎻愮ず"""
        if not messages:
            return ""

        # 灏嗘秷鎭牸寮忓寲涓烘枃鏈?        formatted = []
        for msg in messages:
            role = msg.get("role", "unknown")
            content = msg.get("content", "")
            if content:
                role_name = {"user": "鐢ㄦ埛", "assistant": "鍔╂墜", "system": "绯荤粺"}.get(role, role)
                formatted.append(f"**{role_name}锛?*\n{content[:500]}")

        if not formatted:
            return ""

        separator = "=" * 50
        prompt = f"""璇峰皢浠ヤ笅瀵硅瘽鍘嗗彶鍘嬬缉鎴愮畝娲佺殑鎽樿锛屼繚鐣欏叧閿俊鎭拰瑕佺偣锛?"
---
{separator.join(formatted)}
---

鍘嬬缉瑕佹眰锛?1. 鎻愬彇瀵硅瘽鐨勪富瑕佽瘽棰樺拰鐩爣
2. 璁板綍閲嶈鐨勭粨璁哄拰鍐冲畾
3. 淇濈暀鍏抽敭鐨勭敤鎴峰亸濂藉拰淇℃伅
4. 浣跨敤绠娲佺殑璇█锛屼笉瓒呰繃 500 瀛?
璇风洿鎺ヨ緭鍑哄帇缂╁悗鐨勬憳瑕侊紝涓嶉渶瑕佽В閲娿?""

        return prompt

    def _save_compressed_conversation(self, user_id: str, messages: list):
        """淇濆瓨鍘嬬缉鍚庣殑瀵硅瘽鍘嗗彶"""
        conv_file = DATA_DIR / "conversation.json"
        try:
            all_messages = []
            if conv_file.exists():
                all_messages = json.loads(conv_file.read_text(encoding="utf-8"))

            # 绉婚櫎璇ョ敤鎴风殑鏃ф秷鎭?            all_messages = [m for m in all_messages
                          if m.get("_meta", {}).get("user_id") != user_id
                          or m.get("_meta", {}).get("platform") != "lark"]

            # 娣诲姞鍘嬬缉鍚庣殑娑堟伅
            all_messages.extend(messages)

            # 淇濈暀鏈杩?200 鏉?            all_messages = all_messages[-200:]

            conv_file.write_text(json.dumps(all_messages, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as e:
            print(f"[Lark] 淇濆瓨鍘嬬缉瀵硅瘽澶辫触: {e}")



