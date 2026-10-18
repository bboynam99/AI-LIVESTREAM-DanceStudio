/**
 * Bộ Điều Khiển Đồng Bộ Màn Hình Sân Khấu TikTok Live (stage_controller.js)
 * Kết nối WebSocket thời gian thực với Server để:
 * - Đồng bộ giao diện TikTok Live (Header chủ phòng, Bảng xếp hạng hằng ngày, Viên nang quà tặng,
 *   Chữ Neon "500x Dance" và Luồng bình luận trong suốt bên dưới).
 * - Điều khiển Idol đổi điệu nhảy theo giá trị quà tặng.
 * - Phát giọng nói của Off-Screen MC kèm cơ chế tự giảm nhỏ nhạc nền (Auto-Ducking).
 */

(function () {
  const audioMixer = new window.SmartAudioMixer();
  const stageRenderer = new window.IdolStageRenderer("idolStageCanvas");

  let currentConfig = {};
  let currentState = {};
  let giftAlertTimeout = null;
  let mcSubTimeout = null;
  let localRemainingSec = 0;

  const urlParams = new URLSearchParams(window.location.search);
  if (urlParams.get("transparent") === "1") {
    document.body.classList.add("transparent-mode");
  }
  if (urlParams.get("obs") === "1") {
    document.body.classList.add("obs-fullscreen");
  }

  const unlockBtn = document.getElementById("btnUnlockAudio");
  if (unlockBtn) {
    unlockBtn.addEventListener("click", () => audioMixer.unlockAudio());
  }
  document.body.addEventListener("click", () => audioMixer.unlockAudio(), { once: true });

  function applyConfigToStage(config) {
    if (!config) return;
    currentConfig = config;
    const design = config.room_design || {};
    const widgets = design.widgets || {};

    // 1. Áp dụng Tỷ lệ khung hình (Aspect Ratio) & Chủ đề (Theme)
    const ratioClass = "ratio-" + String(design.aspect_ratio || "9:16").replace(":", "-");
    const themeClass = "theme-" + String(design.theme_preset || "tiktok_studio");

    document.body.className = document.body.className
      .replace(/\bratio-\S+/g, "")
      .replace(/\btheme-\S+/g, "")
      .trim();
    document.body.classList.add("stage-body", ratioClass, themeClass);

    // 2. Áp dụng Viền khung hình
    const container = document.getElementById("stageContainer");
    if (container) {
      container.className = "stage-container border-" + (design.frame_border_style || "none");
    }

    // 3. Áp dụng Ảnh nền tùy chỉnh hoặc Chroma Key
    const bgEl = document.getElementById("stageBackground");
    if (bgEl) {
      if (design.chroma_key_enabled) {
        bgEl.style.backgroundImage = "none";
        bgEl.style.backgroundColor = design.chroma_key_color || "#00ff00";
      } else if (design.custom_bg_url && design.custom_bg_url.trim() !== "") {
        bgEl.style.backgroundColor = "transparent";
        bgEl.style.backgroundImage = `url('${design.custom_bg_url.trim()}')`;
      } else {
        bgEl.style.backgroundColor = "transparent";
        bgEl.style.backgroundImage = "none";
      }
    }

    // 4. Cập nhật nội dung và Ẩn/Hiện các Widget TikTok Live
    const titleEl = document.getElementById("roomTitleText");
    if (titleEl) titleEl.textContent = design.room_title || "Mợ iu🌸";

    toggleWidget("widgetHeaderBadge", widgets.show_header_badge !== false);
    toggleWidget("widgetGiftGoal", widgets.show_gift_goal !== false);
    toggleWidget("widgetLeaderboard", widgets.show_leaderboard !== false);
    toggleWidget("widgetDanceMenu", widgets.show_dance_menu !== false);
    toggleWidget("widgetNowDancing", widgets.show_now_dancing !== false);
    toggleWidget("widgetMarquee", widgets.show_marquee !== false);

    if (!widgets.show_mc_subtitle) {
      toggleWidget("widgetMcSubtitle", false);
    }

    const goalTitleEl = document.getElementById("giftGoalTitle");
    if (goalTitleEl) {
      const rawTitle = widgets.gift_goal_title || "Phòng trưng bày";
      goalTitleEl.textContent = rawTitle.length > 12 ? rawTitle.slice(0, 10) + "..." : rawTitle;
    }

    const marqueeEl = document.getElementById("marqueeTextContent");
    if (marqueeEl) marqueeEl.textContent = widgets.marquee_text || "GIANG TUẤN ANH TUYỂN IDO NHẢY";

    stageRenderer.applyRoomDesign(design);
    audioMixer.updateConfig(config.mc_config || {});
    audioMixer.setVideoNativeAudioMode(
      design.render_mode === "video_loop" && Boolean(design.use_video_native_audio)
    );
    updateGoalAndStatsUI();
  }

  window.addEventListener("stage-video-swapped", () => {
    audioMixer._applyCurrentBgmVolume();
  });

  function applyDanceState(state) {
    if (!state) return;
    const prevTier = currentState.current_tier_id;
    const prevVideo = currentState.current_tier_config?.video_file;
    currentState = state;

    const tierId = state.current_tier_id || "idle";
    const tierCfg = state.current_tier_config || {};

    if (prevTier !== tierId || prevVideo !== tierCfg.video_file) {
      stageRenderer.switchDanceTier(tierId, tierCfg);
      if (tierCfg.bgm_file) {
        audioMixer.switchBgm(tierCfg.bgm_file);
      }
    }

    localRemainingSec = state.remaining_sec || 0;
    updateNowDancingHUD();
    updateGoalAndStatsUI();
    updateLeaderboardUI(state.leaderboard || []);
  }

  function updateNowDancingHUD() {
    const tierId = currentState.current_tier_id || "idle";
    const tierCfg = currentState.current_tier_config || {};
    const activeItem = currentState.current_item;

    const badgeEl = document.getElementById("nowDancingBadge");
    const nameEl = document.getElementById("nowDancingName");
    const timerEl = document.getElementById("nowDancingTimer");
    const queueEl = document.getElementById("queueCounterBadge");

    const multMap = {
      idle: "500x",
      tier_1: "100x",
      tier_2: "300x",
      tier_3: "500x",
      tier_4: "999x",
    };

    if (badgeEl) {
      badgeEl.textContent = multMap[tierId] || "500x";
    }
    if (nameEl) {
      nameEl.textContent =
        tierId === "idle"
          ? ""
          : `${tierCfg.name || "Dance"} (${activeItem ? activeItem.sender_name : ""})`;
    }
    if (timerEl) {
      if (tierId === "idle") {
        timerEl.classList.add("hidden");
      } else {
        timerEl.classList.remove("hidden");
        timerEl.textContent = `${localRemainingSec}s`;
      }
    }
    if (queueEl) {
      const qLen = currentState.queue_length || 0;
      queueEl.textContent = qLen > 0 ? `Hàng đợi: ${qLen}` : "";
    }
  }

  function updateGoalAndStatsUI() {
    const totalCoins = currentState.total_coins_session || 0;
    const coinBadge = document.getElementById("sessionCoinBadge");
    if (coinBadge) {
      // Hiển thị kiểu TikTok: 2.9K + số xu tặng thêm
      const totalLikes = 2900 + totalCoins;
      coinBadge.textContent =
        totalLikes >= 1000 ? `${(totalLikes / 1000).toFixed(1)}K` : String(totalLikes);
    }

    const widgets = (currentConfig.room_design && currentConfig.room_design.widgets) || {};
    const target = Math.max(1, parseInt(widgets.gift_goal_target || 2000, 10));
    const pct = Math.min(100, Math.round((totalCoins / target) * 100));

    const goalText = document.getElementById("giftGoalProgressText");
    const goalFill = document.getElementById("giftGoalFill");
    if (goalText) {
      const stepCurrent = Math.min(10, Math.max(1, Math.ceil((pct / 100) * 10)));
      goalText.textContent = `${stepCurrent}/10`;
    }
    if (goalFill) {
      goalFill.style.width = `${Math.max(15, pct)}%`;
    }
  }

  function updateLeaderboardUI(leaderboard) {
    const listEl = document.getElementById("leaderboardList");
    if (!listEl) return;
    if (!leaderboard || leaderboard.length === 0) {
      listEl.innerHTML = `<span>Bảng xếp hạng hằng ngày</span>`;
      return;
    }
    const top1 = leaderboard[0];
    listEl.innerHTML = `
      <span>Bảng xếp hạng • <strong style="color:#fde047">🥇 ${escapeHtml(top1.name)} (${top1.coins}💎)</strong></span>
    `;
  }

  function appendLiveChatLine(htmlContent) {
    const feed = document.getElementById("liveChatFeedList");
    if (!feed) return;
    const div = document.createElement("div");
    div.className = "chat-line";
    div.innerHTML = htmlContent;
    feed.appendChild(div);
    while (feed.children.length > 4) {
      feed.removeChild(feed.firstChild);
    }
  }

  function showGiftAlertPopup(giftEvent) {
    if (!giftEvent) return;
    const popup = document.getElementById("giftAlertPopup");
    const iconEl = document.getElementById("giftAlertIcon");
    const senderEl = document.getElementById("giftAlertSender");
    const detailEl = document.getElementById("giftAlertDetail");
    const danceEl = document.getElementById("giftAlertDance");

    // Thêm dòng thông báo tặng quà vào luồng Chat TikTok phía dưới
    appendLiveChatLine(`
      <span class="circle-icon">${giftEvent.gift_icon || "🎁"}</span>
      <span class="badge-clan">🧡 VIP</span>
      <span class="chat-user">${escapeHtml(giftEvent.sender_name)}</span>
      <span class="chat-msg" style="color:#fde047">đã tặng ${giftEvent.quantity}x ${escapeHtml(giftEvent.gift_name)}!</span>
    `);

    if (!popup) return;
    iconEl.textContent = giftEvent.gift_icon || "🎁";
    senderEl.textContent = giftEvent.sender_name || "Khán giả";
    detailEl.textContent = `Đã tặng ${giftEvent.quantity}x ${giftEvent.gift_name} (${giftEvent.total_coins} Xu)`;
    danceEl.textContent = `⚡ ${giftEvent.tier_name}`;

    popup.classList.remove("hidden");
    stageRenderer.spawnGiftBurst(giftEvent.color || "#fde047", 28);

    if (giftAlertTimeout) clearTimeout(giftAlertTimeout);
    giftAlertTimeout = setTimeout(() => {
      popup.classList.add("hidden");
    }, 3600);
  }

  function handleMcSpeak(mcData) {
    if (!mcData) return;
    audioMixer.playMcVoice(mcData);

    const widgets = (currentConfig.room_design && currentConfig.room_design.widgets) || {};
    if (widgets.show_mc_subtitle) {
      const subBox = document.getElementById("widgetMcSubtitle");
      const subText = document.getElementById("mcSubtitleText");
      if (subBox && subText) {
        subText.textContent = mcData.text || "";
        subBox.classList.remove("hidden");
        if (mcSubTimeout) clearTimeout(mcSubTimeout);
        const durMs = Math.max(3000, (mcData.estimated_duration_sec || 4) * 1000);
        mcSubTimeout = setTimeout(() => {
          subBox.classList.add("hidden");
        }, durMs);
      }
    }
  }

  function toggleWidget(id, visible) {
    const el = document.getElementById(id);
    if (!el) return;
    if (visible) el.classList.remove("hidden");
    else el.classList.add("hidden");
  }

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  setInterval(() => {
    if (currentState.current_tier_id && currentState.current_tier_id !== "idle" && localRemainingSec > 0) {
      localRemainingSec = Math.max(0, localRemainingSec - 1);
      const timerEl = document.getElementById("nowDancingTimer");
      if (timerEl) timerEl.textContent = `${localRemainingSec}s`;
    }
  }, 1000);

  function connectWebSocket() {
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${window.location.host}/ws`);

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "init_sync") {
          applyConfigToStage(msg.config);
          applyDanceState(msg.state);
          const initBgm = msg.state?.current_tier_config?.bgm_file || "/assets/audio/idle_bgm.wav";
          audioMixer.switchBgm(initBgm);
        } else if (msg.type === "config_updated") {
          applyConfigToStage(msg.config);
        } else if (msg.type === "gift_alert") {
          showGiftAlertPopup(msg.gift_event);
          applyDanceState(msg.state);
        } else if (msg.type === "chat_message") {
          appendLiveChatLine(`
            <span class="badge-level">💎 18</span>
            <span class="chat-user">@${escapeHtml(msg.sender_name)}:</span>
            <span class="chat-msg">${escapeHtml(msg.message)}</span>
          `);
        } else if (msg.type === "dance_change" || msg.type === "state_sync") {
          applyDanceState(msg.state);
        } else if (msg.type === "mc_speak") {
          handleMcSpeak(msg.mc_data);
        }
      } catch (err) {
        console.error("Lỗi xử lý gói tin WebSocket:", err);
      }
    };

    ws.onclose = () => {
      setTimeout(connectWebSocket, 2000);
    };
  }

  connectWebSocket();
})();
