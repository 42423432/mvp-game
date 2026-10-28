// Shared preferences panel: the title screen and the pause overlay show exactly this.
import { DEFAULTS } from "../settings.js";

export const SettingsPanel = {
  props: ["store"],
  computed: {
    settings() {
      return this.store.state.settings;
    },
    volumePercent() {
      return Math.round(this.settings.volume * 100);
    },
  },
  methods: {
    update(patch) {
      this.store.updateSettings(patch);
    },
    onVolume(event) {
      this.update({ volume: Number(event.target.value) / 100 });
    },
    toggleMute() {
      this.update({ muted: !this.settings.muted });
    },
    toggleMotion() {
      this.update({ reducedMotion: !this.settings.reducedMotion });
    },
    reset() {
      this.update({ ...DEFAULTS });
    },
  },
  template: `
  <div class="settings">
    <label class="settings-row">
      <span class="settings-label">音量</span>
      <input class="settings-range" type="range" min="0" max="100" step="1"
             :value="volumePercent" :disabled="settings.muted" @input="onVolume">
      <span class="settings-value num">{{ settings.muted ? "静音" : volumePercent + "%" }}</span>
    </label>

    <div class="settings-row">
      <span class="settings-label">静音</span>
      <button class="switch" type="button" :class="{ on: settings.muted }"
              :aria-pressed="settings.muted" @click="toggleMute">
        {{ settings.muted ? "开" : "关" }}
      </button>
      <span></span>
    </div>

    <div class="settings-row">
      <span class="settings-label">减少动效</span>
      <button class="switch" type="button" :class="{ on: settings.reducedMotion }"
              :aria-pressed="settings.reducedMotion" @click="toggleMotion">
        {{ settings.reducedMotion ? "开" : "关" }}
      </button>
      <span></span>
    </div>

    <div class="settings-row">
      <span class="settings-label"></span>
      <button class="ghost-btn" type="button" @click="reset">恢复默认</button>
      <span></span>
    </div>

    <p class="settings-note">设置保存在本机浏览器里，刷新后仍然生效。</p>
  </div>
  `,
};
