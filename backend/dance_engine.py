"""
Bộ Điều Phối Vũ Đạo & Hàng Đợi Quà Tặng Thông Minh (Smart Gift & Dance Queue Engine).
Xử lý:
- Phân loại giá trị quà tặng (Xu) thành Điệu nhảy tương ứng (Tier 1 -> Tier 4).
- Cộng dồn giá trị Combo (ví dụ: 50 Hoa hồng = 50 Xu -> tự động nâng cấp lên Vũ đạo Tier 2).
- Hàng đợi ưu tiên (Priority Queue) và cơ chế Ngắt Ưu Tiên Đại Gia (VIP Preemption/Interrupt).
- Thống kê Bảng Phong Thần (Top Đại Gia) và tiến độ Thanh Mục Tiêu Quà Tặng.
"""
import asyncio
import time
import uuid
from typing import Dict, List, Any, Optional, Callable, Awaitable
from backend.config_manager import ConfigManager
from backend.logger import get_logger

log = get_logger("DanceEngine")


class DanceQueueItem:
    """Đại diện cho một lượt biểu diễn vũ đạo trong hàng đợi."""

    def __init__(
        self,
        tier_id: str,
        tier_info: Dict[str, Any],
        sender_name: str,
        gift_name: str,
        gift_icon: str,
        quantity: int,
        total_coins: int,
        duration_sec: int,
    ) -> None:
        self.item_id: str = str(uuid.uuid4())[:8]
        self.tier_id: str = tier_id
        self.tier_name: str = tier_info.get("name", tier_id)
        self.badge: str = tier_info.get("badge", "DANCE")
        self.priority: int = int(tier_info.get("priority", 1))
        self.sender_name: str = sender_name
        self.gift_name: str = gift_name
        self.gift_icon: str = gift_icon
        self.quantity: int = quantity
        self.total_coins: int = total_coins
        self.duration_sec: int = duration_sec
        self.created_at: float = time.time()

    def to_dict(self) -> Dict[str, Any]:
        """Chuyển đổi sang dictionary để gửi qua WebSocket."""
        return {
            "item_id": self.item_id,
            "tier_id": self.tier_id,
            "tier_name": self.tier_name,
            "badge": self.badge,
            "priority": self.priority,
            "sender_name": self.sender_name,
            "gift_name": self.gift_name,
            "gift_icon": self.gift_icon,
            "quantity": self.quantity,
            "total_coins": self.total_coins,
            "duration_sec": self.duration_sec,
            "created_at": self.created_at,
        }


