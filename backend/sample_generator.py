"""
Module tự động khởi tạo Tài nguyên Mẫu (Nhạc nền EDM/K-Pop theo BPM & Video Loop Idol nhảy H.264).
Giúp hệ thống chạy thử nghiệm đầy đủ 100% tính năng (cả chế độ 3D Idol và chế độ Video Loop)
ngay lập tức trên máy tính mà không cần tải tệp nặng từ Internet.
"""
import math
import subprocess
import wave
from pathlib import Path
from typing import Dict, Any, Tuple
import cv2
import numpy as np
from backend.logger import get_logger

log = get_logger("SampleGenerator")

BASE_DIR = Path(__file__).resolve().parent.parent
VIDEO_DIR = BASE_DIR / "assets" / "videos"
AUDIO_DIR = BASE_DIR / "assets" / "audio"


def ensure_sample_assets() -> None:
    """Kiểm tra và tự động sinh nhạc nền (.wav) cùng video mẫu (.mp4) nếu chưa tồn tại."""
    try:
        VIDEO_DIR.mkdir(parents=True, exist_ok=True)
        AUDIO_DIR.mkdir(parents=True, exist_ok=True)

        tiers_spec: Dict[str, Dict[str, Any]] = {
            "idle": {
                "audio": AUDIO_DIR / "idle_bgm.wav",
                "video": VIDEO_DIR / "idle.mp4",
                "bpm": 105,
                "root_freq": 220.0,
                "color_bgr": (254, 242, 0),
                "label": "IDLE GROOVE",
            },
            "tier_1": {
                "audio": AUDIO_DIR / "tier1_bgm.wav",
                "video": VIDEO_DIR / "tier1_cute.mp4",
                "bpm": 120,
                "root_freq": 261.63,
                "color_bgr": (203, 107, 255),
                "label": "TIER 1 - CUTE HEART DANCE",
            },
            "tier_2": {
                "audio": AUDIO_DIR / "tier2_bgm.wav",
                "video": VIDEO_DIR / "tier2_kpop.mp4",
                "bpm": 130,
                "root_freq": 293.66,
                "color_bgr": (247, 85, 168),
                "label": "TIER 2 - KPOP SHUFFLE",
            },
            "tier_3": {
                "audio": AUDIO_DIR / "tier3_bgm.wav",
                "video": VIDEO_DIR / "tier3_sexy.mp4",
                "bpm": 140,
                "root_freq": 329.63,
                "color_bgr": (11, 158, 245),
                "label": "TIER 3 - VIP CLUB DANCE",
            },
            "tier_4": {
                "audio": AUDIO_DIR / "tier4_bgm.wav",
                "video": VIDEO_DIR / "tier4_ultimate.mp4",
                "bpm": 152,
                "root_freq": 392.00,
                "color_bgr": (68, 68, 239),
                "label": "TIER 4 - ULTIMATE ENCORE",
            },
        }

        for tier_id, spec in tiers_spec.items():
            audio_path: Path = spec["audio"]
            if not audio_path.exists() or audio_path.stat().st_size < 1000:
                log.info(f"Đang tạo nhạc nền điện tử mẫu cho {tier_id}: {audio_path.name}")
                _generate_edm_beat_wav(
                    file_path=audio_path,
                    bpm=int(spec["bpm"]),
                    root_freq=float(spec["root_freq"]),
                    intensity=0.35 if tier_id == "idle" else 0.75,
                    duration_sec=8.0,
                )

            video_path: Path = spec["video"]
            if not video_path.exists() or video_path.stat().st_size < 1000:
                log.info(f"Đang tạo video loop Idol mẫu cho {tier_id}: {video_path.name}")
                _generate_idol_loop_mp4(
                    file_path=video_path,
                    tier_id=tier_id,
                    bpm=int(spec["bpm"]),
                    color_bgr=spec["color_bgr"],
                    label=str(spec["label"]),
                    duration_sec=4.0,
                )
    except Exception as exc:
        log.error(f"Lỗi khi khởi tạo tài nguyên mẫu: {exc}")


