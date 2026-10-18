/**
 * Bộ Trộn Âm Thanh Thông Minh & Điều Phối Giọng MC Ngoài Khung Hình (audio_mixer.js)
 * Tính năng:
 * - Phát nhạc nền (BGM) riêng biệt cho từng Tier vũ đạo (Idle, Tier 1 -> Tier 4).
 * - Cơ chế Auto-Ducking chuyên nghiệp: Tự động hạ nhỏ nhạc nền xuống 25% ngay khi MC cất tiếng nói
 *   và nâng mượt nhạc nền trở lại 100% khi MC nói xong.
 * - Bộ tổng hợp Hiệu ứng Âm thanh Sân khấu (Web Audio API SFX: Airhorn, VIP Siren, Cheer, Heart Pop).
 */

class SmartAudioMixer {
  constructor() {
    this.ctx = null;
    this.bgmAudio = new Audio();
    this.bgmAudio.loop = true;
    this.bgmAudio.volume = 0.65;

    this.mcAudio = new Audio();
    this.mcAudio.volume = 1.0;

    this.baseBgmVolume = 0.65;
    this.mcVolume = 1.0;
    this.duckingRatio = 0.25;
    this.isDucked = false;
    this.duckSafetyTimer = null;
    this.currentBgmUrl = "";
    this.unlocked = false;
    this.useVideoNativeAudio = false;

    // Cho phép tắt tiếng trong khung Preview nhỏ ở Studio để không bị vọng âm kép
    const params = new URLSearchParams(window.location.search);
    this.isMutedPreview = params.get("mute") === "1";

    this._setupListeners();
  }

  _setupListeners() {
    this.mcAudio.addEventListener("ended", () => {
      this._restoreBgmVolume();
    });
    this.mcAudio.addEventListener("error", () => {
      this._restoreBgmVolume();
    });

    // Nhận tín hiệu kích hoạt âm thanh hoặc bật/tắt tiếng từ cửa sổ Studio cha
    window.addEventListener("message", (event) => {
      const data = event.data || {};
      if (data.type === "unlock_audio") {
        this.unlockAudio();
      } else if (data.type === "set_mute_preview") {
        this.setMutePreview(Boolean(data.muted));
      }
    });
  }

  setVideoNativeAudioMode(enabled) {
    this.useVideoNativeAudio = Boolean(enabled);
    if (this.useVideoNativeAudio) {
      this.bgmAudio.pause();
    } else if (this.unlocked && this.currentBgmUrl && !this.isMutedPreview && this.bgmAudio.paused) {
      this.bgmAudio.play().catch(() => {});
    }
    this._applyCurrentBgmVolume();
  }

  setMutePreview(muted) {
    this.isMutedPreview = muted;
    this.mcAudio.volume = muted ? 0 : this.mcVolume;
    this._applyCurrentBgmVolume();
    if (!muted) {
      this.unlockAudio();
    }
  }

  unlockAudio() {
    if (this.isMutedPreview) return;
    if (!this.ctx) {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (AudioCtx) {
        this.ctx = new AudioCtx();
      }
    }
    if (this.ctx && this.ctx.state === "suspended") {
      this.ctx.resume();
    }
    this.unlocked = true;
    if (!this.useVideoNativeAudio && this.currentBgmUrl && this.bgmAudio.paused) {
      this.bgmAudio.play().catch(() => {});
    }
    this._applyCurrentBgmVolume();
    const banner = document.getElementById("audioUnlockBanner");
    if (banner) banner.classList.add("hidden");
  }

  updateConfig(mcConfig) {
    if (!mcConfig) return;
    if (typeof mcConfig.bgm_volume === "number") {
      this.baseBgmVolume = mcConfig.bgm_volume;
    }
    if (typeof mcConfig.mc_volume === "number") {
      this.mcVolume = mcConfig.mc_volume;
      this.mcAudio.volume = this.isMutedPreview ? 0 : this.mcVolume;
    }
    if (typeof mcConfig.bgm_ducking_ratio === "number") {
      this.duckingRatio = mcConfig.bgm_ducking_ratio;
    }
    this._applyCurrentBgmVolume();
  }

  switchBgm(bgmUrl) {
    if (!bgmUrl) return;
    const isSameTrack = this.currentBgmUrl === bgmUrl;
    this.currentBgmUrl = bgmUrl;

    if (this.isMutedPreview || this.useVideoNativeAudio) {
      this._applyCurrentBgmVolume();
      return;
    }
    if (isSameTrack && !this.bgmAudio.paused) return;

    this.bgmAudio.src = bgmUrl;
    this._applyCurrentBgmVolume();

    this.bgmAudio.play().then(() => {
      this.unlocked = true;
      const banner = document.getElementById("audioUnlockBanner");
      if (banner) banner.classList.add("hidden");
    }).catch(() => {
      const banner = document.getElementById("audioUnlockBanner");
      if (banner) banner.classList.remove("hidden");
    });
  }