class DanceEngine:
    """Bộ điều khiển trạng thái nhảy của Idol và hàng đợi quà tặng."""

    def __init__(
        self,
        config_manager: ConfigManager,
        broadcast_callback: Callable[[Dict[str, Any]], Awaitable[None]],
    ) -> None:
        self.config_manager = config_manager
        self.broadcast = broadcast_callback

        self.current_tier_id: str = "idle"
        self.current_item: Optional[DanceQueueItem] = None
        self.dance_started_at: float = time.time()
        self.dance_ends_at: float = 0.0

        self.queue: List[DanceQueueItem] = []
        self.total_coins_session: int = 0
        self.total_gifts_session: int = 0
        self.gifter_totals: Dict[str, int] = {}
        self.recent_events: List[Dict[str, Any]] = []

        self._lock = asyncio.Lock()
        self._running = False
        self._task: Optional[asyncio.Task] = None

    async def start(self) -> None:
        """Khởi chạy vòng lặp giám sát thời lượng vũ đạo."""
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._ticker_loop())
        log.info("DanceEngine đã khởi chạy vòng lặp điều phối vũ đạo.")

    async def stop(self) -> None:
        """Dừng vòng lặp giám sát vũ đạo."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        log.info("DanceEngine đã dừng.")

    def resolve_tier_by_coins(self, total_coins: int) -> Dict[str, Any]:
        """Xác định Tier điệu nhảy dựa trên tổng giá trị Xu của món quà."""
        config = self.config_manager.get_config()
        tiers = config.get("dance_tiers", {})

        # Sắp xếp các tier từ cao xuống thấp theo min_coins
        candidate_tiers = [
            t for k, t in tiers.items() if k != "idle"
        ]
        candidate_tiers.sort(key=lambda x: int(x.get("min_coins", 1)), reverse=True)

        for tier in candidate_tiers:
            if total_coins >= int(tier.get("min_coins", 1)):
                return tier

        return tiers.get("tier_1", {})

    def resolve_gift_info(
        self,
        gift_id: str,
        custom_name: Optional[str] = None,
        custom_icon: Optional[str] = None,
        custom_coins: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Tra cứu thông tin quà tặng từ catalog hoặc sử dụng thông số tùy chỉnh."""
        config = self.config_manager.get_config()
        catalog = config.get("gift_catalog", [])
        for item in catalog:
            if item.get("gift_id") == gift_id:
                return {
                    "gift_id": gift_id,
                    "name": custom_name or item.get("name", "Quà Tặng"),
                    "icon": custom_icon or item.get("icon", "🎁"),
                    "coins": custom_coins if custom_coins is not None else int(item.get("coins", 1)),
                }
        return {
            "gift_id": gift_id,
            "name": custom_name or "Quà Đặc Biệt",
            "icon": custom_icon or "🎁",
            "coins": custom_coins if custom_coins is not None else 10,
        }

    async def process_gift(
        self,
        sender_name: str,
        gift_id: str,
        quantity: int = 1,
        custom_name: Optional[str] = None,
        custom_icon: Optional[str] = None,
        custom_coins: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Xử lý sự kiện khán giả tặng quà:
        1. Tính tổng giá trị Xu (đơn giá x số lượng combo).
        2. Ánh xạ sang Tier điệu nhảy tương ứng.
        3. Cập nhật Bảng Phong Thần & Thanh mục tiêu.
        4. Đưa vào hàng đợi hoặc kích hoạt nhảy ngay / ngắt ưu tiên VIP.
        """
        try:
            async with self._lock:
                gift_info = self.resolve_gift_info(gift_id, custom_name, custom_icon, custom_coins)
                total_coins = int(gift_info["coins"]) * max(1, int(quantity))
                tier_info = self.resolve_tier_by_coins(total_coins)
                tier_id = tier_info.get("tier_id", "tier_1")
                duration_sec = int(tier_info.get("duration_sec", 15))

                # Cập nhật thống kê phiên live
                self.total_coins_session += total_coins
                self.total_gifts_session += quantity
                self.gifter_totals[sender_name] = self.gifter_totals.get(sender_name, 0) + total_coins

                queue_item = DanceQueueItem(
                    tier_id=tier_id,
                    tier_info=tier_info,
                    sender_name=sender_name,
                    gift_name=gift_info["name"],
                    gift_icon=gift_info["icon"],
                    quantity=quantity,
                    total_coins=total_coins,
                    duration_sec=duration_sec,
                )

                config = self.config_manager.get_config()
                policy = config.get("queue_policy", {})
                vip_interrupt = bool(policy.get("vip_interrupt_enabled", True))
                vip_min_tier = int(policy.get("vip_interrupt_min_tier", 3))
                max_queue = int(policy.get("max_queue_size", 30))

                action_taken = "queued"
                current_priority = self.current_item.priority if self.current_item else 0

                if self.current_tier_id == "idle" or self.current_item is None:
                    # Đang ở trạng thái chờ -> Nhảy ngay lập tức
                    await self._activate_dance(queue_item, reason="gift_immediate")
                    action_taken = "started_immediately"
                elif (
                    vip_interrupt
                    and queue_item.priority >= vip_min_tier
                    and queue_item.priority > current_priority
                ):
                    # Quà VIP lớn hơn điệu nhảy hiện tại -> Bảo toàn lượt nhảy đang dở (nếu còn >= 4s) vào hàng đợi
                    rem_sec = int(round(self.dance_ends_at - time.time()))
                    if self.current_item is not None and rem_sec >= 4 and len(self.queue) < max_queue:
                        self.current_item.duration_sec = rem_sec
                        self.queue.append(self.current_item)
                        self.queue.sort(key=lambda x: (-x.priority, x.created_at))

                    # Kích hoạt ngay điệu nhảy VIP để chiều Đại Gia
                    await self._activate_dance(queue_item, reason="vip_interrupt")
                    action_taken = "vip_interrupted"
                else:
                    # Đưa vào hàng đợi ưu tiên (Priority cao xếp trước, cùng Priority thì FIFO)
                    if len(self.queue) < max_queue:
                        self.queue.append(queue_item)
                        self.queue.sort(key=lambda x: (-x.priority, x.created_at))
                    action_taken = "queued"

                event_record = {
                    "event_id": queue_item.item_id,
                    "type": "gift",
                    "sender_name": sender_name,
                    "gift_name": gift_info["name"],
                    "gift_icon": gift_info["icon"],
                    "quantity": quantity,
                    "total_coins": total_coins,
                    "tier_id": tier_id,
                    "tier_name": tier_info.get("name", ""),
                    "badge": tier_info.get("badge", ""),
                    "color": tier_info.get("color", "#ff6bcb"),
                    "action_taken": action_taken,
                    "timestamp": time.strftime("%H:%M:%S"),
                }
                self.recent_events.insert(0, event_record)
                self.recent_events = self.recent_events[:25]

                # Phát thông báo nổ quà và cập nhật trạng thái tới toàn bộ màn hình Stage & Studio
                await self.broadcast({
                    "type": "gift_alert",
                    "gift_event": event_record,
                    "state": self.get_state(),
                })

                log.info(
                    f"Quà tặng: {sender_name} -> {quantity}x {gift_info['name']} "
                    f"({total_coins} xu) => {tier_id} [{action_taken}]"
                )
                return event_record
        except Exception as exc:
            log.error(f"Lỗi khi xử lý quà tặng: {exc}")
            raise

    async def trigger_manual_dance(
        self,
        tier_id: str,
        duration_sec: Optional[int] = None,
        reason: str = "Đạo diễn chọn bài",
    ) -> Dict[str, Any]:
        """Cho phép người dùng đổi điệu nhảy trực tiếp từ bảng điều khiển Studio."""
        try:
            async with self._lock:
                config = self.config_manager.get_config()
                tiers = config.get("dance_tiers", {})
                if tier_id not in tiers:
                    raise ValueError(f"Tier điệu nhảy '{tier_id}' không hợp lệ.")

                if tier_id == "idle":
                    await self._return_to_idle()
                    return self.get_state()

                tier_info = tiers[tier_id]
                dur = int(duration_sec or tier_info.get("duration_sec", 20))
                item = DanceQueueItem(
                    tier_id=tier_id,
                    tier_info=tier_info,
                    sender_name=reason,
                    gift_name="Yêu cầu Đạo diễn",
                    gift_icon="🎬",
                    quantity=1,
                    total_coins=int(tier_info.get("min_coins", 0)),
                    duration_sec=dur,
                )
                await self._activate_dance(item, reason="manual_override")
                return self.get_state()
        except Exception as exc:
            log.error(f"Lỗi khi chuyển điệu nhảy thủ công: {exc}")
            raise

    async def skip_current_dance(self) -> Dict[str, Any]:
        """Bỏ qua điệu nhảy hiện tại để chuyển sang lượt tiếp theo trong hàng đợi hoặc về Idle."""
        async with self._lock:
            if self.queue:
                next_item = self.queue.pop(0)
                await self._activate_dance(next_item, reason="skip_to_next")
            else:
                await self._return_to_idle()
            return self.get_state()

    async def clear_queue(self) -> Dict[str, Any]:
        """Xóa toàn bộ hàng đợi vũ đạo đang chờ."""
        async with self._lock:
            self.queue.clear()
            await self.broadcast({
                "type": "state_sync",
                "state": self.get_state(),
            })
            return self.get_state()

    async def reset_session_stats(self) -> Dict[str, Any]:
        """Đặt lại thống kê xu và Bảng Phong Thần của phiên live."""
        async with self._lock:
            self.total_coins_session = 0
            self.total_gifts_session = 0
            self.gifter_totals.clear()
            self.recent_events.clear()
            await self.broadcast({
                "type": "state_sync",
                "state": self.get_state(),
            })
            return self.get_state()

    async def _activate_dance(self, item: DanceQueueItem, reason: str) -> None:
        """Kích hoạt một điệu nhảy mới và phát tín hiệu đồng bộ cho Stage."""
        self.current_tier_id = item.tier_id
        self.current_item = item
        self.dance_started_at = time.time()
        self.dance_ends_at = self.dance_started_at + item.duration_sec

        config = self.config_manager.get_config()
        tier_config = config.get("dance_tiers", {}).get(item.tier_id, {})

        await self.broadcast({
            "type": "dance_change",
            "reason": reason,
            "tier_id": item.tier_id,
            "tier_config": tier_config,
            "active_item": item.to_dict(),
            "state": self.get_state(),
        })

    async def _return_to_idle(self) -> None:
        """Đưa Idol về trạng thái nhún nhảy chờ quà (Idle Groove)."""
        self.current_tier_id = "idle"
        self.current_item = None
        self.dance_started_at = time.time()
        self.dance_ends_at = 0.0

        config = self.config_manager.get_config()
        idle_config = config.get("dance_tiers", {}).get("idle", {})

        await self.broadcast({
            "type": "dance_change",
            "reason": "queue_completed",
            "tier_id": "idle",
            "tier_config": idle_config,
            "active_item": None,
            "state": self.get_state(),
        })

    async def _ticker_loop(self) -> None:
        """Vòng lặp kiểm tra thời gian kết thúc điệu nhảy mỗi 0.5 giây."""
        while self._running:
            try:
                await asyncio.sleep(0.5)
                async with self._lock:
                    if self.current_tier_id != "idle" and self.dance_ends_at > 0:
                        now = time.time()
                        if now >= self.dance_ends_at:
                            if self.queue:
                                next_item = self.queue.pop(0)
                                log.info(f"Chuyển sang điệu nhảy tiếp theo trong hàng đợi: {next_item.tier_id}")
                                await self._activate_dance(next_item, reason="queue_next")
                            else:
                                log.info("Hàng đợi quà đã hết, Idol quay về trạng thái Idle.")
                                await self._return_to_idle()
            except asyncio.CancelledError:
                break
            except Exception as exc:
                log.error(f"Lỗi trong vòng lặp _ticker_loop của DanceEngine: {exc}")

    def get_leaderboard(self, top_n: int = 5) -> List[Dict[str, Any]]:
        """Lấy danh sách Top Đại Gia tặng nhiều xu nhất."""
        sorted_gifters = sorted(
            self.gifter_totals.items(),
            key=lambda kv: kv[1],
            reverse=True,
        )[:top_n]
        return [
            {"rank": idx + 1, "name": name, "coins": coins}
            for idx, (name, coins) in enumerate(sorted_gifters)
        ]

    def get_state(self) -> Dict[str, Any]:
        """Trả về trạng thái tổng thể hiện tại của DanceEngine."""
        now = time.time()
        remaining_sec = 0
        if self.current_tier_id != "idle" and self.dance_ends_at > now:
            remaining_sec = max(0, int(round(self.dance_ends_at - now)))

        config = self.config_manager.get_config()
        tiers = config.get("dance_tiers", {})
        current_tier_config = tiers.get(self.current_tier_id, tiers.get("idle", {}))

        return {
            "current_tier_id": self.current_tier_id,
            "current_tier_config": current_tier_config,
            "current_item": self.current_item.to_dict() if self.current_item else None,
            "remaining_sec": remaining_sec,
            "queue": [item.to_dict() for item in self.queue],
            "queue_length": len(self.queue),
            "total_coins_session": self.total_coins_session,
            "total_gifts_session": self.total_gifts_session,
            "leaderboard": self.get_leaderboard(5),
            "recent_events": self.recent_events[:10],
        }
