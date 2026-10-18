/**
 * Engine Kết Xuất Sân Khấu TikTok Idol Dance (stage_renderer.js)
 * Thiết kế chuẩn theo khung hình TikTok Idol Dance thực tế (Thigh-Up Portrait ~85% chiều cao khung hình):
 * 1. Phông nền Rèm Nhung Đen Studio có nếp gấp ánh sáng + Hạt Đom Đóm Vàng Bokeh (Gold Bokeh).
 * 2. Nhân vật Idol cận cảnh (Thigh-Up Portrait) với tỷ lệ cơ thể quyến rũ, tóc mái thưa đen mượt,
 *    kính gọng mảnh thời trang, tai nghe quàng cổ, bodysuit dài tay hồng phấn ôm dáng,
 *    vòng tay ngọc bích & lắc vàng, chuyển động vũ đạo mượt mà ở 60 FPS theo từng Tier quà tặng.
 * 3. Chế độ 'video_loop': Chuyển mạch Video MP4 Dual-Buffer 0ms không đen hình.
 */

class IdolStageRenderer {
  constructor(canvasId) {
    this.canvas = document.getElementById(canvasId);
    this.ctx = this.canvas.getContext("2d");

    this.videoLayer = document.getElementById("videoEngineLayer");
    this.videoA = document.getElementById("videoBufferA");
    this.videoB = document.getElementById("videoBufferB");
    this.activeVideoSlot = "A";

    this.renderMode = "3d_idol";
    this.characterStyle = "tiktok_muse";
    this.currentTierId = "idle";
    this.bpm = 105;
    this.cameraZoom = 1.0;
    this.cameraOffsetX = 0;
    this.cameraOffsetY = 0;
    this.cameraDynamicMotion = true;
    this.lightingIntensity = 0.85;
    this.particleEffect = "gold_bokeh";

    this.particles = [];
    this.floatingBursts = [];
    this.startTime = performance.now();

    this._initParticles(48);
    this._bindResize();
    this._resizeCanvas();
    requestAnimationFrame((ts) => this._renderLoop(ts));
  }

  _bindResize() {
    window.addEventListener("resize", () => this._resizeCanvas());
  }

  _resizeCanvas() {
    const container = document.getElementById("stageContainer");
    if (!container) return;
    const rect = container.getBoundingClientRect();
    this.canvas.width = Math.max(320, Math.floor(rect.width));
    this.canvas.height = Math.max(568, Math.floor(rect.height));
  }

  _initParticles(count) {
    this.particles = [];
    for (let i = 0; i < count; i++) {
      this.particles.push({
        x: Math.random(),
        y: Math.random(),
        size: 1.5 + Math.random() * 3.8,
        speedY: 0.0005 + Math.random() * 0.0018,
        speedX: (Math.random() - 0.5) * 0.0008,
        phase: Math.random() * Math.PI * 2,
        alpha: 0.35 + Math.random() * 0.65,
      });
    }
  }

  applyRoomDesign(design) {
    if (!design) return;
    this.renderMode = design.render_mode || "3d_idol";
    this.characterStyle = design.idol_character_style || "tiktok_muse";
    this.cameraZoom = parseFloat(design.camera_zoom ?? 1.0);
    this.cameraOffsetX = parseFloat(design.camera_offset_x ?? 0);
    this.cameraOffsetY = parseFloat(design.camera_offset_y ?? 0);
    this.cameraDynamicMotion = Boolean(design.camera_dynamic_motion ?? true);
    this.lightingIntensity = parseFloat(design.stage_lighting_intensity ?? 0.85);
    this.particleEffect = design.particle_effect || "gold_bokeh";

    if (this.renderMode === "video_loop") {
      this.videoLayer.classList.remove("hidden");
      const activeVid = this.activeVideoSlot === "A" ? this.videoA : this.videoB;
      if (!activeVid.getAttribute("data-src")) {
        this._crossfadeVideo("/assets/videos/idle.mp4");
      } else if (activeVid.paused) {
        activeVid.play().catch(() => {});
      }
    } else {
      this.videoLayer.classList.add("hidden");
      this.videoA.pause();
      this.videoB.pause();
    }
    this._applyVideoTransform();
    setTimeout(() => this._resizeCanvas(), 50);
  }

  _applyVideoTransform() {
    const transformStr = `scale(${this.cameraZoom}) translate(${this.cameraOffsetX}px, ${this.cameraOffsetY}px)`;
    this.videoA.style.transform = transformStr;
    this.videoB.style.transform = transformStr;
  }

  switchDanceTier(tierId, tierConfig) {
    this.currentTierId = tierId || "idle";
    if (tierConfig && tierConfig.bpm) {
      this.bpm = parseInt(tierConfig.bpm, 10) || 110;
    }

    const flash = document.getElementById("stageFlashOverlay");
    if (flash) {
      flash.classList.add("flash-active");
      setTimeout(() => flash.classList.remove("flash-active"), 240);
    }

    if (tierConfig && tierConfig.video_file) {
      this._crossfadeVideo(tierConfig.video_file);
    }

    if (tierId !== "idle") {
      this.spawnGiftBurst(tierConfig?.color || "#fde047", tierId === "tier_4" ? 40 : 20);
    }
  }

