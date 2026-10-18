"""
Bộ Kết Nối Sự Kiện Livestream (TikTok Live / TikFinity Webhook / Crowd Simulator).
Cho phép:
1. Nhận Webhook trực tiếp từ TikFinity / Streamer.bot / TikTokLive tại endpoint `/api/webhook/live`.
2. Bật/Tắt Chế độ Giả lập Khán giả Tự động (Auto Crowd Simulator) để kiểm thử toàn bộ phòng live
   với hiệu ứng khán giả bình luận và tặng quà ngẫu nhiên theo thời gian thực.
"""
import asyncio
import random
from typing import Dict, Any, Optional
from backend.dance_engine import DanceEngine
from backend.mc_engine import MCEngine
from backend.logger import get_logger

log = get_logger("LiveConnector")


class LiveConnector:
    """Quản lý kết nối sự kiện Livestream và chế độ giả lập đám đông khán giả."""

    SAMPLE_VIEWERS = [
        "Minh Tuấn Idol",
        "Hoàng Long VIP",
        "Bé Dâu Tây",
        "Chủ Tịch Sài Gòn",
        "Hải Đăng 99",
        "Ngọc Trinh Cute",
        "Đại Gia Phố Núi",
        "Kiệt Mê Nhảy",
        "Linh Ka Fan",
        "Bảo Nam Gaming",
    ]

    SAMPLE_COMMENTS = [
        "Idol nhảy bài K-Pop cực cháy đi ạ!",
        "Phòng live hôm nay thiết kế đẹp quá trời luôn!",
        "MC nói chuyện duyên và sung ghê hahaha",
        "Ai thả Sư Tử Vàng mở khóa vũ đạo Vũ Trụ đi anh em ơi!",
        "Idol vừa xinh vừa nhảy dẻo quá đi mất!",
        "Cho mình hỏi tặng quà gì thì Idol nhảy bài VIP Club vậy?",
    ]

    def __init__(self, dance_engine: DanceEngine, mc_engine: MCEngine) -> None:
        self.dance_engine = dance_engine
        self.mc_engine = mc_engine
        self.auto_simulator_enabled: bool = False
        self._sim_task: Optional[asyncio.Task] = None

    async def set_auto_simulator(self, enabled: bool) -> Dict[str, Any]:
        """Bật hoặc tắt chế độ tự động giả lập khán giả tặng quà và bình luận."""
        self.auto_simulator_enabled = enabled
        if enabled and (self._sim_task is None or self._sim_task.done()):
            self._sim_task = asyncio.create_task(self._simulator_loop())
            log.info("Đã BẬT chế độ Giả lập Khán giả Tự động (Auto Crowd Simulator).")
        elif not enabled and self._sim_task:
            self._sim_task.cancel()
            try:
                await self._sim_task
            except asyncio.CancelledError:
                pass
            self._sim_task = None
            log.info("Đã TẮT chế độ Giả lập Khán giả Tự động.")

        return {"auto_simulator_enabled": self.auto_simulator_enabled}

    async def _simulator_loop(self) -> None:
        """Vòng lặp tự động sinh sự kiện tặng quà và bình luận như phòng live thật."""
        gift_weights = [
            ("rose", 1, 35),
            ("heart", 3, 25),
            ("sunglasses", 1, 20),
            ("money_gun", 1, 12),
            ("sports_car", 1, 5),
            ("lion", 1, 3),
        ]
        while self.auto_simulator_enabled:
            try:
                await asyncio.sleep(random.uniform(7.0, 13.0))
                if not self.auto_simulator_enabled:
                    break

                viewer = random.choice(self.SAMPLE_VIEWERS)
                # 75% xác suất tặng quà, 25% xác suất bình luận
                if random.random() < 0.75:
                    choices = [g[:2] for g in gift_weights]
                    weights = [g[2] for g in gift_weights]
                    gift_id, qty = random.choices(choices, weights=weights, k=1)[0]
                    gift_event = await self.dance_engine.process_gift(
                        sender_name=viewer,
                        gift_id=gift_id,
                        quantity=qty,
                    )
                    await self.mc_engine.handle_gift_event(gift_event)
                else:
                    comment = random.choice(self.SAMPLE_COMMENTS)
                    await self.mc_engine.handle_chat_event(viewer, comment)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                log.error(f"Lỗi trong vòng lặp giả lập khán giả: {exc}")