def _generate_edm_beat_wav(
    file_path: Path,
    bpm: int,
    root_freq: float,
    intensity: float = 0.7,
    duration_sec: float = 8.0,
) -> None:
    """
    Tổng hợp bản nhạc EDM/Dance Loop chuẩn nhịp BPM (Kick + Hi-hat + Bass + Synth Arpeggio).
    """
    sample_rate = 44100
    total_samples = int(sample_rate * duration_sec)
    t = np.linspace(0, duration_sec, total_samples, endpoint=False)

    beat_period = 60.0 / bpm
    beat_phase = (t % beat_period) / beat_period

    # 1. Trống Kick (Tần số quét từ 130Hz xuống 42Hz mỗi nhịp)
    kick_env = np.exp(-beat_phase * 14.0)
    kick_freq = 45.0 + 95.0 * np.exp(-beat_phase * 25.0)
    kick = np.sin(2.0 * np.pi * kick_freq * (t % beat_period)) * kick_env * 0.65

    # 2. Hi-hat ở nửa nhịp (Off-beat)
    half_phase = ((t + beat_period * 0.5) % beat_period) / beat_period
    rng = np.random.default_rng(seed=bpm)
    noise = rng.uniform(-1.0, 1.0, total_samples)
    hihat_env = np.exp(-half_phase * 35.0)
    hihat = noise * hihat_env * (0.22 * intensity)

    # 3. Giai điệu Synth Arpeggio (4 nốt hợp âm xoay vòng)
    ratios = [1.0, 1.25, 1.5, 2.0] if bpm < 135 else [1.0, 1.2, 1.5, 1.8, 2.0, 1.5, 1.2, 1.0]
    step_period = beat_period / 2.0
    step_indices = (t / step_period).astype(int) % len(ratios)
    note_freqs = np.array([root_freq * ratios[i] for i in step_indices])
    step_phase = (t % step_period) / step_period
    synth_env = np.exp(-step_phase * 5.5) * intensity
    synth = (
        0.30 * np.sin(2.0 * np.pi * note_freqs * t)
        + 0.15 * np.sin(2.0 * np.pi * (note_freqs * 0.5) * t)
    ) * synth_env

    # Tổng hợp & chuẩn hóa biên độ 16-bit PCM
    mix = np.tanh((kick + hihat + synth) * 1.1)
    pcm16 = (mix * 32767 * 0.85).astype(np.int16)

    with wave.open(str(file_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm16.tobytes())


def _generate_idol_loop_mp4(
    file_path: Path,
    tier_id: str,
    bpm: int,
    color_bgr: Tuple[int, int, int],
    label: str,
    duration_sec: float = 4.0,
) -> None:
    """
    Tạo video mẫu (.mp4 chuẩn H.264 tương thích HTML5 Video) để kiểm thử chế độ Video Loop.
    """
    width, height = 540, 960
    fps = 30
    total_frames = int(duration_sec * fps)
    temp_avi = file_path.with_suffix(".temp.avi")

    fourcc = cv2.VideoWriter_fourcc(*"MJPG")
    writer = cv2.VideoWriter(str(temp_avi), fourcc, fps, (width, height))

    speed_mult = {
        "idle": 1.0,
        "tier_1": 1.6,
        "tier_2": 2.3,
        "tier_3": 3.0,
        "tier_4": 4.0,
    }.get(tier_id, 1.5)

    for idx in range(total_frames):
        t = idx / fps
        phase = t * speed_mult * math.pi

        frame = np.zeros((height, width, 3), dtype=np.uint8)
        # Nền gradient sân khấu tối
        for y in range(0, height, 4):
            ratio = y / height
            frame[y : y + 4, :] = (
                int(color_bgr[0] * 0.18 * (1 - ratio)),
                int(color_bgr[1] * 0.15 * (1 - ratio)),
                int(color_bgr[2] * 0.22 * (1 - ratio)),
            )

        cx = int(width // 2 + math.sin(phase) * (18 * speed_mult))
        cy = int(height // 2 - abs(math.sin(phase * 2)) * (14 * speed_mult))

        # Vẽ hào quang sân khấu phía sau Idol
        glow_radius = int(130 + 25 * math.sin(phase * 2))
        cv2.circle(frame, (cx, cy - 30), glow_radius, color_bgr, 2, cv2.LINE_AA)

        # Vẽ hình dáng Idol nhảy cách điệu
        head_pt = (cx + int(math.sin(phase) * 8), cy - 150)
        neck_pt = (cx, cy - 105)
        hip_pt = (cx - int(math.sin(phase * 2) * 18), cy + 35)

        cv2.circle(frame, head_pt, 34, color_bgr, -1, cv2.LINE_AA)
        cv2.line(frame, neck_pt, hip_pt, color_bgr, 14, cv2.LINE_AA)

        # Tay trái & phải chuyển động theo điệu nhảy
        l_hand = (
            cx - 85 - int(math.cos(phase * 2) * 35),
            cy - 110 - int(math.sin(phase * 2) * 75),
        )
        r_hand = (
            cx + 85 + int(math.sin(phase * 2) * 35),
            cy - 110 - int(math.cos(phase * 2) * 75),
        )
        cv2.line(frame, neck_pt, l_hand, (255, 255, 255), 10, cv2.LINE_AA)
        cv2.line(frame, neck_pt, r_hand, (255, 255, 255), 10, cv2.LINE_AA)

        # Chân trái & phải
        l_foot = (cx - 45 - int(math.sin(phase) * 30), cy + 210)
        r_foot = (cx + 45 + int(math.cos(phase) * 30), cy + 210)
        cv2.line(frame, hip_pt, l_foot, color_bgr, 12, cv2.LINE_AA)
        cv2.line(frame, hip_pt, r_foot, color_bgr, 12, cv2.LINE_AA)

        cv2.putText(
            frame,
            label,
            (35, height - 60),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.75,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )
        writer.write(frame)

    writer.release()

    # Chuyển đổi sang H.264 MP4 bằng FFmpeg để phát mượt trên mọi trình duyệt
    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(temp_avi),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-preset",
                "ultrafast",
                "-movflags",
                "+faststart",
                str(file_path),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception as exc:
        log.warning(f"Không thể gọi ffmpeg libx264, giữ bản sao dự phòng: {exc}")
        if temp_avi.exists():
            temp_avi.replace(file_path)
    finally:
        if temp_avi.exists():
            temp_avi.unlink(missing_ok=True)
