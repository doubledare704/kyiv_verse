import type { RenderFrameSnapshot } from '../render/types';

const TIER_LABELS: Readonly<Record<1 | 2 | 3 | 4, string>> = {
  1: '×1',
  2: '×2',
  3: '×3',
  4: '×5',
};

/**
 * Left-side multi-tier sprint indicator showing the active speed multiplier,
 * charge bar toward the next tier, and live ground speed in km/h.
 */
export class SpeedHud {
  private readonly root: HTMLElement | null;
  private readonly tierEl: HTMLElement | null;
  private readonly speedEl: HTMLElement | null;
  private readonly fillEl: HTMLElement | null;

  private lastTier: 1 | 2 | 3 | 4 = 1;
  private lastKmh = -1;
  private lastPct = -1;
  private lastVisible = false;

  constructor(root: HTMLElement | null) {
    this.root = root;
    this.tierEl = root?.querySelector('.sprint-tier') ?? null;
    this.speedEl = root?.querySelector('.sprint-speed') ?? null;
    this.fillEl = root?.querySelector('.sprint-fill') ?? null;
  }

  update(snapshot: RenderFrameSnapshot): void {
    if (!this.root) return;

    const mult = snapshot.sprintMultiplier ?? 1;
    const tier = snapshot.sprintTier ?? 1;
    const charge = snapshot.sprintCharge ?? 0;
    const planarSpeed = Math.hypot(snapshot.playerVelocity.x, snapshot.playerVelocity.z);
    const kmh = Math.round(planarSpeed * 3.6);
    const visible = mult > 1.01 || charge > 0.02;

    if (visible !== this.lastVisible) {
      this.lastVisible = visible;
      this.root.classList.toggle('visible', visible);
    }
    if (!visible) return;

    if (tier !== this.lastTier) {
      this.lastTier = tier;
      if (this.tierEl) {
        this.tierEl.textContent = TIER_LABELS[tier];
      }
      this.root.dataset['tier'] = String(tier);
    }

    if (kmh !== this.lastKmh) {
      this.lastKmh = kmh;
      if (this.speedEl) {
        this.speedEl.textContent = `${kmh} km/h`;
      }
    }

    const pct = Math.round(Math.max(0, Math.min(1, charge)) * 100);
    if (pct !== this.lastPct) {
      this.lastPct = pct;
      if (this.fillEl) {
        this.fillEl.style.width = `${pct}%`;
      }
    }
  }
}
