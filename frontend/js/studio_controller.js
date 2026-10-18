/**
 * Bộ Điều Khiển Bàn Đạo Diễn & Thiết Kế Phòng Live (studio_controller.js)
 * Quản lý:
 * - Gửi sự kiện Quà tặng (Combo / Đa tầng giá trị), Bình luận, Lời nói MC trực tiếp.
 * - Thiết kế Khung hình (9:16, 16:9, 1:1), Preset Chủ đề, Góc máy Idol, Widget phòng live
 *   và đồng bộ hóa tức thì sang màn hình Sân khấu (/stage) qua WebSocket.
 */

(function () {
  let appConfig = {};
  let appPresets = {};
  let appState = {};
  let autoSimEnabled = false;
  let previewMuted = false;

  // Khởi tạo giao diện và lắng nghe sự kiện
  async function initStudio() {
    bindUIControls();
    connectWebSocket();

    // Tự động mở khóa âm thanh cho khung Preview Sân khấu ngay khi người dùng nhấp chuột bất kỳ trên Studio
    document.body.addEventListener("click", () => {
      const frame = document.getElementById("stagePreviewFrame");
      if (frame && frame.contentWindow && !previewMuted) {
        frame.contentWindow.postMessage({ type: "unlock_audio" }, "*");
      }
    });
  }

  function bindUIControls() {
    // 0. Nút Bật/Tắt tiếng khung Preview Sân khấu
    const btnMutePreview = document.getElementById("btnTogglePreviewMute");
    if (btnMutePreview) {
      btnMutePreview.addEventListener("click", (e) => {
        e.stopPropagation();
        previewMuted = !previewMuted;
        btnMutePreview.textContent = previewMuted ? "🔇 Tiếng: TẮT" : "🔊 Tiếng: BẬT";
        const frame = document.getElementById("stagePreviewFrame");
        if (frame && frame.contentWindow) {
          frame.contentWindow.postMessage({ type: "set_mute_preview", muted: previewMuted }, "*");
        }
      });
    }

    // 1. Nút bật/tắt Giả lập Khán giả Tự động
    const btnAutoSim = document.getElementById("btnAutoSim");
    if (btnAutoSim) {
      btnAutoSim.addEventListener("click", async () => {
        const res = await postJson("/api/simulator/toggle", { enabled: !autoSimEnabled });
        if (res) updateSimButtonUI(res.auto_simulator_enabled);
      });
    }

    // 2. Copy link OBS Browser Source
    const btnCopyObs = document.getElementById("btnCopyObsUrl");
    if (btnCopyObs) {
      btnCopyObs.addEventListener("click", () => {
        const obsUrl = `${window.location.origin}/stage?obs=1`;
        navigator.clipboard.writeText(obsUrl).then(() => {
          btnCopyObs.textContent = "✅ Đã Copy Link OBS!";
          setTimeout(() => {
            btnCopyObs.textContent = "📋 Copy Link OBS Browser Source";
          }, 2200);
        });
      });
    }

    // 3. Khôi phục cấu hình mặc định
    const btnResetCfg = document.getElementById("btnResetConfig");
    if (btnResetCfg) {
      btnResetCfg.addEventListener("click", async () => {
        const res = await postJson("/api/config/reset", {});
        if (res && res.config) {
          populateDesignerControls(res.config);
        }
      });
    }

    // 4. Các nút chuyển điệu nhảy thủ công
    document.querySelectorAll(".btn-tier").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const tierId = btn.getAttribute("data-tier");
        await postJson("/api/dance/manual", {
          tier_id: tierId,
          reason: "Đạo diễn chọn bài",
        });
      });
    });

    document.getElementById("btnSkipDance")?.addEventListener("click", () => {
      postJson("/api/dance/skip", {});
    });
    document.getElementById("btnClearQueue")?.addEventListener("click", () => {
      postJson("/api/dance/clear_queue", {});
    });
    document.getElementById("btnResetStats")?.addEventListener("click", () => {
      postJson("/api/stats/reset", {});
    });

    // 5. Bàn điều khiển MC nói trực tiếp & Giả lập bình luận
    document.getElementById("btnMcSpeakNow")?.addEventListener("click", async () => {
      const textEl = document.getElementById("inputMcDirectText");
      const sfxEl = document.getElementById("selectMcSfx");
      if (!textEl || !textEl.value.trim()) return;
      await postJson("/api/mc/speak", {
        text: textEl.value.trim(),
        sfx: sfxEl ? sfxEl.value : "airhorn",
      });
    });

    document.getElementById("btnSendChatSim")?.addEventListener("click", async () => {
      const senderEl = document.getElementById("inputChatSender");
      const msgEl = document.getElementById("inputChatMessage");
      if (!msgEl || !msgEl.value.trim()) return;
      await postJson("/api/event/chat", {
        sender_name: senderEl?.value.trim() || "Khán Giả",
        message: msgEl.value.trim(),
      });
    });

    // 6. Các trường Thiết kế Phòng Live & Setup Khung Hình (Real-time Sync)
    const roomInputs = [
      "cfgAspectRatio",
      "cfgRenderMode",
      "cfgIdolStyle",
      "cfgBorderStyle",
      "cfgCameraZoom",
      "cfgOffsetX",
      "cfgOffsetY",
      "cfgDynamicCamera",
      "cfgParticleEffect",
      "cfgLightIntensity",
      "cfgCustomBgUrl",
      "cfgChromaKey",
      "cfgRoomTitle",
      "cfgGoalTitle",
      "cfgGoalTarget",
      "cfgMarqueeText",
      "chkHeaderBadge",
      "chkGiftGoal",
      "chkLeaderboard",
      "chkDanceMenu",
      "chkNowDancing",
      "chkMarquee",
      "chkMcSubtitle",
      "chkVideoNativeAudio",
    ];
    roomInputs.forEach((id) => {
      const el = document.getElementById(id);
      if (el) {
        el.addEventListener("input", () => updateSliderLabels());
        el.addEventListener("change", () => pushRoomDesignUpdate());
      }
    });

    // 6B. Xử lý tải lên Video Người Thật (.mp4 / .webm) cho từng mức quà
    document.querySelectorAll(".input-real-video").forEach((fileInput) => {
      fileInput.addEventListener("change", async (e) => {
        const file = e.target.files && e.target.files[0];
        if (!file) return;
        const tierId = fileInput.getAttribute("data-tier");
        const statusEl = document.getElementById("videoUploadStatusText");
        if (statusEl) {
          statusEl.style.color = "#fde047";
          statusEl.textContent = `⏳ Đang tải lên "${file.name}" cho [${tierId}]...`;
        }
        try {
          const resp = await fetch(`/api/videos/upload/${tierId}`, {
            method: "POST",
            headers: { "Content-Type": file.type || "video/mp4" },
            body: file,
          });
          const data = await resp.json();
          if (resp.ok && data.status === "ok") {
            if (statusEl) {
              statusEl.style.color = "#4ade80";
              statusEl.textContent = `✅ Đã nạp "${file.name}" (${data.size_mb} MB) vào [${tierId}] & bật chế độ Video Người Thật!`;
            }
            if (data.config) {
              populateDesignerControls(data.config);
            }
          } else {
            if (statusEl) {
              statusEl.style.color = "#f87171";
              statusEl.textContent = `❌ Lỗi tải lên: ${data.detail || "Không xác định"}`;
            }
          }
        } catch (err) {
          if (statusEl) {
            statusEl.style.color = "#f87171";
            statusEl.textContent = `❌ Lỗi kết nối khi tải video: ${err.message}`;
          }
        }
      });
    });

    // 7. Các trường Cấu hình MC
    const mcInputs = [
      "cfgMcVoice",
      "cfgAutoHypeSec",
      "cfgBgmVolume",
      "cfgDuckingRatio",
      "chkMcEnabled",
      "chkAutoHype",
    ];
    mcInputs.forEach((id) => {
      const el = document.getElementById(id);
      if (el) {
        el.addEventListener("input", () => updateSliderLabels());
        el.addEventListener("change", () => pushMcConfigUpdate());
      }
    });
  }

  function renderGiftCatalog(catalog) {
    const grid = document.getElementById("giftButtonsGrid");
    if (!grid || !Array.isArray(catalog)) return;

    grid.innerHTML = catalog
      .map(
        (g) => `
        <button class="gift-card-btn ${g.tier_id}" data-gift-id="${g.gift_id}">
          <span class="gift-card-icon">${g.icon}</span>
          <span class="gift-card-name">${g.name}</span>
          <span class="gift-card-coins">💎 ${g.coins} Xu</span>
        </button>
      `
      )
      .join("");

    grid.querySelectorAll(".gift-card-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const giftId = btn.getAttribute("data-gift-id");
        const sender = document.getElementById("inputGiftSender")?.value.trim() || "Khán Giả VIP";
        const qty = parseInt(document.getElementById("selectGiftQty")?.value || "1", 10);
        await postJson("/api/event/gift", {
          sender_name: sender,
          gift_id: giftId,
          quantity: qty,
        });
      });
    });
  }

  function renderPresetButtons(presets, activePresetId) {
    const container = document.getElementById("presetButtonsContainer");
    if (!container || !presets) return;

    container.innerHTML = Object.entries(presets)
      .map(
        ([presetId, p]) => `
        <button class="preset-btn ${presetId === activePresetId ? "active" : ""}" data-preset="${presetId}">
          <div class="preset-btn-title">${p.name}</div>
          <div class="preset-btn-desc">${p.description}</div>
        </button>
      `
      )
      .join("");

    container.querySelectorAll(".preset-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const presetId = btn.getAttribute("data-preset");
        const res = await postJson("/api/config/preset", { preset_id: presetId });
        if (res && res.config) {
          populateDesignerControls(res.config);
        }
      });
    });
  }

  function populateDesignerControls(config) {
    if (!config) return;
    appConfig = config;
    const d = config.room_design || {};
    const w = d.widgets || {};
    const mc = config.mc_config || {};

    setVal("cfgAspectRatio", d.aspect_ratio || "9:16");
    setVal("cfgRenderMode", d.render_mode || "3d_idol");
    setVal("cfgIdolStyle", d.idol_character_style || "neon_queen");
    setVal("cfgBorderStyle", d.frame_border_style || "neon_glow");
    setVal("cfgCameraZoom", d.camera_zoom ?? 1.0);
    setVal("cfgOffsetX", d.camera_offset_x ?? 0);
    setVal("cfgOffsetY", d.camera_offset_y ?? 0);
    setChecked("cfgDynamicCamera", d.camera_dynamic_motion !== false);
    setVal("cfgParticleEffect", d.particle_effect || "neon_sparks");
    setVal("cfgLightIntensity", d.stage_lighting_intensity ?? 0.9);
    setVal("cfgCustomBgUrl", d.custom_bg_url || "");
    setChecked("cfgChromaKey", Boolean(d.chroma_key_enabled));
    setChecked("chkVideoNativeAudio", Boolean(d.use_video_native_audio));

    setVal("cfgRoomTitle", d.room_title || "✨ AI IDOL DANCE STAGE ✨");
    setVal("cfgGoalTitle", w.gift_goal_title || "🔥 MỤC TIÊU ĐẠI NHẠC HỘI VŨ TRỤ");
    setVal("cfgGoalTarget", w.gift_goal_target ?? 2000);
    setVal("cfgMarqueeText", w.marquee_text || "");

    setChecked("chkHeaderBadge", w.show_header_badge !== false);
    setChecked("chkGiftGoal", w.show_gift_goal !== false);
    setChecked("chkLeaderboard", w.show_leaderboard !== false);
    setChecked("chkDanceMenu", w.show_dance_menu !== false);
    setChecked("chkNowDancing", w.show_now_dancing !== false);
    setChecked("chkMarquee", w.show_marquee !== false);
    setChecked("chkMcSubtitle", Boolean(w.show_mc_subtitle));

    setVal("cfgMcVoice", mc.voice_id || "vi-VN-NamMinhNeural");
    setVal("cfgAutoHypeSec", mc.auto_hype_interval_sec ?? 35);
    setVal("cfgBgmVolume", mc.bgm_volume ?? 0.65);
    setVal("cfgDuckingRatio", mc.bgm_ducking_ratio ?? 0.25);
    setChecked("chkMcEnabled", mc.enabled !== false);
    setChecked("chkAutoHype", mc.auto_hype_enabled !== false);

    updateSliderLabels();
    renderPresetButtons(appPresets, d.theme_preset);
  }

  function updateSliderLabels() {
    const zoom = document.getElementById("cfgCameraZoom")?.value || 1.0;
    const ox = document.getElementById("cfgOffsetX")?.value || 0;
    const oy = document.getElementById("cfgOffsetY")?.value || 0;
    const light = document.getElementById("cfgLightIntensity")?.value || 0.9;
    const bgmVol = document.getElementById("cfgBgmVolume")?.value || 0.65;
    const duck = document.getElementById("cfgDuckingRatio")?.value || 0.25;

    setText("valZoom", `${parseFloat(zoom).toFixed(2)}x`);
    setText("valOffsetX", `${ox}px`);
    setText("valOffsetY", `${oy}px`);
    setText("valLight", `${Math.round(parseFloat(light) * 100)}%`);
    setText("valBgmVol", `${Math.round(parseFloat(bgmVol) * 100)}%`);
    setText("valDuckRatio", `${Math.round(parseFloat(duck) * 100)}%`);
  }

  async function pushRoomDesignUpdate() {
    const payload = {
      room_design: {
        room_title: getVal("cfgRoomTitle"),
        aspect_ratio: getVal("cfgAspectRatio"),
        render_mode: getVal("cfgRenderMode"),
        idol_character_style: getVal("cfgIdolStyle"),
        frame_border_style: getVal("cfgBorderStyle"),
        camera_zoom: parseFloat(getVal("cfgCameraZoom") || "1.0"),
        camera_offset_x: parseInt(getVal("cfgOffsetX") || "0", 10),
        camera_offset_y: parseInt(getVal("cfgOffsetY") || "0", 10),
        camera_dynamic_motion: getChecked("cfgDynamicCamera"),
        particle_effect: getVal("cfgParticleEffect"),
        stage_lighting_intensity: parseFloat(getVal("cfgLightIntensity") || "0.9"),
        custom_bg_url: getVal("cfgCustomBgUrl"),
        chroma_key_enabled: getChecked("cfgChromaKey"),
        use_video_native_audio: getChecked("chkVideoNativeAudio"),
        widgets: {
          show_header_badge: getChecked("chkHeaderBadge"),
          show_gift_goal: getChecked("chkGiftGoal"),
          gift_goal_title: getVal("cfgGoalTitle"),
          gift_goal_target: parseInt(getVal("cfgGoalTarget") || "2000", 10),
          show_leaderboard: getChecked("chkLeaderboard"),
          show_dance_menu: getChecked("chkDanceMenu"),
          show_now_dancing: getChecked("chkNowDancing"),
          show_marquee: getChecked("chkMarquee"),
          marquee_text: getVal("cfgMarqueeText"),
          show_mc_subtitle: getChecked("chkMcSubtitle"),
        },
      },
    };
    await postJson("/api/config/room", payload);
  }

  async function pushMcConfigUpdate() {
    const payload = {
      mc_config: {
        enabled: getChecked("chkMcEnabled"),
        voice_id: getVal("cfgMcVoice"),
        auto_hype_enabled: getChecked("chkAutoHype"),
        auto_hype_interval_sec: parseInt(getVal("cfgAutoHypeSec") || "35", 10),
        bgm_volume: parseFloat(getVal("cfgBgmVolume") || "0.65"),
        bgm_ducking_ratio: parseFloat(getVal("cfgDuckingRatio") || "0.25"),
      },
    };
    await postJson("/api/config/mc", payload);
  }

  function updateQueueAndStateUI(state) {
    if (!state) return;
    appState = state;
    const queue = state.queue || [];
    setText("queueCountText", String(queue.length));

    const tierCfg = state.current_tier_config || {};
    const statusText =
      state.current_tier_id === "idle"
        ? "Đang ở trạng thái: IDLE (Nhún nhảy chờ quà)"
        : `Đang nhảy: ${tierCfg.name} (Còn ${state.remaining_sec}s)`;
    setText("activeDanceStatusText", statusText);

    const listEl = document.getElementById("danceQueueList");
    if (!listEl) return;
    if (queue.length === 0) {
      listEl.innerHTML = `<div class="empty-note">Chưa có quà trong hàng đợi. Tặng quà để xếp lịch vũ đạo!</div>`;
      return;
    }

    listEl.innerHTML = queue
      .map(
        (item, idx) => `
        <div class="queue-item">
          <span>#${idx + 1} <strong>${item.gift_icon} ${item.sender_name}</strong> (${item.quantity}x ${item.gift_name})</span>
          <span style="color: #00f2fe; font-weight: 800">${item.tier_name} (${item.duration_sec}s)</span>
        </div>
      `
      )
      .join("");
  }

  function prependMcLog(mcData) {
    const listEl = document.getElementById("mcHistoryList");
    if (!listEl || !mcData) return;

    const itemDiv = document.createElement("div");
    itemDiv.className = "log-item";
    itemDiv.innerHTML = `
      <span>🎙️ <strong>[${mcData.timestamp || ""}]</strong> ${mcData.text}</span>
    `;
    listEl.prepend(itemDiv);
    while (listEl.children.length > 15) {
      listEl.removeChild(listEl.lastChild);
    }
  }

  function updateSimButtonUI(enabled) {
    autoSimEnabled = Boolean(enabled);
    const btn = document.getElementById("btnAutoSim");
    const txt = document.getElementById("simStatusText");
    if (txt) txt.textContent = autoSimEnabled ? "ĐANG CHẠY" : "TẮT";
    if (btn) {
      if (autoSimEnabled) btn.classList.add("active");
      else btn.classList.remove("active");
    }
  }

  function connectWebSocket() {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws`);
    const badge = document.getElementById("wsConnectionBadge");

    ws.onopen = () => {
      if (badge) {
        badge.textContent = "● Đã kết nối";
        badge.className = "status-pill online";
      }
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "init_sync") {
          appPresets = msg.presets || {};
          renderGiftCatalog(msg.config?.gift_catalog || []);
          populateDesignerControls(msg.config);
          updateQueueAndStateUI(msg.state);
          updateSimButtonUI(msg.auto_simulator_enabled);
          (msg.mc_history || []).reverse().forEach((m) => prependMcLog(m));
        } else if (msg.type === "config_updated") {
          populateDesignerControls(msg.config);
        } else if (msg.type === "gift_alert" || msg.type === "dance_change" || msg.type === "state_sync") {
          updateQueueAndStateUI(msg.state);
        } else if (msg.type === "mc_speak") {
          prependMcLog(msg.mc_data);
        } else if (msg.type === "simulator_status") {
          updateSimButtonUI(msg.auto_simulator_enabled);
        }
      } catch (e) {
        console.error("Lỗi đồng bộ Studio:", e);
      }
    };

    ws.onclose = () => {
      if (badge) {
        badge.textContent = "○ Đang kết nối lại...";
        badge.className = "status-pill";
      }
      setTimeout(connectWebSocket, 2000);
    };
  }

  async function postJson(url, body) {
    try {
      const resp = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      return await resp.json();
    } catch (e) {
      console.error(`Lỗi gọi API ${url}:`, e);
      return null;
    }
  }

  function setVal(id, val) {
    const el = document.getElementById(id);
    if (el) el.value = val;
  }
  function getVal(id) {
    const el = document.getElementById(id);
    return el ? el.value : "";
  }
  function setChecked(id, boolVal) {
    const el = document.getElementById(id);
    if (el) el.checked = Boolean(boolVal);
  }
  function getChecked(id) {
    const el = document.getElementById(id);
    return el ? Boolean(el.checked) : false;
  }
  function setText(id, txt) {
    const el = document.getElementById(id);
    if (el) el.textContent = txt;
  }

  initStudio();
})();
