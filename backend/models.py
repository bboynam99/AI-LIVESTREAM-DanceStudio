"""
Định nghĩa các mô hình dữ liệu (Pydantic Schemas) cho hệ thống AI Livestream Idol Dance.
"""
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


class GiftEventRequest(BaseModel):
    """Dữ liệu sự kiện khán giả tặng quà."""
    sender_name: str = Field(default="Khán Giả Ẩn Danh", description="Tên khán giả tặng quà")
    gift_id: str = Field(default="rose", description="Mã quà tặng trong danh mục")
    gift_name: Optional[str] = Field(default=None, description="Tên hiển thị của quà")
    gift_icon: Optional[str] = Field(default=None, description="Biểu tượng quà tặng")
    coins_per_unit: Optional[int] = Field(default=None, description="Giá trị xu mỗi đơn vị quà")
    quantity: int = Field(default=1, ge=1, le=9999, description="Số lượng quà combo")


class ChatEventRequest(BaseModel):
    """Dữ liệu sự kiện khán giả bình luận."""
    sender_name: str = Field(default="Fan Cứng", description="Tên người bình luận")
    message: str = Field(..., min_length=1, max_length=500, description="Nội dung bình luận")


class MCSpeakRequest(BaseModel):
    """Yêu cầu MC nói trực tiếp nội dung tùy chỉnh."""
    text: str = Field(..., min_length=1, max_length=600, description="Lời thoại MC cần phát")
    emotion: str = Field(default="hype", description="Sắc thái giọng (hype, cute, vip)")
    sfx: Optional[str] = Field(default="airhorn", description="Hiệu ứng âm thanh đi kèm")


class ManualDanceRequest(BaseModel):
    """Yêu cầu chuyển điệu nhảy thủ công từ bảng điều khiển."""
    tier_id: str = Field(..., description="Mã tier điệu nhảy (idle, tier_1, tier_2, tier_3, tier_4)")
    duration_sec: Optional[int] = Field(default=None, description="Thời lượng nhảy tùy chỉnh")
    reason: str = Field(default="Đạo diễn chọn bài", description="Lý do kích hoạt")


class RoomDesignUpdate(BaseModel):
    """Cập nhật thiết kế phòng live và khung hình."""
    room_design: Dict[str, Any]


class MCConfigUpdate(BaseModel):
    """Cập nhật cấu hình MC khuấy động."""
    mc_config: Dict[str, Any]


class PresetApplyRequest(BaseModel):
    """Yêu cầu áp dụng nhanh một chủ đề phòng live."""
    preset_id: str = Field(..., description="Mã preset trong room_presets.json")
