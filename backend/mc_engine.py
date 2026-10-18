"""
Hệ Thống AI MC Khuấy Động Phòng Live Ngoài Khung Hình (Off-Screen AI MC Engine).
Đặc điểm:
- MC hoàn toàn KHÔNG xuất hiện trong khung hình (chỉ có Idol biểu diễn).
- Giọng nói MC phát qua kênh âm thanh riêng kèm cơ chế Auto-Ducking (tự giảm nhỏ nhạc nền khi MC nói).
- Sử dụng Microsoft Edge Neural TTS (edge-tts) tốn 0MB VRAM trên GTX 1060 6GB, tốc độ sinh giọng < 0.3s,
  kèm bộ nhớ đệm (Disk Cache) để phát tức thì các câu hô quen thuộc.
- Kết hợp Smart Context Hype Engine (0ms latency) và tùy chọn Gemini / OpenAI LLM nếu có API Key.
"""
import asyncio
import hashlib
import os
import random
import time
from pathlib import Path
from typing import Dict, Any, Optional, Callable, Awaitable, List
import edge_tts
from backend.config_manager import ConfigManager
from backend.logger import get_logger

log = get_logger("MCEngine")

BASE_DIR = Path(__file__).resolve().parent.parent
TTS_CACHE_DIR = BASE_DIR / "assets" / "audio" / "tts_cache"
TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)