  playMcVoice(mcData) {
    if (this.isMutedPreview || !mcData) return;

    if (mcData.sfx) {
      this.playStageSfx(mcData.sfx);
    }

    this._duckBgmVolume(mcData.ducking_ratio || this.duckingRatio);

    // Bộ hẹn giờ an toàn đảm bảo nhạc nền luôn tự động tăng lại 100% kể cả khi file âm thanh bị ngắt
    if (this.duckSafetyTimer) clearTimeout(this.duckSafetyTimer);
    const maxDuckMs = Math.max(3500, ((mcData.estimated_duration_sec || 5) + 1.8) * 1000);
    this.duckSafetyTimer = setTimeout(() => {
      this._restoreBgmVolume();
    }, maxDuckMs);

    if (mcData.audio_url) {
      this.mcAudio.pause();
      this.mcAudio.src = mcData.audio_url + "?t=" + Date.now();
      this.mcAudio.volume = Math.min(1.0, mcData.mc_volume ?? this.mcVolume);
      this.mcAudio.play().catch(() => {
        this._speakFallbackBrowser(mcData.text);
      });
    } else if (mcData.text) {
      this._speakFallbackBrowser(mcData.text);
    }
  }

  _speakFallbackBrowser(text) {
    if (!("speechSynthesis" in window)) {
      this._restoreBgmVolume();
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = "vi-VN";
      utter.rate = 1.15;
      utter.pitch = 1.1;
      utter.onend = () => this._restoreBgmVolume();
      utter.onerror = () => this._restoreBgmVolume();
      window.speechSynthesis.speak(utter);
    } catch (e) {
      this._restoreBgmVolume();
    }
  }

  _duckBgmVolume(ratio) {
    this.isDucked = true;
    this.duckingRatio = ratio || this.duckingRatio;
    this._applyCurrentBgmVolume();
  }

  _restoreBgmVolume() {
    this.isDucked = false;
    this._applyCurrentBgmVolume();
  }

  _applyCurrentBgmVolume() {
    const vidA = document.getElementById("videoBufferA");
    const vidB = document.getElementById("videoBufferB");

    if (this.isMutedPreview) {
      this.bgmAudio.volume = 0;
      if (vidA) vidA.muted = true;
      if (vidB) vidB.muted = true;
      return;
    }

    const target = this.isDucked
      ? Math.max(0.05, this.baseBgmVolume * this.duckingRatio)
      : this.baseBgmVolume;
    const clampedVol = Math.min(1.0, Math.max(0, target));

    this.bgmAudio.volume = clampedVol;

    // Nếu bật chế độ dùng âm thanh gốc của Video người thật, tự động điều tiết âm lượng & Auto-Ducking cho thẻ <video> đang hiển thị
    [vidA, vidB].forEach((v) => {
      if (!v) return;
      const isActive = v.classList.contains("active");
      if (this.useVideoNativeAudio && isActive && this.unlocked) {
        v.muted = false;
        v.volume = clampedVol;
      } else {
        v.muted = true;
      }
    });
  }

  playStageSfx(sfxType) {
    if (this.isMutedPreview) return;
    try {
      if (!this.ctx) {
        const AudioCtx = window.AudioContext || window.webkitAudioContext;
        if (AudioCtx) this.ctx = new AudioCtx();
      }
      if (!this.ctx || this.ctx.state === "suspended") return;

      const now = this.ctx.currentTime;
      const osc = this.ctx.createOscillator();
      const gain = this.ctx.createGain();
      osc.connect(gain);
      gain.connect(this.ctx.destination);

      if (sfxType === "airhorn") {
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(460, now);
        osc.frequency.exponentialRampToValueAtTime(520, now + 0.35);
        gain.gain.setValueAtTime(0.22, now);
        gain.gain.exponentialRampToValueAtTime(0.01, now + 0.45);
        osc.start(now);
        osc.stop(now + 0.45);
      } else if (sfxType === "vip_siren") {
        osc.type = "sawtooth";
        osc.frequency.setValueAtTime(350, now);
        osc.frequency.linearRampToValueAtTime(880, now + 0.35);
        osc.frequency.linearRampToValueAtTime(420, now + 0.7);
        gain.gain.setValueAtTime(0.26, now);
        gain.gain.exponentialRampToValueAtTime(0.01, now + 0.75);
        osc.start(now);
        osc.stop(now + 0.75);
      } else if (sfxType === "cheer_up") {
        osc.type = "triangle";
        osc.frequency.setValueAtTime(523.25, now);
        osc.frequency.setValueAtTime(659.25, now + 0.1);
        osc.frequency.setValueAtTime(783.99, now + 0.2);
        gain.gain.setValueAtTime(0.2, now);
        gain.gain.exponentialRampToValueAtTime(0.01, now + 0.38);
        osc.start(now);
        osc.stop(now + 0.38);
      } else {
        // pop_heart
        osc.type = "sine";
        osc.frequency.setValueAtTime(587.33, now);
        osc.frequency.exponentialRampToValueAtTime(1174.66, now + 0.18);
        gain.gain.setValueAtTime(0.18, now);
        gain.gain.exponentialRampToValueAtTime(0.01, now + 0.22);
        osc.start(now);
        osc.stop(now + 0.22);
      }
    } catch (e) {
      // Bỏ qua nếu trình duyệt chưa mở khóa AudioContext
    }
  }
}

window.SmartAudioMixer = SmartAudioMixer;