  _crossfadeVideo(videoUrl) {
    const nextVideo = this.activeVideoSlot === "A" ? this.videoB : this.videoA;
    const currentVideo = this.activeVideoSlot === "A" ? this.videoA : this.videoB;

    if (nextVideo.getAttribute("data-src") !== videoUrl) {
      nextVideo.src = videoUrl;
      nextVideo.setAttribute("data-src", videoUrl);
    }

    nextVideo.currentTime = 0;
    nextVideo.play().then(() => {
      nextVideo.classList.add("active");
      currentVideo.classList.remove("active");
      currentVideo.pause();
      this.activeVideoSlot = this.activeVideoSlot === "A" ? "B" : "A";
      window.dispatchEvent(new CustomEvent("stage-video-swapped"));
    }).catch(() => {});
  }

  spawnGiftBurst(color = "#fde047", count = 25) {
    for (let i = 0; i < count; i++) {
      const angle = (Math.PI * 2 * i) / count + Math.random() * 0.3;
      const speed = 1.8 + Math.random() * 5;
      this.floatingBursts.push({
        x: this.canvas.width * 0.5,
        y: this.canvas.height * 0.45,
        vx: Math.cos(angle) * speed,
        vy: Math.sin(angle) * speed - 1.5,
        size: 3 + Math.random() * 5,
        alpha: 1.0,
        color: color,
      });
    }
  }

  _getStylePalette() {
    const palettes = {
      tiktok_muse: {
        hair: "#1d1518",
        hairHighlight: "#3b2c32",
        skin: "#ffeef2",
        skinShadow: "#f5d0da",
        outfitMain: "#f5dce8",
        outfitShade: "#dfc0d0",
        outfitEdge: "#ffffff",
        lip: "#f43f5e",
        glasses: "rgba(226, 232, 240, 0.78)",
        glow: "#fde047",
        wearGlasses: true,
      },
      neon_queen: {
        hair: "#0f172a",
        hairHighlight: "#00f2fe",
        skin: "#ffecf0",
        skinShadow: "#f3c6d3",
        outfitMain: "#2e1065",
        outfitShade: "#1e1b4b",
        outfitEdge: "#00f2fe",
        lip: "#ec4899",
        glasses: "rgba(0, 242, 254, 0.75)",
        glow: "#00f2fe",
        wearGlasses: false,
      },
      kawaii_star: {
        hair: "#3b1d2e",
        hairHighlight: "#ff85d8",
        skin: "#fff0f3",
        skinShadow: "#f9cbd6",
        outfitMain: "#fbcfe8",
        outfitShade: "#f472b6",
        outfitEdge: "#fff1f2",
        lip: "#fb7185",
        glasses: "rgba(255, 182, 230, 0.8)",
        glow: "#ff6bcb",
        wearGlasses: true,
      },
      cyber_valkyrie: {
        hair: "#172554",
        hairHighlight: "#38bdf8",
        skin: "#ffeef2",
        skinShadow: "#e2cbd3",
        outfitMain: "#1e293b",
        outfitShade: "#0f172a",
        outfitEdge: "#38bdf8",
        lip: "#f43f5e",
        glasses: "rgba(56, 189, 248, 0.75)",
        glow: "#38bdf8",
        wearGlasses: false,
      },
      gold_diva: {
        hair: "#271c15",
        hairHighlight: "#fbbf24",
        skin: "#fff1eb",
        skinShadow: "#f3cfc2",
        outfitMain: "#fef3c7",
        outfitShade: "#d97706",
        outfitEdge: "#fde047",
        lip: "#e11d48",
        glasses: "rgba(253, 224, 71, 0.8)",
        glow: "#fbbf24",
        wearGlasses: true,
      },
    };
    return palettes[this.characterStyle] || palettes.tiktok_muse;
  }