class MCEngine:
    """Bộ điều khiển MC ảo khuấy động phòng live bằng giọng nói."""

    def __init__(
        self,
        config_manager: ConfigManager,
        broadcast_callback: Callable[[Dict[str, Any]], Awaitable[None]],
        state_provider: Callable[[], Dict[str, Any]],
    ) -> None:
        self.config_manager = config_manager
        self.broadcast = broadcast_callback
        self.get_dance_state = state_provider

        self.last_spoke_at: float = time.time()
        self.is_speaking: bool = False
        self.mc_history: List[Dict[str, Any]] = []

        self._running = False
        self._auto_hype_task: Optional[asyncio.Task] = None
        self._tts_lock = asyncio.Lock()

    async def start(self) -> None:
        """Khởi chạy vòng lặp tự động khuấy động phòng live (Auto-Hype)."""
        if self._running:
            return
        self._running = True
        self._auto_hype_task = asyncio.create_task(self._auto_hype_loop())
        log.info("MCEngine đã khởi chạy chế độ Off-Screen AI MC.")

    async def stop(self) -> None:
        """Dừng vòng lặp Auto-Hype."""
        self._running = False
        if self._auto_hype_task:
            self._auto_hype_task.cancel()
            try:
                await self._auto_hype_task
            except asyncio.CancelledError:
                pass
        log.info("MCEngine đã dừng.")

    def generate_gift_callout_text(self, gift_event: Dict[str, Any]) -> str:
        """
        Tạo lời dẫn MC cực sung khi có khán giả tặng quà, tùy chỉnh độ máu lửa theo giá trị quà (Tier 1 -> 4).
        """
        sender = gift_event.get("sender_name", "Bạn ơi")
        gift_name = gift_event.get("gift_name", "món quà")
        qty = int(gift_event.get("quantity", 1))
        coins = int(gift_event.get("total_coins", 1))
        tier_id = gift_event.get("tier_id", "tier_1")
        tier_name = gift_event.get("tier_name", "Vũ Đạo")

        qty_str = f"combo {qty} {gift_name}" if qty > 1 else f"một {gift_name}"

        if tier_id == "tier_4":
            templates = [
                f"Chấn động cả phòng live anh em ơi! Đại gia {sender} vừa thả {qty_str} trị giá {coins} xu! Lên ngay {tier_name} cháy nhất đêm nay phục vụ chủ tịch {sender} nào!",
                f"Ối dồi ôi! Cảm ơn siêu đại gia {sender} đã nổ {qty_str} cực khủng! Đèn sân khấu bật tối đa, Idol nhảy ngay bài {tier_name} dành riêng cho {sender}!",
                f"Cả phòng live ngả mũ trước độ chịu chơi của đại gia {sender} với {qty_str}! Nhạc căng cực đại, lên {tier_name} ngay lập tức!",
            ]
        elif tier_id == "tier_3":
            templates = [
                f"Quá đẳng cấp! Cảm ơn VIP {sender} đã gửi tặng {qty_str}! Idol chuyển ngay sang {tier_name} cực bốc lửa dành tặng riêng cho bạn!",
                f"Wow! Một pha tiếp lửa cực mạnh từ {sender} với {qty_str}! Anh em thả tim chúc mừng {sender} và thưởng thức {tier_name} nào!",
                f"Cảm ơn dân chơi {sender} đã tặng {qty_str}! Nhạc Club nổi lên, Idol vào ngay điệu nhảy {tier_name} siêu cuốn!",
            ]
        elif tier_id == "tier_2":
            templates = [
                f"Tuyệt vời quá! Cảm ơn {sender} đã tặng {qty_str} nha! Idol lên nhạc bài {tier_name} cực kỳ sôi động ngay đây!",
                f"Nhận được {qty_str} từ bạn {sender} rồi! Cùng quẩy theo điệu nhảy {tier_name} với Idol nào anh em ơi!",
                f"Cảm ơn {sender} rất nhiều với món quà {qty_str}! Đổi sang vũ đạo {tier_name} ngay và luôn!",
            ]
        else:
            templates = [
                f"Cảm ơn {sender} đã tặng {qty_str} siêu đáng yêu nha! Idol tặng lại bạn điệu nhảy thả tim cực cute đây!",
                f"Yêu quá đi! Cảm ơn {sender} vì {qty_str}! Idol nhún nhảy thả tim gửi tới {sender} liền nha!",
                f"Một {gift_name} ngọt ngào từ {sender}! Cảm ơn bạn đã tiếp năng lượng cho Idol nhé!",
            ]

        return random.choice(templates)

    async def generate_chat_response_text(self, sender_name: str, message: str) -> str:
        """
        Tạo câu trả lời và khuấy động khi khán giả bình luận.
        Nếu người dùng cấu hình GEMINI_API_KEY trong môi trường, tự động gọi Gemini Flash để sáng tạo.
        Nếu không, sử dụng bộ phản hồi ngữ cảnh thông minh tích hợp sẵn (0ms độ trễ).
        """
        gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
        if gemini_key:
            try:
                from google import genai
                client = genai.Client(api_key=gemini_key)
                prompt = (
                    "Bạn là một MC khuấy động phòng livestream Idol nhảy (MC giấu mặt, chỉ phát giọng nói). "
                    "Hãy trả lời bình luận của khán giả thật ngắn gọn (tối đa 2 câu, dưới 35 từ), "
                    "sôi động, hào hứng, thân thiện bằng tiếng Việt và khéo léo khuyến khích tặng quà để Idol nhảy.\n"
                    f"Khán giả '{sender_name}' vừa bình luận: '{message}'"
                )
                resp = await asyncio.to_thread(
                    client.models.generate_content,
                    model="gemini-2.5-flash",
                    contents=prompt,
                )
                if resp and resp.text:
                    return resp.text.strip().replace("*", "")
            except Exception as exc:
                log.warning(f"Không thể gọi Gemini API, chuyển sang Smart Context Engine: {exc}")

        msg_lower = message.lower()
        if any(w in msg_lower for w in ["nhảy", "bài", "vũ đạo", "điệu", "quẩy"]):
            return (
                f"Chào {sender_name} nha! Muốn xem Idol bung lụa điệu nhảy mới thì thả nhẹ một chiếc Kính Ngầu "
                f"hoặc Súng Bắn Tiền là nhạc lên tức thì luôn bạn ơi!"
            )
        if any(w in msg_lower for w in ["xinh", "đẹp", "đỉnh", "cute", "dễ thương", "mê"]):
            return (
                f"Cảm ơn lời khen ngọt ngào của {sender_name} nhé! Idol nghe xong là có thêm 200 phần trăm "
                f"năng lượng để nhảy phục vụ anh em luôn đó!"
            )
        if any(w in msg_lower for w in ["giá", "xu", "quà", "tặng", "menu"]):
            return (
                f"Bạn {sender_name} ơi, bảng giá vũ đạo đang hiện ngay trên màn hình đó! "
                f"Chỉ từ 1 xu Hoa Hồng tới Sư Tử Vàng đều có điệu nhảy riêng cực cháy nha!"
            )
        return (
            f"Cảm ơn {sender_name} đã tương tác cùng phòng live nha! Anh em gõ tay vào màn hình thả tim "
            f"và tiếp quà để Idol cháy hết mình đêm nay nào!"
        )

    async def handle_gift_event(self, gift_event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Tự động phát giọng MC chúc mừng và khuấy động khi có quà tặng."""
        config = self.config_manager.get_config().get("mc_config", {})
        if not config.get("enabled", True):
            return None

        text = self.generate_gift_callout_text(gift_event)
        tier_id = gift_event.get("tier_id", "tier_1")
        sfx_map = {
            "tier_1": "pop_heart",
            "tier_2": "cheer_up",
            "tier_3": "airhorn",
            "tier_4": "vip_siren",
        }
        sfx = sfx_map.get(tier_id, "cheer_up")
        return await self.speak(text=text, trigger_type="gift", sfx=sfx)

    async def handle_chat_event(self, sender_name: str, message: str) -> Optional[Dict[str, Any]]:
        """Xử lý bình luận khán giả và phát giọng MC tương tác."""
        config = self.config_manager.get_config().get("mc_config", {})
        if not config.get("enabled", True):
            return None

        text = await self.generate_chat_response_text(sender_name, message)
        return await self.speak(text=text, trigger_type="chat", sfx="pop_heart")

    async def speak(
        self,
        text: str,
        trigger_type: str = "manual",
        sfx: Optional[str] = "airhorn",
    ) -> Dict[str, Any]:
        """
        Tổng hợp giọng nói Tiếng Việt qua edge-tts (hoặc lấy từ cache) và phát tới Stage.
        """
        try:
            config = self.config_manager.get_config().get("mc_config", {})
            voice_id = config.get("voice_id", "vi-VN-NamMinhNeural")
            rate = config.get("voice_rate", "+18%")
            pitch = config.get("voice_pitch", "+4Hz")

            self.last_spoke_at = time.time()
            audio_rel_url = await self._synthesize_tts(text, voice_id, rate, pitch)

            # Ước lượng thời lượng câu nói (khoảng 14 ký tự / giây ở tốc độ +18%)
            estimated_duration = max(2.2, round(len(text) / 14.5, 1))

            record = {
                "mc_event_id": hashlib.md5(f"{time.time()}_{text}".encode("utf-8")).hexdigest()[:8],
                "text": text,
                "trigger_type": trigger_type,
                "voice_id": voice_id,
                "audio_url": audio_rel_url,
                "sfx": sfx,
                "estimated_duration_sec": estimated_duration,
                "ducking_ratio": float(config.get("bgm_ducking_ratio", 0.25)),
                "mc_volume": float(config.get("mc_volume", 1.0)),
                "timestamp": time.strftime("%H:%M:%S"),
            }

            self.mc_history.insert(0, record)
            self.mc_history = self.mc_history[:25]

            await self.broadcast({
                "type": "mc_speak",
                "mc_data": record,
            })

            log.info(f"MC [{trigger_type}]: {text}")
            return record
        except Exception as exc:
            log.error(f"Lỗi khi MC phát giọng nói: {exc}")
            raise

    async def _synthesize_tts(
        self,
        text: str,
        voice_id: str,
        rate: str,
        pitch: str,
    ) -> str:
        """
        Sinh file MP3 giọng nói Tiếng Việt cho MC với cơ chế caching thông minh theo mã băm MD5.
        Kết hợp đa tầng:
        1. gTTS + FFmpeg Audio Mastering (Tăng tốc độ nói +1.22x & tinh chỉnh âm sắc MC sôi động,
           hoạt động ổn định 100% ngay cả khi đồng hồ Windows lệch năm khiến Edge-TTS báo lỗi 403 Sec-MS-GEC).
        2. Edge-TTS Neural Voice.
        3. Dự phòng Web Speech API trên trình duyệt nếu mất mạng hoàn toàn.
        """
        cache_key = hashlib.md5(
            f"{voice_id}|{rate}|{pitch}|{text}".encode("utf-8")
        ).hexdigest()
        file_name = f"mc_{cache_key}.mp3"
        file_path = TTS_CACHE_DIR / file_name
        rel_url = f"/assets/audio/tts_cache/{file_name}"

        if file_path.exists() and file_path.stat().st_size > 256:
            return rel_url

        async with self._tts_lock:
            if file_path.exists() and file_path.stat().st_size > 256:
                return rel_url

            # Tầng 1: Sử dụng gTTS + FFmpeg Mastering tạo chất giọng MC tốc độ cao & rõ nét
            try:
                await asyncio.to_thread(
                    self._synthesize_with_gtts_ffmpeg,
                    text,
                    voice_id,
                    rate,
                    file_path,
                )
                if file_path.exists() and file_path.stat().st_size > 256:
                    await asyncio.to_thread(self._prune_tts_cache, 120)
                    return rel_url
            except Exception as gtts_exc:
                log.debug(f"gTTS chuyển tiếp sang Edge-TTS: {gtts_exc}")

            # Tầng 2: Thử Edge-TTS
            try:
                communicate = edge_tts.Communicate(
                    text=text,
                    voice=voice_id,
                    rate=rate,
                    pitch=pitch,
                )
                await asyncio.wait_for(communicate.save(str(file_path)), timeout=6.0)
                if file_path.exists() and file_path.stat().st_size > 256:
                    await asyncio.to_thread(self._prune_tts_cache, 120)
                    return rel_url
            except Exception as edge_exc:
                log.warning(f"Không thể tạo file âm thanh TTS (sẽ dùng Web Speech dự phòng): {edge_exc}")

            return ""

    @staticmethod
    def _prune_tts_cache(max_files: int = 120) -> None:
        """Giới hạn số lượng file MP3 trong tts_cache để bảo vệ dung lượng ổ cứng."""
        try:
            mp3_files = list(TTS_CACHE_DIR.glob("mc_*.mp3"))
            if len(mp3_files) <= max_files:
                return
            mp3_files.sort(key=lambda f: f.stat().st_mtime)
            for old_file in mp3_files[: len(mp3_files) - max_files]:
                old_file.unlink(missing_ok=True)
        except Exception:
            pass

    @staticmethod
    def _synthesize_with_gtts_ffmpeg(
        text: str,
        voice_id: str,
        rate: str,
        output_path: Path,
    ) -> None:
        """Tạo giọng nói tiếng Việt qua gTTS và xử lý hậu kỳ bằng FFmpeg cho ra chất giọng MC sôi động."""
        import subprocess
        from gtts import gTTS

        raw_path = output_path.with_suffix(".raw.mp3")
        tts = gTTS(text=text, lang="vi", slow=False)
        tts.save(str(raw_path))

        # Tính toán hệ số tốc độ từ cấu hình rate (VD: '+18%' -> 1.18)
        tempo_mult = 1.22
        try:
            clean_rate = rate.replace("%", "").replace("+", "").strip()
            pct = float(clean_rate)
            tempo_mult = max(0.85, min(1.65, 1.0 + (pct / 100.0) + 0.06))
        except Exception:
            tempo_mult = 1.22

        # Tinh chỉnh tốc độ và cao độ giọng MC bằng bộ lọc âm thanh FFmpeg
        if "NamMinh" in voice_id:
            # Giọng Nam MC: trầm ấm, tốc độ nhanh dứt khoát
            af_filter = f"asetrate=24000*0.88,aresample=24000,atempo={tempo_mult:.2f},volume=1.45"
        else:
            # Giọng Nữ MC: tươi sáng, năng lượng cao
            af_filter = f"asetrate=24000*1.04,aresample=24000,atempo={tempo_mult:.2f},volume=1.40"

        try:
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-i",
                    str(raw_path),
                    "-af",
                    af_filter,
                    "-c:a",
                    "libmp3lame",
                    "-q:a",
                    "4",
                    str(output_path),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception:
            if raw_path.exists():
                raw_path.replace(output_path)
        finally:
            if raw_path.exists():
                raw_path.unlink(missing_ok=True)

    async def _auto_hype_loop(self) -> None:
        """
        Vòng lặp tự động khuấy động phòng live khi vắng quà tặng hoặc bình luận.
        """
        while self._running:
            try:
                await asyncio.sleep(3.0)
                config = self.config_manager.get_config().get("mc_config", {})
                if not config.get("enabled", True) or not config.get("auto_hype_enabled", True):
                    continue

                interval = max(15, int(config.get("auto_hype_interval_sec", 35)))
                elapsed = time.time() - self.last_spoke_at
                if elapsed >= interval:
                    dance_state = self.get_dance_state()
                    current_tier = dance_state.get("current_tier_id", "idle")
                    custom_lines = config.get("custom_hype_lines", [])

                    if current_tier == "idle" and custom_lines:
                        line = random.choice(custom_lines)
                    elif current_tier != "idle":
                        tier_name = dance_state.get("current_tier_config", {}).get("name", "vũ đạo sôi động")
                        line = (
                            f"Idol đang cháy hết mình với {tier_name}! "
                            f"Anh em thả thêm quà vào hàng đợi để nhạc không bao giờ tắt nhé!"
                        )
                    else:
                        line = (
                            "Chào mừng anh em mới vào phòng live! Thả nhẹ một bông Hoa Hồng hay chiếc Kính Ngầu "
                            "để xem Idol trổ tài vũ đạo ngay lập tức nào!"
                        )

                    await self.speak(text=line, trigger_type="auto_hype", sfx="cheer_up")
            except asyncio.CancelledError:
                break
            except Exception as exc:
                log.error(f"Lỗi trong _auto_hype_loop của MCEngine: {exc}")
