"""
Module quản lý cấu hình hệ thống (Đọc/Ghi JSON an toàn với UTF-8 và pathlib).
Hỗ trợ khôi phục mặc định và áp dụng các Preset thiết kế phòng live.
"""
import copy
import json
from pathlib import Path
from typing import Dict, Any
from backend.logger import get_logger

log = get_logger("ConfigManager")

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
DEFAULT_CONFIG_PATH = CONFIG_DIR / "default_config.json"
ACTIVE_CONFIG_PATH = CONFIG_DIR / "active_config.json"
PRESETS_PATH = CONFIG_DIR / "room_presets.json"


class ConfigManager:
    """Quản lý cấu hình phòng live, điệu nhảy, quà tặng và MC."""

    def __init__(self) -> None:
        self._config: Dict[str, Any] = {}
        self._presets: Dict[str, Any] = {}
        self.load_all()

    def load_all(self) -> None:
        """Tải cấu hình đang hoạt động (hoặc mặc định) và danh sách presets."""
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            default_data = self._read_json(DEFAULT_CONFIG_PATH)

            if ACTIVE_CONFIG_PATH.exists():
                active_data = self._read_json(ACTIVE_CONFIG_PATH)
                # Gộp cấu hình mặc định với cấu hình đang lưu để tránh thiếu khóa mới
                self._config = self._deep_merge(default_data, active_data)
            else:
                self._config = copy.deepcopy(default_data)
                self.save_config()

            if PRESETS_PATH.exists():
                presets_data = self._read_json(PRESETS_PATH)
                self._presets = presets_data.get("presets", {})
            log.info("Đã tải cấu hình hệ thống thành công.")
        except Exception as exc:
            log.error(f"Lỗi khi tải cấu hình: {exc}")
            raise

    def _read_json(self, file_path: Path) -> Dict[str, Any]:
        """Đọc tệp JSON với encoding UTF-8 tường minh."""
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as exc:
            log.error(f"Không thể đọc tệp JSON {file_path}: {exc}")
            return {}

    def save_config(self) -> bool:
        """Lưu cấu hình hiện tại xuống tệp active_config.json."""
        try:
            with open(ACTIVE_CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self._config, f, ensure_ascii=False, indent=2)
            log.debug("Đã lưu cấu hình vào active_config.json.")
            return True
        except Exception as exc:
            log.error(f"Lỗi khi lưu cấu hình: {exc}")
            return False

    def get_config(self) -> Dict[str, Any]:
        """Trả về bản sao cấu hình hiện tại."""
        return copy.deepcopy(self._config)

    def get_presets(self) -> Dict[str, Any]:
        """Trả về danh sách các preset thiết kế phòng live."""
        return copy.deepcopy(self._presets)

    def update_room_design(self, new_design: Dict[str, Any]) -> Dict[str, Any]:
        """Cập nhật thiết kế khung hình và phòng live."""
        try:
            current_design = self._config.get("room_design", {})
            self._config["room_design"] = self._deep_merge(current_design, new_design)
            self.save_config()
            log.info("Đã cập nhật cấu hình thiết kế phòng live.")
            return self.get_config()["room_design"]
        except Exception as exc:
            log.error(f"Lỗi khi cập nhật room_design: {exc}")
            return self._config.get("room_design", {})

    def update_mc_config(self, new_mc: Dict[str, Any]) -> Dict[str, Any]:
        """Cập nhật cấu hình MC khuấy động."""
        try:
            current_mc = self._config.get("mc_config", {})
            self._config["mc_config"] = self._deep_merge(current_mc, new_mc)
            self.save_config()
            log.info("Đã cập nhật cấu hình MC.")
            return self.get_config()["mc_config"]
        except Exception as exc:
            log.error(f"Lỗi khi cập nhật mc_config: {exc}")
            return self._config.get("mc_config", {})

    def apply_preset(self, preset_id: str) -> Dict[str, Any]:
        """Áp dụng nhanh một chủ đề thiết kế phòng live."""
        try:
            if preset_id not in self._presets:
                raise ValueError(f"Preset '{preset_id}' không tồn tại.")
            preset = self._presets[preset_id]
            room_design = self._config.get("room_design", {})
            room_design["theme_preset"] = preset_id
            room_design["particle_effect"] = preset.get("particle_effect", "neon_sparks")
            room_design["frame_border_style"] = preset.get("frame_border_style", "neon_glow")
            room_design["idol_character_style"] = preset.get("idol_character_style", "neon_queen")
            self._config["room_design"] = room_design
            self.save_config()
            log.info(f"Đã áp dụng preset phòng live: {preset_id}")
            return self.get_config()["room_design"]
        except Exception as exc:
            log.error(f"Lỗi khi áp dụng preset {preset_id}: {exc}")
            return self._config.get("room_design", {})

    def update_tier_video(self, tier_id: str, video_url: str) -> Dict[str, Any]:
        """Cập nhật đường dẫn video người thật (.mp4) cho một tầng vũ đạo và tự động bật chế độ video_loop."""
        try:
            tiers = self._config.get("dance_tiers", {})
            if tier_id not in tiers:
                raise ValueError(f"Tier '{tier_id}' không hợp lệ.")
            tiers[tier_id]["video_file"] = video_url
            self._config.setdefault("room_design", {})["render_mode"] = "video_loop"
            self.save_config()
            log.info(f"Đã cập nhật video người thật cho {tier_id}: {video_url}")
            return self.get_config()
        except Exception as exc:
            log.error(f"Lỗi khi cập nhật video cho {tier_id}: {exc}")
            raise

    def reset_to_default(self) -> Dict[str, Any]:
        """Khôi phục toàn bộ cấu hình về mặc định ban đầu và nạp lại danh sách presets."""
        try:
            default_data = self._read_json(DEFAULT_CONFIG_PATH)
            self._config = copy.deepcopy(default_data)
            if PRESETS_PATH.exists():
                presets_data = self._read_json(PRESETS_PATH)
                self._presets = presets_data.get("presets", {})
            self.save_config()
            log.info("Đã khôi phục cấu hình mặc định.")
            return self.get_config()
        except Exception as exc:
            log.error(f"Lỗi khi khôi phục mặc định: {exc}")
            return self._config

    @staticmethod
    def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
        """Hợp nhất đệ quy 2 dictionary."""
        result = copy.deepcopy(base)
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = ConfigManager._deep_merge(result[key], value)
            else:
                result[key] = copy.deepcopy(value)
        return result
