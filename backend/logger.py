"""
Module cấu hình ghi log tập trung cho toàn bộ hệ thống AI Livestream.
Tuân thủ quy tắc tương thích Windows (pathlib, encoding='utf-8').
"""
import sys
from pathlib import Path
from loguru import logger

# Đảm bảo console trên Windows luôn xuất UTF-8 không bị lỗi cp1252 khi in tiếng Việt
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

BASE_DIR = Path(__file__).resolve().parent.parent
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Xóa handler mặc định và thiết lập định dạng chuẩn
logger.remove()
logger.add(
    sys.stdout,
    format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
    level="INFO",
)
logger.add(
    str(LOG_DIR / "ai_livestream.log"),
    rotation="10 MB",
    retention="7 days",
    encoding="utf-8",
    format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} - {message}",
    level="DEBUG",
)


def get_logger(module_name: str):
    """Trả về logger gắn nhãn tên module."""
    return logger.bind(module=module_name)
