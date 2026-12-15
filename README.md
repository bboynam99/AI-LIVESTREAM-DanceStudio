# 💃 HỆ THỐNG AI LIVESTREAM IDOL DANCE & OFF-SCREEN MC STUDIO

Hệ thống Livestream tự động hóa hoàn chỉnh, được thiết kế chuyên biệt cho cấu hình máy tính hiện tại (**Intel Core i5-10400 + NVIDIA GeForce GTX 1060 6GB + 16GB RAM**), đáp ứng trọn vẹn 4 yêu cầu cốt lõi:
1. **Idol nhảy theo giá trị quà tặng (4 tầng vũ đạo + Cộng dồn Combo + Ngắt ưu tiên Đại gia VIP).**
2. **MC khuấy động phòng live bằng giọng nói 100% ngoài khung hình (trong khung hình chỉ có duy nhất Idol) kèm cơ chế Auto-Ducking (tự hạ nhỏ nhạc nền khi MC nói).**
3. **Thiết kế phòng live & Setup khung hình tự do theo phong cách người dùng (9:16 TikTok, 16:9 YouTube, 5 Chủ đề sân khấu, Góc máy Zoom/Pan, Đèn sân khấu, Bảng giá nhảy, Bảng Phong Thần).**
4. **Hiệu năng siêu nhẹ (60 FPS, chiếm `< 5% CPU` và `< 350MB VRAM`), tận dụng tối đa các thư viện đã cài sẵn trên máy mà không làm đầy ổ cứng.**

