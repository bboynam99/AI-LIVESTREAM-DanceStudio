"""
Bộ Kiểm Thử Tự Động (Unit & Integration Tests) cho Hệ Thống AI Livestream Idol Dance & Off-Screen MC.
Kiểm tra:
1. Khởi tạo tài nguyên mẫu (Nhạc nền EDM .wav & Video Loop .mp4).
2. Quản lý cấu hình & Áp dụng các Preset thiết kế phòng live.
3. Logic phân tầng giá trị quà tặng, cộng dồn Combo và Ngắt ưu tiên VIP (DanceEngine).
4. Logic tạo kịch bản khuấy động của Off-Screen MC và tổng hợp giọng nói (MCEngine).
5. Các REST API endpoints của máy chủ FastAPI.
"""
import asyncio
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from backend.config_manager import ConfigManager
from backend.dance_engine import DanceEngine
from backend.mc_engine import MCEngine
from backend.sample_generator import ensure_sample_assets


class TestAILivestreamSystem(unittest.IsolatedAsyncioTestCase):
    """Kiểm thử toàn diện các thành phần cốt lõi của hệ thống AI Livestream."""

    async def asyncSetUp(self) -> None:
        ensure_sample_assets()
        self.events_broadcasted = []

        async def dummy_broadcast(payload):
            self.events_broadcasted.append(payload)

        self.cfg_mgr = ConfigManager()
        self.cfg_mgr.reset_to_default()
        self.dance_engine = DanceEngine(self.cfg_mgr, dummy_broadcast)
        self.mc_engine = MCEngine(self.cfg_mgr, dummy_broadcast, self.dance_engine.get_state)

    def test_01_sample_assets_generated(self) -> None:
        """Đảm bảo 5 tệp nhạc nền (.wav) và 5 tệp video mẫu (.mp4) được sinh đầy đủ."""
        audio_dir = BASE_DIR / "assets" / "audio"
        video_dir = BASE_DIR / "assets" / "videos"

        expected_audios = [
            "idle_bgm.wav",
            "tier1_bgm.wav",
            "tier2_bgm.wav",
            "tier3_bgm.wav",
            "tier4_bgm.wav",
        ]
        for name in expected_audios:
            p = audio_dir / name
            self.assertTrue(p.exists(), f"Thiếu tệp âm thanh mẫu: {name}")
            self.assertGreater(p.stat().st_size, 1000)

        expected_videos = [
            "idle.mp4",
            "tier1_cute.mp4",
            "tier2_kpop.mp4",
            "tier3_sexy.mp4",
            "tier4_ultimate.mp4",
        ]
        for name in expected_videos:
            p = video_dir / name
            self.assertTrue(p.exists(), f"Thiếu tệp video mẫu: {name}")
            self.assertGreater(p.stat().st_size, 1000)

    def test_02_room_design_and_presets(self) -> None:
        """Kiểm tra cập nhật khung hình, phong cách thiết kế phòng live và đảm bảo MC mặc định ẩn khỏi khung hình."""
        cfg = self.cfg_mgr.get_config()
        # Mặc định show_mc_subtitle phải là False để khung hình chỉ có Idol
        self.assertFalse(cfg["room_design"]["widgets"]["show_mc_subtitle"])

        updated = self.cfg_mgr.apply_preset("kawaii_pink")
        self.assertEqual(updated["theme_preset"], "kawaii_pink")
        self.assertEqual(updated["particle_effect"], "floating_hearts")

        custom_room = self.cfg_mgr.update_room_design({
            "aspect_ratio": "16:9",
            "camera_zoom": 1.25,
            "room_title": "PHÒNG LIVE TEST",
        })
        self.assertEqual(custom_room["aspect_ratio"], "16:9")
        self.assertEqual(custom_room["camera_zoom"], 1.25)
        self.assertEqual(custom_room["room_title"], "PHÒNG LIVE TEST")
        self.cfg_mgr.reset_to_default()

    async def test_03_gift_tiers_combo_and_vip_interrupt(self) -> None:
        """
        Kiểm tra:
        - Tặng 1 Hoa hồng (1 xu) -> Kích hoạt nhảy ngay Tier 1.
        - Tặng Combo 50 Hoa hồng (50 xu) -> Cộng dồn thành Tier 2 và xếp vào hàng đợi.
        - Tặng 1 Sư Tử Vàng (1500 xu - Tier 4) -> Ngắt ưu tiên VIP ngay lập tức!
        """
        self.assertEqual(self.dance_engine.current_tier_id, "idle")

        # 1. Tặng 1 Hoa hồng (1 xu) -> Nhảy ngay Tier 1
        ev1 = await self.dance_engine.process_gift("Fan A", "rose", quantity=1)
        self.assertEqual(ev1["tier_id"], "tier_1")
        self.assertEqual(ev1["action_taken"], "started_immediately")
        self.assertEqual(self.dance_engine.current_tier_id, "tier_1")

        # 2. Tặng Combo 50 Hoa hồng (50 xu) -> Nâng lên Tier 2, vào hàng đợi vì Tier 2 < vip_interrupt_min_tier (3)
        ev2 = await self.dance_engine.process_gift("Fan B", "rose", quantity=50)
        self.assertEqual(ev2["total_coins"], 50)
        self.assertEqual(ev2["tier_id"], "tier_2")
        self.assertEqual(ev2["action_taken"], "queued")
        self.assertEqual(len(self.dance_engine.queue), 1)

        # 3. Đại gia tặng 1 Sư Tử Vàng (1500 xu - Tier 4) -> Ngắt ưu tiên VIP ngay lập tức!
        ev3 = await self.dance_engine.process_gift("Đại Gia C", "lion", quantity=1)
        self.assertEqual(ev3["tier_id"], "tier_4")
        self.assertEqual(ev3["action_taken"], "vip_interrupted")
        self.assertEqual(self.dance_engine.current_tier_id, "tier_4")
        # Lượt nhảy Tier 1 đang dở của Fan A được bảo toàn lại vào hàng đợi (tổng cộng 2 lượt chờ: Tier 2 và Tier 1)
        self.assertEqual(len(self.dance_engine.queue), 2)
        self.assertEqual(self.dance_engine.queue[0].tier_id, "tier_2")
        self.assertEqual(self.dance_engine.queue[1].tier_id, "tier_1")

        # Kiểm tra Bảng Phong Thần (Leaderboard)
        lb = self.dance_engine.get_leaderboard()
        self.assertEqual(lb[0]["name"], "Đại Gia C")
        self.assertEqual(lb[0]["coins"], 1500)

    async def test_04_offscreen_mc_hype_generation(self) -> None:
        """Kiểm tra tạo lời thoại khuấy động của Off-Screen MC cho quà tặng và bình luận."""
        gift_event = {
            "sender_name": "Chủ Tịch Long",
            "gift_name": "Sư Tử Vàng",
            "quantity": 1,
            "total_coins": 1500,
            "tier_id": "tier_4",
            "tier_name": "Siêu Vũ Đạo Vũ Trụ Tối Thượng",
        }
        callout = self.mc_engine.generate_gift_callout_text(gift_event)
        self.assertIn("Chủ Tịch Long", callout)
        self.assertIn("Sư Tử Vàng", callout)

        chat_reply = await self.mc_engine.generate_chat_response_text("Minh", "Idol nhảy bài mới đi!")
        self.assertIn("Minh", chat_reply)

    async def test_05_fastapi_routes_and_mc_speak(self) -> None:
        """Kiểm tra tích hợp các API của máy chủ FastAPI và sinh giọng nói MC."""
        import httpx
        from main import app

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            # Kiểm tra trang Studio & Stage
            r_studio = await client.get("/studio")
            self.assertEqual(r_studio.status_code, 200)
            self.assertIn("LIVE STUDIO PRO", r_studio.text)

            r_stage = await client.get("/stage")
            self.assertEqual(r_stage.status_code, 200)
            self.assertIn("idolStageCanvas", r_stage.text)

            # Kiểm tra API lấy trạng thái
            r_state = await client.get("/api/state")
            self.assertEqual(r_state.status_code, 200)
            data = r_state.json()
            self.assertIn("config", data)
            self.assertIn("presets", data)

            # Kiểm tra API bắn quà tặng
            r_gift = await client.post(
                "/api/event/gift",
                json={"sender_name": "Đại Gia Test", "gift_id": "sports_car", "quantity": 1},
            )
            self.assertEqual(r_gift.status_code, 200)
            gift_res = r_gift.json()
            self.assertEqual(gift_res["gift_event"]["tier_id"], "tier_3")
            self.assertIsNotNone(gift_res["mc_record"])
            self.assertTrue(
                gift_res["mc_record"]["audio_url"].startswith("/assets/audio/tts_cache/"),
                f"Expected valid audio_url, got: {gift_res['mc_record']}",
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