  _renderLoop(timestamp) {
    const dt = (timestamp - this.startTime) / 1000;
    const w = this.canvas.width;
    const h = this.canvas.height;
    const ctx = this.ctx;

    ctx.clearRect(0, 0, w, h);

    const beatFreq = this.bpm / 60;
    const beatCycle = (dt * beatFreq) % 1;
    const beatPulse = Math.pow(Math.max(0, 1 - beatCycle * 2.2), 2);
    const phase = dt * beatFreq * Math.PI;

    if (this.renderMode === "3d_idol") {
      // 1. Vẽ Phông Rèm Nhung Đen Studio (Giống ảnh mẫu TikTok Live)
      this._drawVelvetCurtainBackground(ctx, w, h, phase, beatPulse);

      // 2. Vẽ Ghế Studio phía sau lưng Idol
      ctx.save();
      const baseScale = h / 780;
      let dynZoom = this.cameraZoom * baseScale;
      let dynX = this.cameraOffsetX * baseScale;
      let dynY = this.cameraOffsetY * baseScale;

      if (this.cameraDynamicMotion && this.currentTierId !== "idle") {
        const zoomIntensity = this.currentTierId === "tier_4" ? 0.05 : 0.025;
        dynZoom += Math.sin(phase * 0.5) * zoomIntensity * baseScale + beatPulse * 0.015 * baseScale;
        dynX += Math.sin(phase * 0.5) * 6 * baseScale;
      }

      // Trọng tâm khung hình Thigh-Up Portrait: từ đỉnh đầu (13%h) tới đùi (96%h)
      ctx.translate(w * 0.5 + dynX, h * 0.52 + dynY);
      ctx.scale(dynZoom, dynZoom);

      this._drawStudioChairBack(ctx);
      this._drawPortraitTikTokIdol(ctx, phase, beatPulse);

      ctx.restore();
    }

    // 3. Vẽ Hạt Đom Đóm Vàng Bokeh (Gold Bokeh) bay khắp màn hình giống hệt ảnh mẫu
    this._drawParticles(ctx, w, h, dt, beatPulse);
    this._drawGiftBursts(ctx);

    requestAnimationFrame((ts) => this._renderLoop(ts));
  }

  _drawVelvetCurtainBackground(ctx, w, h, phase, beatPulse) {
    ctx.save();
    // Vẽ các nếp gấp dọc của rèm nhung đen
    const numFolds = 11;
    const foldW = w / numFolds;
    for (let i = 0; i < numFolds; i++) {
      const x = i * foldW;
      const g = ctx.createLinearGradient(x, 0, x + foldW, 0);
      g.addColorStop(0, "rgba(6, 5, 8, 0.92)");
      g.addColorStop(0.5, "rgba(24, 21, 29, 0.65)");
      g.addColorStop(1, "rgba(6, 5, 8, 0.92)");
      ctx.fillStyle = g;
      ctx.fillRect(x, 0, foldW + 1, h);
    }

    // Ánh đèn Beauty Softbox dịu nhẹ chiếu sáng khuôn mặt và thân Idol
    if (this.lightingIntensity > 0.05) {
      const palette = this._getStylePalette();
      const spotGrad = ctx.createRadialGradient(
        w * 0.5,
        h * 0.38,
        20,
        w * 0.5,
        h * 0.45,
        w * 0.65
      );
      const alpha = (0.14 + beatPulse * 0.08) * this.lightingIntensity;
      spotGrad.addColorStop(0, this._hexToRgba(palette.glow, alpha));
      spotGrad.addColorStop(1, "rgba(0,0,0,0)");
      ctx.fillStyle = spotGrad;
      ctx.fillRect(0, 0, w, h);
    }
    ctx.restore();
  }