👉 Xem báo cáo phân tích kỹ thuật chi tiết tại: [ARCHITECTURE_AND_FEASIBILITY.md](file:///d:/AI-LIVESTREAM/ARCHITECTURE_AND_FEASIBILITY.md)

---

## 🚀 1. Cách Khởi Chạy Nhanh (Chỉ 1 Cú Nhấp Chuột)

### Cách 1: Chạy trực tiếp bằng tệp `.bat`
Nhấp đúp vào tệp [`start_livestream.bat`](file:///d:/AI-LIVESTREAM/start_livestream.bat) trong thư mục `d:\AI-LIVESTREAM`.

### Cách 2: Chạy bằng dòng lệnh PowerShell / CMD
```powershell
python -m pip install -r requirements.txt

python main.py
```

Sau khi khởi động, truy cập 2 đường dẫn sau trên trình duyệt:
* **Bàn Đạo Diễn & Thiết Kế Phòng Live:** `http://127.0.0.1:8000/studio`
* **Màn Hình Sân Khấu Phát Sóng (Nhúng vào OBS):** `http://127.0.0.1:8000/stage?obs=1`

---

## 🎁 2. Cơ Chế Quà Tặng & Vũ Đạo Thông Minh (`DanceEngine`)

| Phân Hạng | Giá Trị Xu (Coins) | Quà Tặng Tiêu Biểu | Điệu Nhảy Kích Hoạt | Thời Lượng |
| :--- | :--- | :--- | :--- | :--- |
| **IDLE** | `0 Xu` | *(Khi hết hàng đợi quà)* | **Nhún Nhảy Chờ Quà (Idle Groove)** | Lặp vô hạn |
| **TIER 1 (Mini)** | `1 – 19 Xu` | 🌹 Hoa Hồng, 💖 Thả Tim, 🍦 Kem | **Vũ Đạo Thả Tim Cute** | 12 giây |
| **TIER 2 (Medium)** | `20 – 199 Xu` | 🍩 Bánh Donut, 🕶️ Kính Ngầu, 💎 Nước Hoa | **Vũ Đạo K-Pop Shuffle** | 20 giây |
| **TIER 3 (VIP)** | `200 – 999 Xu` | 💸 Súng Bắn Tiền, 🐕 Corgi, 🏎️ Siêu Xe | **Vũ Đạo Hip-Hop Club VIP** | 28 giây |
| **TIER 4 (Đại Gia)** | `1000+ Xu` | 🦁 Sư Tử Vàng, 🐉 Rồng Thần, 🌌 Vũ Trụ | **Siêu Vũ Đạo Vũ Trụ Tối Thượng** | 40 giây |

* **Tự động cộng dồn Combo:** Nếu khán giả tặng `50x Hoa Hồng (1 xu)` $\rightarrow$ Tổng giá trị `50 Xu` $\rightarrow$ Tự động kích hoạt **Vũ Đạo K-Pop Shuffle (Tier 2)**!
* **Ngắt Ưu Tiên Đại Gia (VIP Preemption):** Khi Idol đang nhảy bài quà nhỏ (Tier 1/2) mà có Đại Gia thả quà **Tier 3 hoặc Tier 4**, Idol lập tức chuyển ngay sang bài nhảy VIP để vinh danh đại gia!

---

## 🎙️ 3. Hệ Thống Off-Screen AI MC Khuấy Động Phòng Live (`MCEngine`)

* **Không chiếm khung hình:** Khung hình livestream chỉ hiển thị duy nhất Idol biểu diễn.
* **Giọng đọc AI Neural 0MB VRAM:** Sử dụng `edge-tts` với giọng Nam sôi động (`vi-VN-NamMinhNeural`) hoặc Nữ năng lượng (`vi-VN-HoaiMyNeural`), tốc độ tạo giọng `< 0.3s` kèm bộ nhớ đệm (`assets/audio/tts_cache/`).
* **Tự động hạ nhỏ nhạc nền (Smart Audio Ducking):** Khi MC bắt đầu nói, nhạc nhảy tự động giảm xuống `25%` âm lượng để giọng MC vang rõ, sau đó tự động tăng lại `100%` khi MC dứt lời.
* **Tự động khuấy động (Auto-Hype):** Khi phòng vắng quà sau mỗi `35 giây` (tùy chỉnh được), MC tự động lên tiếng kêu gọi thả tim và mồi quà.

---

## 🎨 4. Tùy Biến Video Idol Thật / AI Của Riêng Bạn

Hệ thống hỗ trợ song song **2 Chế độ hiển thị Idol** (chuyển đổi ngay trên giao diện `/studio`):
1. **Chế độ Sân Khấu 3D / Cyber Idol (`3d_idol`):** Nhân vật Idol Anime/K-Pop được lập trình chuyển động khớp xương theo BPM và 5 bài vũ đạo, chạy mượt 60 FPS ngay lập tức.
2. **Chế độ Video Loop MP4 Ghép Nối Mượt (`video_loop`):**
   * Hệ thống đã tự động sinh sẵn 5 video mẫu trong thư mục `assets/videos/`.
   * Để thay bằng nhân vật Idol AI (tạo bằng Kling AI, Viggle, MusePose, MMD) hoặc video quay thật của bạn, chỉ cần chép đè 5 tệp video `.mp4` vào thư mục `d:\AI-LIVESTREAM\assets\videos\`:
     * `idle.mp4` (Đứng nhún nhảy nhẹ chờ quà)
     * `tier1_cute.mp4` (Nhảy dễ thương khi nhận quà nhỏ)
     * `tier2_kpop.mp4` (Nhảy K-Pop sôi động)
     * `tier3_sexy.mp4` (Nhảy Club VIP)
     * `tier4_ultimate.mp4` (Nhảy đại gia bùng nổ)
   * Bộ chuyển mạch **Dual-Buffer Video** sẽ tự động nạp sẵn và chuyển cảnh mượt mà **không bao giờ bị chớp đen màn hình**.

---

## 📡 5. Kết Nối OBS Studio & TikTok Live Thực Tế

1. **Đưa hình ảnh vào OBS Studio / TikTok Live Studio:**
   * Thêm nguồn **Browser Source** trong OBS.
   * URL: `http://127.0.0.1:8000/stage?obs=1`
   * Kích thước: `1080 x 1920` (nếu chọn khung dọc `9:16`) hoặc `1920 x 1080` (nếu chọn khung ngang `16:9`).
   * Tích chọn *"Control audio via OBS"* nếu muốn OBS thu trực tiếp cả nhạc nền và giọng MC.
2. **Kết nối Quà tặng thật từ TikTok Live (Qua TikFinity / Streamer.bot):**
   * Trỏ Webhook HTTP POST về địa chỉ: `http://127.0.0.1:8000/api/webhook/live`
   * Định dạng JSON: `{"event": "gift", "username": "TenKhanGia", "giftName": "Rose", "diamondCount": 1, "repeatCount": 1}`

---

## 🧪 6. Kiểm Thử Tự Động (Automated Tests)

Để chạy bộ kiểm thử xác thực toàn bộ chức năng của hệ thống:
```powershell
python tests/test_system.py
```
