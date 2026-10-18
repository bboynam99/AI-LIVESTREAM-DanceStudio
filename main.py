"""
Máy Chủ Điều Phối Trung Tâm - Hệ Thống AI Livestream Idol Dance & Off-Screen MC.
Cung cấp:
- Bàn Đạo Diễn & Thiết Kế Phòng Live trực quan tại: http://127.0.0.1:8000/studio (hoặc /)
- Màn Hình Sân Khấu Phát Sóng (OBS Browser Source) tại: http://127.0.0.1:8000/stage
- Hệ thống WebSocket đồng bộ thời gian thực (< 10ms) giữa Bàn Thiết Kế và Sân Khấu.
"""
import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, Any, Set
from dotenv import load_dotenv
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.logger import get_logger
from backend.config_manager import ConfigManager
from backend.dance_engine import DanceEngine
from backend.mc_engine import MCEngine
from backend.live_connector import LiveConnector
from backend.rtmp_streamer import RTMPHelper
from backend.sample_generator import ensure_sample_assets
from backend.models import (
    GiftEventRequest,
    ChatEventRequest,
    MCSpeakRequest,
    ManualDanceRequest,
    RoomDesignUpdate,
    MCConfigUpdate,
    PresetApplyRequest,
)

load_dotenv()
log = get_logger("MainServer")

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR / "frontend"
ASSETS_DIR = BASE_DIR / "assets"
ASSETS_DIR.mkdir(parents=True, exist_ok=True)