  _drawStudioChairBack(ctx) {
    ctx.save();
    // Tựa lưng ghế gaming/studio màu đen mờ phía sau hông Idol giống trong ảnh mẫu
    ctx.fillStyle = "#121016";
    ctx.strokeStyle = "rgba(255, 255, 255, 0.07)";
    ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.roundRect(-135, -35, 190, 320, 40);
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  _drawPortraitTikTokIdol(ctx, phase, beatPulse) {
    const p = this._getStylePalette();
    const tier = this.currentTierId;

    // Chuyển động vũ đạo TikTok Dance tự nhiên, quyến rũ theo từng Tier quà tặng
    let bounceY = 0;
    let hipSwayX = 0;
    let chestSwayX = 0;
    let shoulderTilt = 0;
    let headTilt = 0;

    // Tọa độ bàn tay phải (bên trái màn hình) & bàn tay trái (bên phải màn hình, đưa ra phía trước như ảnh mẫu)
    let rHandX = -98;
    let rHandY = 92;
    let lHandX = 52;
    let lHandY = 95;

    if (tier === "idle") {
      // Điệu nhún nhảy nhẹ nhàng, tay phải chống hông, tay trái vẫy nhẹ phía trước giống ảnh mẫu
      bounceY = Math.sin(phase) * 5;
      hipSwayX = Math.sin(phase * 0.5) * 14;
      chestSwayX = -Math.sin(phase * 0.5) * 6;
      shoulderTilt = Math.sin(phase * 0.5) * 0.04;
      headTilt = Math.sin(phase * 0.5) * 0.05;

      rHandX = -96 + hipSwayX * 0.8;
      rHandY = 85 + bounceY;
      lHandX = 48 + Math.sin(phase) * 24;
      lHandY = 88 + Math.cos(phase) * 18;
    } else if (tier === "tier_1") {
      // Tier 1: Vũ đạo Thả Tim & Chạm Má dễ thương (100x Dance)
      bounceY = Math.abs(Math.sin(phase * 1.5)) * 12;
      hipSwayX = Math.sin(phase) * 26;
      chestSwayX = Math.cos(phase) * 12;
      shoulderTilt = Math.sin(phase) * 0.07;
      headTilt = Math.sin(phase) * 0.1;

      rHandX = -52 + Math.sin(phase) * 15;
      rHandY = -125 + Math.cos(phase) * 12;
      lHandX = 52 - Math.sin(phase) * 15;
      lHandY = -125 + Math.cos(phase) * 12;
    } else if (tier === "tier_2") {
      // Tier 2: Vũ đạo K-Pop Cuộn Tay & Đánh Hông (300x Dance)
      bounceY = Math.abs(Math.sin(phase * 2)) * 15;
      hipSwayX = Math.sin(phase * 1.5) * 34;
      chestSwayX = -Math.sin(phase * 1.5) * 16;
      shoulderTilt = Math.cos(phase * 1.5) * 0.09;
      headTilt = Math.sin(phase * 1.5) * 0.11;

      rHandX = -85 + Math.cos(phase * 2) * 45;
      rHandY = -20 + Math.sin(phase * 2) * 55;
      lHandX = 65 + Math.sin(phase * 2) * 50;
      lHandY = 15 + Math.cos(phase * 2) * 55;
    } else if (tier === "tier_3") {
      // Tier 3: Vũ đạo VIP Body Roll & Wave quyến rũ (500x Dance)
      bounceY = Math.sin(phase * 2) * 16;
      hipSwayX = Math.sin(phase * 2) * 40;
      chestSwayX = Math.sin(phase * 2 - 1.1) * 22;
      shoulderTilt = Math.sin(phase * 2) * 0.1;
      headTilt = Math.cos(phase * 2) * 0.12;

      rHandX = -92 + hipSwayX * 0.9;
      rHandY = 78 + bounceY;
      lHandX = 45 + Math.sin(phase * 2) * 58;
      lHandY = 65 + Math.cos(phase * 2) * 42;
    } else {
      // Tier 4: Siêu Vũ Đạo Vũ Trụ 999x Dance
      bounceY = Math.abs(Math.sin(phase * 2.5)) * 20;
      hipSwayX = Math.sin(phase * 2.5) * 44;
      chestSwayX = -Math.sin(phase * 2.5) * 24;
      shoulderTilt = Math.sin(phase * 2.5) * 0.12;
      headTilt = Math.sin(phase * 2.5) * 0.14;

      rHandX = -75 + Math.sin(phase * 2.5) * 60;
      rHandY = -95 + Math.cos(phase * 2.5) * 70;
      lHandX = 75 - Math.cos(phase * 2.5) * 60;
      lHandY = -95 + Math.sin(phase * 2.5) * 70;
    }

    const headX = chestSwayX * 0.7;
    const headY = -205 + bounceY * 0.8;
    const neckY = -125 + bounceY * 0.85;
    const shoulderY = -92 + bounceY;
    const waistX = (chestSwayX + hipSwayX) * 0.45;
    const waistY = 38 + bounceY * 0.9;
    const hipY = 122 + bounceY * 0.7;

    ctx.save();

    // 1. Tóc dài phía sau vai & lưng
    this._drawBackHair(ctx, headX, headY, chestSwayX, phase, p);

    // 2. Cánh tay phải (Phía bên trái hình, chống hông hoặc nhảy, đeo vòng ngọc bích xanh)
    this._drawRightArmWithJadeBracelet(
      ctx,
      chestSwayX - 96,
      shoulderY + 8,
      rHandX,
      rHandY,
      p
    );

    // 3. Đùi & Chân Idol (Từ hông kéo dài xuống đáy khung hình 96%h giống ảnh mẫu)
    this._drawThighs(ctx, hipSwayX, hipY, bounceY, p);

    // 4. Thân trên, Xương quai xanh & Bodysuit Hồng Phấn ôm sát có nếp nhăn eo tự nhiên
    this._drawFittedBodysuitTorso(
      ctx,
      chestSwayX,
      neckY,
      shoulderY,
      waistX,
      waistY,
      hipSwayX,
      hipY,
      shoulderTilt,
      p
    );

    // 5. Tai nghe dây quàng cổ màu đen (Neckband Mic) giống hệt trong ảnh mẫu
    this._drawNeckbandMic(ctx, chestSwayX, neckY, shoulderY);

    // 6. Đầu, Khuôn mặt cận cảnh, Mái thưa Hàn Quốc & Kính gọng mảnh
    this._drawPortraitFaceAndGlasses(ctx, headX, headY, headTilt, phase, tier, p);

    // 7. Cánh tay trái (Đưa ra phía trước mặt/hông tạo chiều sâu Foreshortening, đeo lắc vàng)
    this._drawLeftArmForeground(
      ctx,
      chestSwayX + 96,
      shoulderY + 10,
      lHandX,
      lHandY,
      p
    );

    ctx.restore();
  }

  _drawBackHair(ctx, hx, hy, chestX, phase, p) {
    ctx.save();
    const sway = Math.sin(phase * 0.5) * 10;
    ctx.fillStyle = p.hair;
    ctx.beginPath();
    ctx.moveTo(hx - 68, hy - 10);
    ctx.bezierCurveTo(
      hx - 95 + sway,
      hy + 70,
      chestX - 88 + sway,
      hy + 175,
      chestX - 55 + sway,
      hy + 225
    );
    ctx.lineTo(chestX + 55 + sway, hy + 225);
    ctx.bezierCurveTo(
      chestX + 88 + sway,
      hy + 175,
      hx + 95 + sway,
      hy + 70,
      hx + 68,
      hy - 10
    );
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  _drawThighs(ctx, hipX, hipY, bounceY, p) {
    ctx.save();
    // Đùi phải (bên trái hình) & Đùi trái (bên phải hình) mịn màng
    const legGrad = ctx.createLinearGradient(hipX - 90, hipY, hipX + 90, hipY + 260);
    legGrad.addColorStop(0, p.skin);
    legGrad.addColorStop(1, p.skinShadow);
    ctx.fillStyle = legGrad;

    // Đùi bên trái màn hình
    ctx.beginPath();
    ctx.moveTo(hipX - 86, hipY + 15);
    ctx.quadraticCurveTo(hipX - 82, hipY + 145, hipX - 64, hipY + 280);
    ctx.lineTo(hipX - 6, hipY + 280);
    ctx.quadraticCurveTo(hipX - 4, hipY + 140, hipX - 2, hipY + 32);
    ctx.closePath();
    ctx.fill();

    // Đùi bên phải màn hình
    ctx.beginPath();
    ctx.moveTo(hipX + 2, hipY + 32);
    ctx.quadraticCurveTo(hipX + 8, hipY + 140, hipX + 12, hipY + 280);
    ctx.lineTo(hipX + 74, hipY + 280);
    ctx.quadraticCurveTo(hipX + 90, hipY + 145, hipX + 86, hipY + 15);
    ctx.closePath();
    ctx.fill();

    // Đường bóng đổ nhẹ giữa 2 đùi
    ctx.strokeStyle = "rgba(180, 120, 140, 0.35)";
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(hipX, hipY + 34);
    ctx.lineTo(hipX + 3, hipY + 260);
    ctx.stroke();
    ctx.restore();
  }

  _drawFittedBodysuitTorso(ctx, chestX, neckY, shoulderY, waistX, waistY, hipX, hipY, tilt, p) {
    ctx.save();

    // 1. Vùng cổ và ngực trên (Scoop Neckline rộng như ảnh mẫu)
    const skinGrad = ctx.createLinearGradient(chestX, neckY - 30, chestX, shoulderY + 65);
    skinGrad.addColorStop(0, p.skinShadow);
    skinGrad.addColorStop(0.35, p.skin);
    skinGrad.addColorStop(1, p.skin);
    ctx.fillStyle = skinGrad;

    ctx.beginPath();
    ctx.moveTo(chestX - 26, neckY - 30);
    ctx.quadraticCurveTo(chestX - 28, neckY + 15, chestX - 85, shoulderY + 2);
    ctx.lineTo(chestX - 72, shoulderY + 85);
    ctx.lineTo(chestX + 72, shoulderY + 85);
    ctx.lineTo(chestX + 85, shoulderY + 2);
    ctx.quadraticCurveTo(chestX + 28, neckY + 15, chestX + 26, neckY - 30);
    ctx.closePath();
    ctx.fill();

    // Đường xương quai xanh tinh tế (Collarbones)
    ctx.strokeStyle = "rgba(215, 155, 172, 0.55)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(chestX - 58, shoulderY + 8);
    ctx.quadraticCurveTo(chestX - 28, shoulderY + 16, chestX - 10, shoulderY + 14);
    ctx.moveTo(chestX + 58, shoulderY + 8);
    ctx.quadraticCurveTo(chestX + 28, shoulderY + 16, chestX + 10, shoulderY + 14);
    ctx.stroke();

    // 2. Thân áo Bodysuit / Romper Hồng Phấn ôm sát từ vai qua eo xuống hông
    const suitGrad = ctx.createLinearGradient(chestX - 95, shoulderY, hipX + 95, hipY + 40);
    suitGrad.addColorStop(0, p.outfitMain);
    suitGrad.addColorStop(0.55, "#fdf2f8");
    suitGrad.addColorStop(1, p.outfitShade);
    ctx.fillStyle = suitGrad;

    ctx.beginPath();
    // Vai trái của áo
    ctx.moveTo(chestX - 98, shoulderY + 4);
    ctx.lineTo(chestX - 66, shoulderY - 2);
    // Viền cổ áo chữ U sâu (Scoop Neck)
    ctx.bezierCurveTo(
      chestX - 62,
      shoulderY + 72,
      chestX + 62,
      shoulderY + 72,
      chestX + 66,
      shoulderY - 2
    );
    // Vai phải của áo
    ctx.lineTo(chestX + 98, shoulderY + 4);
    // Đường nách -> eo -> hông bên phải
    ctx.bezierCurveTo(
      chestX + 90,
      shoulderY + 65,
      waistX + 60,
      waistY - 20,
      waistX + 58,
      waistY + 15
    );
    ctx.quadraticCurveTo(hipX + 86, waistY + 55, hipX + 88, hipY + 22);
    // Đường gấu quần Romper bên phải -> đáy -> bên trái
    ctx.quadraticCurveTo(hipX + 45, hipY + 14, hipX, hipY + 36);
    ctx.quadraticCurveTo(hipX - 45, hipY + 14, hipX - 88, hipY + 22);
    // Đường hông -> eo -> nách bên trái
    ctx.quadraticCurveTo(hipX - 86, waistY + 55, waistX - 58, waistY + 15);
    ctx.bezierCurveTo(
      waistX - 60,
      waistY - 20,
      chestX - 90,
      shoulderY + 65,
      chestX - 98,
      shoulderY + 4
    );
    ctx.closePath();
    ctx.fill();

    // Viền cổ áo và các nếp gấp vải ôm eo (Ruching folds) giống ảnh mẫu
    ctx.strokeStyle = p.outfitShade;
    ctx.lineWidth = 1.6;
    for (let fy = waistY - 22; fy <= waistY + 48; fy += 14) {
      ctx.beginPath();
      ctx.moveTo(waistX - 46, fy);
      ctx.quadraticCurveTo(waistX, fy + 7, waistX + 46, fy - 2);
      ctx.stroke();
    }

    // Bóng đổ tạo khối vòng 1 tự nhiên
    ctx.strokeStyle = "rgba(205, 165, 185, 0.45)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.arc(chestX - 34, shoulderY + 86, 26, 0.15 * Math.PI, 0.85 * Math.PI);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(chestX + 34, shoulderY + 86, 26, 0.15 * Math.PI, 0.85 * Math.PI);
    ctx.stroke();

    ctx.restore();
  }

  _drawRightArmWithJadeBracelet(ctx, sx, sy, handX, handY, p) {
    ctx.save();
    // Khuỷu tay phải đưa ra ngoài
    const elbowX = sx - 36;
    const elbowY = (sy + handY) * 0.5 + 10;

    // Ống tay áo dài hồng phấn
    ctx.strokeStyle = p.outfitMain;
    ctx.lineWidth = 30;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(sx, sy);
    ctx.lineTo(elbowX, elbowY);
    ctx.lineTo(handX, handY);
    ctx.stroke();

    // Vòng tay Ngọc Bích Xanh (Jade Bangle) ở cổ tay phải giống hệt ảnh mẫu
    ctx.strokeStyle = "#86efac";
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.arc(handX + 3, handY - 4, 14, 0, Math.PI * 2);
    ctx.stroke();

    // Bàn tay phải
    ctx.fillStyle = p.skin;
    ctx.beginPath();
    ctx.ellipse(handX + 8, handY + 10, 14, 18, -0.3, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  _drawLeftArmForeground(ctx, sx, sy, handX, handY, p) {
    ctx.save();
    const elbowX = sx + 22;
    const elbowY = (sy + handY) * 0.5 + 18;

    // Ống tay áo dài bên trái
    ctx.strokeStyle = p.outfitMain;
    ctx.lineWidth = 32;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(sx, sy);
    ctx.lineTo(elbowX, elbowY);
    ctx.lineTo(handX, handY);
    ctx.stroke();

    // Lắc tay Vàng (Gold Bracelet) trên cổ tay trái giống hệt ảnh mẫu
    ctx.strokeStyle = "#fde047";
    ctx.lineWidth = 4.5;
    ctx.beginPath();
    ctx.ellipse(handX + 4, handY - 6, 16, 8, -0.25, 0, Math.PI * 2);
    ctx.stroke();

    // Bàn tay trái đưa ra phía trước (Foreshortened Hand Gesture)
    ctx.fillStyle = p.skin;
    ctx.beginPath();
    ctx.ellipse(handX - 6, handY + 12, 22, 16, 0.35, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  _drawNeckbandMic(ctx, chestX, neckY, shoulderY) {
    ctx.save();
    // Dây tai nghe / mic thu âm màu đen đeo quanh cổ giống hệt trong ảnh mẫu
    ctx.strokeStyle = "#18181b";
    ctx.lineWidth = 3.2;
    ctx.beginPath();
    ctx.moveTo(chestX - 28, neckY - 22);
    ctx.bezierCurveTo(
      chestX - 48,
      shoulderY + 5,
      chestX - 42,
      shoulderY + 35,
      chestX - 24,
      shoulderY + 46
    );
    ctx.stroke();

    // Đầu thu mic nhỏ màu đen trên ngực trái
    ctx.fillStyle = "#09090b";
    ctx.beginPath();
    ctx.save();
    ctx.translate(chestX - 24, shoulderY + 46);
    ctx.rotate(0.45);
    ctx.roundRect(-6, -14, 12, 28, 5);
    ctx.fill();
    ctx.restore();

    // Dây bên phải
    ctx.beginPath();
    ctx.moveTo(chestX + 28, neckY - 22);
    ctx.quadraticCurveTo(chestX + 45, shoulderY + 2, chestX + 52, shoulderY + 16);
    ctx.stroke();
    ctx.fillStyle = "#09090b";
    ctx.beginPath();
    ctx.arc(chestX + 52, shoulderY + 16, 6, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  _drawPortraitFaceAndGlasses(ctx, hx, hy, tilt, phase, tier, p) {
    ctx.save();
    ctx.translate(hx, hy);
    ctx.rotate(tilt);

    // 1. Khuôn mặt V-Line thanh tú
    const faceGrad = ctx.createRadialGradient(0, -5, 10, 0, 0, 68);
    faceGrad.addColorStop(0, "#fff5f7");
    faceGrad.addColorStop(1, p.skin);
    ctx.fillStyle = faceGrad;

    ctx.beginPath();
    ctx.moveTo(-54, -22);
    ctx.bezierCurveTo(-56, 22, -32, 62, 0, 68);
    ctx.bezierCurveTo(32, 62, 56, 22, 54, -22);
    ctx.bezierCurveTo(54, -68, -54, -68, -54, -22);
    ctx.closePath();
    ctx.fill();

    // 2. Má hồng ửng nhẹ dưới mắt
    ctx.fillStyle = "rgba(251, 113, 133, 0.24)";
    ctx.beginPath();
    ctx.ellipse(-28, 14, 14, 8, 0, 0, Math.PI * 2);
    ctx.ellipse(28, 14, 14, 8, 0, 0, Math.PI * 2);
    ctx.fill();

    // 3. Đôi mắt to có hồn + Lông mi cong
    const isBlinking = Math.sin(phase * 0.75) > 0.95;
    [-23, 23].forEach((ex, idx) => {
      const dir = idx === 0 ? -1 : 1;
      // Lông mày thanh mảnh
      ctx.strokeStyle = "#271c1f";
      ctx.lineWidth = 2.2;
      ctx.beginPath();
      ctx.moveTo(ex - 13, -15);
      ctx.quadraticCurveTo(ex, -20, ex + 13, -15);
      ctx.stroke();

      if (isBlinking) {
        ctx.strokeStyle = "#1e1b24";
        ctx.lineWidth = 2.4;
        ctx.beginPath();
        ctx.arc(ex, -2, 9, 0.1 * Math.PI, 0.9 * Math.PI);
        ctx.stroke();
      } else {
        // Tròng trắng
        ctx.fillStyle = "#ffffff";
        ctx.beginPath();
        ctx.ellipse(ex, -2, 11, 6.5, 0, 0, Math.PI * 2);
        ctx.fill();

        // Con ngươi nâu đen sâu thẳm
        ctx.fillStyle = "#23171b";
        ctx.beginPath();
        ctx.arc(ex, -2, 6, 0, Math.PI * 2);
        ctx.fill();

        // Đốm sáng Catchlight trong mắt
        ctx.fillStyle = "#ffffff";
        ctx.beginPath();
        ctx.arc(ex - 2, -4, 2, 0, Math.PI * 2);
        ctx.fill();

        // Đường mí mắt & Eyeliner sắc nét
        ctx.strokeStyle = "#181115";
        ctx.lineWidth = 2.4;
        ctx.beginPath();
        ctx.moveTo(ex - 12, -3);
        ctx.quadraticCurveTo(ex, -11, ex + 13 * dir, -2);
        ctx.stroke();
      }
    });

    // 4. Sống mũi cao dọc thanh thoát
    ctx.strokeStyle = "rgba(210, 150, 165, 0.55)";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(-2, -4);
    ctx.lineTo(-3, 18);
    ctx.quadraticCurveTo(0, 22, 4, 19);
    ctx.stroke();

    // 5. Đôi môi hồng căng mọng (Glossy Lips)
    ctx.fillStyle = p.lip;
    ctx.beginPath();
    ctx.moveTo(-14, 38);
    ctx.quadraticCurveTo(-5, 33, 0, 36);
    ctx.quadraticCurveTo(5, 33, 14, 38);
    ctx.quadraticCurveTo(0, 47, -14, 38);
    ctx.closePath();
    ctx.fill();

    // Ánh son bóng trên môi dưới
    ctx.fillStyle = "rgba(255, 255, 255, 0.55)";
    ctx.beginPath();
    ctx.ellipse(0, 41, 5, 1.5, 0, 0, Math.PI * 2);
    ctx.fill();

    // 6. Kính Mắt Gọng Mảnh Thời Trang (Giống hệt kính Idol đeo trong ảnh mẫu!)
    if (p.wearGlasses) {
      ctx.save();
      // Tròng kính hơi ánh khói nhẹ
      ctx.fillStyle = "rgba(30, 25, 38, 0.16)";
      ctx.strokeStyle = p.glasses;
      ctx.lineWidth = 1.8;

      // Mắt kính trái
      ctx.beginPath();
      ctx.ellipse(-24, 1, 19, 11.5, 0.05, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      // Mắt kính phải
      ctx.beginPath();
      ctx.ellipse(24, 1, 19, 11.5, -0.05, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();

      // Cầu kính giữa mũi
      ctx.beginPath();
      ctx.moveTo(-5, 0);
      ctx.quadraticCurveTo(0, -3, 5, 0);
      ctx.stroke();

      // Ánh phản quang nhẹ trên tròng kính
      ctx.strokeStyle = "rgba(255, 255, 255, 0.45)";
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo(-34, -4);
      ctx.lineTo(-26, 6);
      ctx.moveTo(14, -4);
      ctx.lineTo(22, 6);
      ctx.stroke();
      ctx.restore();
    }

    // 7. Mái Tóc Thưa Hàn Quốc (Wispy Bangs) & Tóc Mai 2 Bên Má giống hệt ảnh mẫu
    ctx.fillStyle = p.hair;
    ctx.beginPath();
    // Vòm tóc đỉnh đầu
    ctx.arc(0, -16, 60, Math.PI * 0.92, Math.PI * 2.08);
    ctx.fill();

    // Các lọn tóc mái che trán tự nhiên
    for (let bx = -44; bx <= 44; bx += 11) {
      ctx.beginPath();
      ctx.moveTo(bx - 8, -48);
      ctx.quadraticCurveTo(bx, -14, bx + 3, -10);
      ctx.quadraticCurveTo(bx + 7, -14, bx + 8, -48);
      ctx.closePath();
      ctx.fill();
    }

    // Tóc mai ôm sát 2 bên thái dương
    [-1, 1].forEach((dir) => {
      ctx.beginPath();
      ctx.moveTo(dir * 52, -32);
      ctx.quadraticCurveTo(dir * 62, 10, dir * 48, 52);
      ctx.quadraticCurveTo(dir * 50, 5, dir * 44, -28);
      ctx.closePath();
      ctx.fill();
    });

    ctx.restore();
  }

  _drawHeartShape(ctx, x, y, size, color) {
    ctx.save();
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(x, y + size * 0.3);
    ctx.bezierCurveTo(x, y, x - size, y, x - size, y + size * 0.4);
    ctx.bezierCurveTo(x - size, y + size * 0.8, x, y + size * 1.1, x, y + size * 1.3);
    ctx.bezierCurveTo(x, y + size * 1.1, x + size, y + size * 0.8, x + size, y + size * 0.4);
    ctx.bezierCurveTo(x + size, y, x, y, x, y + size * 0.3);
    ctx.fill();
    ctx.restore();
  }

  _drawParticles(ctx, w, h, dt, beatPulse) {
    if (this.particleEffect === "none") return;
    ctx.save();

    this.particles.forEach((p) => {
      p.y -= p.speedY * (this.currentTierId === "idle" ? 1 : 1.8);
      p.x += p.speedX + Math.sin(dt * 1.5 + p.phase) * 0.0005;
      if (p.y < -0.05) {
        p.y = 1.05;
        p.x = Math.random();
      }
      if (p.x < 0) p.x = 1;
      if (p.x > 1) p.x = 0;

      const px = p.x * w;
      const py = p.y * h;
      const twinkle = 0.45 + 0.55 * Math.sin(dt * 3.5 + p.phase);

      if (this.particleEffect === "floating_hearts") {
        this._drawHeartShape(ctx, px, py, p.size * 2.2, "rgba(255, 107, 203, 0.75)");
      } else if (this.particleEffect === "laser_matrix") {
        ctx.strokeStyle = "rgba(0, 242, 254, 0.55)";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(px, py);
        ctx.lineTo(px, py + p.size * 6);
        ctx.stroke();
      } else {
        // Mặc định: Hạt Đom Đóm Vàng Bokeh (gold_bokeh / neon_sparks / gold_confetti) giống hệt ảnh mẫu
        const radius = p.size * (0.9 + beatPulse * 0.35);
        const g = ctx.createRadialGradient(px, py, 0, px, py, radius * 2.4);
        g.addColorStop(0, `rgba(255, 250, 210, ${twinkle})`);
        g.addColorStop(0.45, `rgba(253, 210, 75, ${twinkle * 0.75})`);
        g.addColorStop(1, "rgba(251, 191, 36, 0)");
        ctx.fillStyle = g;
        ctx.beginPath();
        ctx.arc(px, py, radius * 2.4, 0, Math.PI * 2);
        ctx.fill();
      }
    });
    ctx.restore();
  }

  _drawGiftBursts(ctx) {
    if (!this.floatingBursts.length) return;
    ctx.save();
    for (let i = this.floatingBursts.length - 1; i >= 0; i--) {
      const b = this.floatingBursts[i];
      b.x += b.vx;
      b.y += b.vy;
      b.vy += 0.12;
      b.alpha -= 0.022;
      if (b.alpha <= 0) {
        this.floatingBursts.splice(i, 1);
        continue;
      }
      ctx.fillStyle = this._hexToRgba(b.color, b.alpha);
      ctx.beginPath();
      ctx.arc(b.x, b.y, b.size, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();
  }

  _hexToRgba(hex, alpha) {
    const clean = (hex || "#fde047").replace("#", "");
    const num = parseInt(clean.length === 3 ? clean.replace(/(.)/g, "$1$1") : clean, 16);
    const r = (num >> 16) & 255;
    const g = (num >> 8) & 255;
    const b = num & 255;
    return `rgba(${r}, ${g}, ${b}, ${alpha})`;
  }
}

window.IdolStageRenderer = IdolStageRenderer;
