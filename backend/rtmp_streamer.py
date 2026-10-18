"""
Module Hỗ Trợ Xuất Luồng Phát Sóng RTMP Bằng Phần Cứng NVIDIA NVENC (GTX 1060 6GB).
Cung cấp lệnh chuẩn hóa và hướng dẫn kết nối OBS Studio Browser Source / FFmpeg NVENC.
"""
from typing import Dict, Any
from backend.logger import get_logger

log = get_logger("RTMPStreamer")


class RTMPHelper:
    """Cung cấp thông số cấu hình OBS và lệnh FFmpeg tối ưu cho GTX 1060 6GB."""

    @staticmethod
    def get_streaming_guide(host: str = "127.0.0.1", port: int = 8000, aspect_ratio: str = "9:16") -> Dict[str, Any]:
        """Trả về thông số cấu hình phát sóng chuẩn cho OBS Studio và FFmpeg NVENC."""
        if aspect_ratio == "16:9":
            width, height = 1920, 1080
        elif aspect_ratio == "1:1":
            width, height = 1080, 1080
        else:
            width, height = 1080, 1920

        stage_url = f"http://{host}:{port}/stage"
        transparent_url = f"http://{host}:{port}/stage?transparent=1"

        ffmpeg_nvenc_cmd = (
            f'ffmpeg -f gdigrab -framerate 60 -i title="AI IDOL STAGE" '
            f'-c:v h264_nvenc -preset p4 -tune ll -b:v 6000k -maxrate 6500k -bufsize 12000k '
            f'-pix_fmt yuv420p -g 120 -c:a aac -b:a 160k -f flv "rtmp://your-rtmp-server/live/stream-key"'
        )

        return {
            "stage_url": stage_url,
            "transparent_stage_url": transparent_url,
            "recommended_resolution": f"{width}x{height}",
            "width": width,
            "height": height,
            "fps": 60,
            "gpu_encoder": "NVIDIA NVENC H.264 (GTX 1060 6GB Hardware Encoder)",
            "ffmpeg_nvenc_command": ffmpeg_nvenc_cmd,
        }