class ConnectionManager:
    """Quản lý kết nối WebSocket thời gian thực cho toàn bộ màn hình Stage và Studio."""

    def __init__(self) -> None:
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.add(websocket)
        log.debug(f"Client WebSocket mới đã kết nối. Tổng số: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket) -> None:
        self.active_connections.discard(websocket)
        log.debug(f"Client WebSocket đã ngắt kết nối. Còn lại: {len(self.active_connections)}")

    async def broadcast(self, payload: Dict[str, Any]) -> None:
        if not self.active_connections:
            return
        message = json.dumps(payload, ensure_ascii=False)
        stale_clients: Set[WebSocket] = set()
        for ws in list(self.active_connections):
            try:
                await ws.send_text(message)
            except Exception:
                stale_clients.add(ws)
        for ws in stale_clients:
            self.active_connections.discard(ws)


ws_manager = ConnectionManager()
config_manager = ConfigManager()
dance_engine = DanceEngine(
    config_manager=config_manager,
    broadcast_callback=ws_manager.broadcast,
)
mc_engine = MCEngine(
    config_manager=config_manager,
    broadcast_callback=ws_manager.broadcast,
    state_provider=dance_engine.get_state,
)
live_connector = LiveConnector(
    dance_engine=dance_engine,
    mc_engine=mc_engine,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Khởi tạo tài nguyên mẫu và chạy các tiến trình nền khi Server bắt đầu."""
    log.info("Đang khởi động Hệ thống AI Livestream Idol Dance & Off-Screen MC...")
    await asyncio.to_thread(ensure_sample_assets)
    await dance_engine.start()
    await mc_engine.start()
    log.info("Hệ thống đã sẵn sàng phục vụ Livestream!")
    yield
    log.info("Đang đóng các tiến trình nền...")
    await live_connector.set_auto_simulator(False)
    await mc_engine.stop()
    await dance_engine.stop()


app = FastAPI(
    title="AI Livestream Idol Dance & Off-Screen MC Studio",
    description="Hệ thống Livestream Idol nhảy theo giá trị quà tặng kèm MC khuấy động ngoài khung hình",
    version="1.0.0",
    lifespan=lifespan,
)

# Mount thư mục tài nguyên tĩnh
app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")
app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


def build_full_snapshot() -> Dict[str, Any]:
    """Tạo gói dữ liệu trạng thái tổng hợp của toàn hệ thống."""
    cfg = config_manager.get_config()
    aspect = cfg.get("room_design", {}).get("aspect_ratio", "9:16")
    port = int(os.getenv("SERVER_PORT", "8000"))
    return {
        "config": cfg,
        "presets": config_manager.get_presets(),
        "state": dance_engine.get_state(),
        "mc_history": mc_engine.mc_history[:15],
        "auto_simulator_enabled": live_connector.auto_simulator_enabled,
        "streaming_guide": RTMPHelper.get_streaming_guide(port=port, aspect_ratio=aspect),
    }


@app.get("/")
async def root_page() -> FileResponse:
    """Trang chủ mở trực tiếp Bàn Đạo Diễn & Thiết Kế Phòng Live (Studio)."""
    return FileResponse(str(FRONTEND_DIR / "studio.html"))


@app.get("/studio")
async def studio_page() -> FileResponse:
    """Giao diện Bàn Đạo Diễn & Thiết Kế Phòng Live."""
    return FileResponse(str(FRONTEND_DIR / "studio.html"))


@app.get("/stage")
async def stage_page() -> FileResponse:
    """Giao diện Sân Khấu Phát Sóng (chỉ có Idol & Overlay phòng live, dùng cho OBS/RTMP)."""
    return FileResponse(str(FRONTEND_DIR / "stage.html"))


@app.get("/api/state")
async def get_system_state() -> JSONResponse:
    """Lấy toàn bộ cấu hình và trạng thái hiện tại của phòng live."""
    return JSONResponse(content=build_full_snapshot())


@app.post("/api/event/gift")
async def trigger_gift_event(req: GiftEventRequest) -> JSONResponse:
    """Xử lý sự kiện khán giả tặng quà -> Đổi điệu nhảy theo giá trị quà & kích hoạt MC hô quà."""
    try:
        gift_event = await dance_engine.process_gift(
            sender_name=req.sender_name,
            gift_id=req.gift_id,
            quantity=req.quantity,
            custom_name=req.gift_name,
            custom_icon=req.gift_icon,
            custom_coins=req.coins_per_unit,
        )
        mc_record = await mc_engine.handle_gift_event(gift_event)
        return JSONResponse(content={
            "status": "ok",
            "gift_event": gift_event,
            "mc_record": mc_record,
            "state": dance_engine.get_state(),
        })
    except Exception as exc:
        log.error(f"Lỗi API /api/event/gift: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/event/chat")
async def trigger_chat_event(req: ChatEventRequest) -> JSONResponse:
    """Xử lý sự kiện khán giả bình luận -> MC trả lời và khuấy động phòng live."""
    try:
        mc_record = await mc_engine.handle_chat_event(
            sender_name=req.sender_name,
            message=req.message,
        )
        await ws_manager.broadcast({
            "type": "chat_message",
            "sender_name": req.sender_name,
            "message": req.message,
        })
        return JSONResponse(content={
            "status": "ok",
            "mc_record": mc_record,
        })
    except Exception as exc:
        log.error(f"Lỗi API /api/event/chat: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/mc/speak")
async def trigger_mc_speak(req: MCSpeakRequest) -> JSONResponse:
    """Cho phép người dùng nhập lời thoại bất kỳ để MC nói ngay lập tức."""
    try:
        mc_record = await mc_engine.speak(
            text=req.text,
            trigger_type="director_mic",
            sfx=req.sfx,
        )
        return JSONResponse(content={"status": "ok", "mc_record": mc_record})
    except Exception as exc:
        log.error(f"Lỗi API /api/mc/speak: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/dance/manual")
async def manual_dance_switch(req: ManualDanceRequest) -> JSONResponse:
    """Đổi điệu nhảy thủ công từ bàn điều khiển."""
    try:
        state = await dance_engine.trigger_manual_dance(
            tier_id=req.tier_id,
            duration_sec=req.duration_sec,
            reason=req.reason,
        )
        return JSONResponse(content={"status": "ok", "state": state})
    except Exception as exc:
        log.error(f"Lỗi API /api/dance/manual: {exc}")
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/dance/skip")
async def skip_dance() -> JSONResponse:
    """Chuyển sang lượt nhảy tiếp theo trong hàng đợi hoặc quay về Idle."""
    state = await dance_engine.skip_current_dance()
    return JSONResponse(content={"status": "ok", "state": state})


@app.post("/api/dance/clear_queue")
async def clear_dance_queue() -> JSONResponse:
    """Xóa toàn bộ hàng đợi vũ đạo."""
    state = await dance_engine.clear_queue()
    return JSONResponse(content={"status": "ok", "state": state})


@app.post("/api/stats/reset")
async def reset_stats() -> JSONResponse:
    """Đặt lại thống kê xu và Bảng Phong Thần."""
    state = await dance_engine.reset_session_stats()
    return JSONResponse(content={"status": "ok", "state": state})


@app.post("/api/config/room")
async def update_room_design(req: RoomDesignUpdate) -> JSONResponse:
    """Cập nhật cấu hình khung hình và thiết kế phòng live theo thời gian thực."""
    updated = config_manager.update_room_design(req.room_design)
    full_cfg = config_manager.get_config()
    await ws_manager.broadcast({
        "type": "config_updated",
        "config": full_cfg,
    })
    return JSONResponse(content={"status": "ok", "room_design": updated, "config": full_cfg})


@app.post("/api/config/mc")
async def update_mc_settings(req: MCConfigUpdate) -> JSONResponse:
    """Cập nhật cấu hình giọng nói và tần suất khuấy động của MC."""
    updated = config_manager.update_mc_config(req.mc_config)
    full_cfg = config_manager.get_config()
    await ws_manager.broadcast({
        "type": "config_updated",
        "config": full_cfg,
    })
    return JSONResponse(content={"status": "ok", "mc_config": updated, "config": full_cfg})


@app.post("/api/config/preset")
async def apply_room_preset(req: PresetApplyRequest) -> JSONResponse:
    """Áp dụng nhanh một chủ đề thiết kế phòng live."""
    updated = config_manager.apply_preset(req.preset_id)
    full_cfg = config_manager.get_config()
    await ws_manager.broadcast({
        "type": "config_updated",
        "config": full_cfg,
    })
    return JSONResponse(content={"status": "ok", "room_design": updated, "config": full_cfg})


@app.post("/api/config/reset")
async def reset_all_config() -> JSONResponse:
    """Khôi phục cấu hình mặc định."""
    full_cfg = config_manager.reset_to_default()
    await ws_manager.broadcast({
        "type": "config_updated",
        "config": full_cfg,
    })
    return JSONResponse(content={"status": "ok", "config": full_cfg})


TIER_VIDEO_FILENAMES: Dict[str, str] = {
    "idle": "idle.mp4",
    "tier_1": "tier1_cute.mp4",
    "tier_2": "tier2_kpop.mp4",
    "tier_3": "tier3_sexy.mp4",
    "tier_4": "tier4_ultimate.mp4",
}


@app.post("/api/videos/upload/{tier_id}")
async def upload_real_person_video(tier_id: str, request: Request) -> JSONResponse:
    """
    Nhận file video người thật (.mp4 / .webm) tải lên trực tiếp từ Bàn Đạo Diễn Studio,
    lưu vào assets/videos/ và tự động chuyển phòng live sang chế độ Video Người Thật (video_loop).
    """
    import time

    if tier_id not in TIER_VIDEO_FILENAMES:
        raise HTTPException(status_code=400, detail=f"Tier '{tier_id}' không hợp lệ.")
    try:
        video_bytes = await request.body()
        if not video_bytes or len(video_bytes) < 256:
            raise HTTPException(status_code=400, detail="Dữ liệu tệp video trống hoặc không hợp lệ.")

        videos_dir = ASSETS_DIR / "videos"
        videos_dir.mkdir(parents=True, exist_ok=True)
        filename = TIER_VIDEO_FILENAMES[tier_id]
        target_path = videos_dir / filename

        await asyncio.to_thread(target_path.write_bytes, video_bytes)

        versioned_url = f"/assets/videos/{filename}?v={int(time.time())}"
        full_cfg = config_manager.update_tier_video(tier_id, versioned_url)
        current_state = dance_engine.get_state()

        await ws_manager.broadcast({
            "type": "config_updated",
            "config": full_cfg,
        })
        await ws_manager.broadcast({
            "type": "state_sync",
            "state": current_state,
        })

        size_mb = round(len(video_bytes) / (1024 * 1024), 2)
        log.info(f"Đã tải lên video người thật [{tier_id}] -> {target_path} ({size_mb} MB)")
        return JSONResponse(content={
            "status": "ok",
            "tier_id": tier_id,
            "video_url": versioned_url,
            "size_mb": size_mb,
            "config": full_cfg,
            "state": current_state,
        })
    except HTTPException:
        raise
    except Exception as exc:
        log.error(f"Lỗi khi tải lên video cho {tier_id}: {exc}")
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/simulator/toggle")
async def toggle_crowd_simulator(request: Request) -> JSONResponse:
    """Bật/tắt chế độ tự động giả lập khán giả tặng quà và bình luận."""
    body = await request.json()
    enabled = bool(body.get("enabled", not live_connector.auto_simulator_enabled))
    res = await live_connector.set_auto_simulator(enabled)
    await ws_manager.broadcast({
        "type": "simulator_status",
        "auto_simulator_enabled": res["auto_simulator_enabled"],
    })
    return JSONResponse(content={"status": "ok", **res})


@app.post("/api/webhook/live")
async def universal_live_webhook(request: Request) -> JSONResponse:
    """
    Endpoint nhận Webhook từ TikFinity / Streamer.bot / TikTokLive.
    Hỗ trợ cả sự kiện 'gift' và 'chat'.
    """
    try:
        payload = await request.json()
        event_type = str(payload.get("event", payload.get("type", "gift"))).lower()
        sender = str(payload.get("username", payload.get("nickname", payload.get("sender_name", "Khán Giả TikTok"))))

        if event_type == "chat":
            msg = str(payload.get("comment", payload.get("message", "Thả tim cho Idol!")))
            mc_record = await mc_engine.handle_chat_event(sender, msg)
            return JSONResponse(content={"status": "ok", "mc_record": mc_record})

        gift_id = str(payload.get("gift_id", "custom")).lower()
        gift_name = payload.get("gift_name", payload.get("giftName", "Quà TikTok"))
        coins = int(payload.get("diamondCount", payload.get("coins", 10)))
        qty = int(payload.get("repeatCount", payload.get("quantity", 1)))

        gift_event = await dance_engine.process_gift(
            sender_name=sender,
            gift_id=gift_id,
            quantity=qty,
            custom_name=gift_name,
            custom_coins=coins,
        )
        mc_record = await mc_engine.handle_gift_event(gift_event)
        return JSONResponse(content={"status": "ok", "gift_event": gift_event, "mc_record": mc_record})
    except Exception as exc:
        log.error(f"Lỗi xử lý Webhook: {exc}")
        raise HTTPException(status_code=400, detail=str(exc))


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    """Kênh giao tiếp thời gian thực giữa Server với Stage và Studio."""
    await ws_manager.connect(websocket)
    try:
        await websocket.send_text(
            json.dumps({"type": "init_sync", **build_full_snapshot()}, ensure_ascii=False)
        )
        while True:
            raw_msg = await websocket.receive_text()
            data = json.loads(raw_msg)
            if data.get("type") == "ping":
                await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception as exc:
        log.debug(f"Đóng kết nối WebSocket: {exc}")
        ws_manager.disconnect(websocket)


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("SERVER_HOST", "127.0.0.1")
    port = int(os.getenv("SERVER_PORT", "8000"))
    uvicorn.run("main:app", host=host, port=port, reload=False)
