import {
  METRO_DEFAULT_STATION_ID,
  METRO_LINE_BY_ID,
  METRO_LINES,
  METRO_STATIONS_BY_LINE,
  type MetroLineId,
  type MetroStation,
} from '../world/metroStations.ts';

export interface MetroMenuElements {
  prompt: HTMLElement | null;
  overlay: HTMLElement | null;
  fade: HTMLElement | null;
}

const LINE_ORDER: readonly MetroLineId[] = ['red', 'blue', 'green'];

function waitMs(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

/**
 * Proximity-gated 3-column Kyiv Metro fast-travel menu with arrow-key
 * navigation (`←/→` switch line, `↑/↓` move along line, `Enter` teleport,
 * `Esc`/`Tab` close) and a full-screen fade-out / hold / fade-in overlay.
 */
export class MetroMenu {
  private readonly promptEl: HTMLElement | null;
  private readonly overlayEl: HTMLElement | null;
  private readonly fadeEl: HTMLElement | null;
  private readonly fadeBadgeEl: HTMLElement | null;
  private readonly fadeTitleEl: HTMLElement | null;
  private readonly onSelect: (station: MetroStation) => void;

  private readonly itemButtons: Record<MetroLineId, HTMLButtonElement[]> = {
    red: [],
    blue: [],
    green: [],
  };

  private openState = false;
  private colIdx = 2; // green (Золоті ворота)
  private rowIdx = 0;
  private currentPromptStation: MetroStation | null = null;

  constructor(elements: MetroMenuElements, onSelect: (station: MetroStation) => void) {
    this.promptEl = elements.prompt;
    this.overlayEl = elements.overlay;
    this.fadeEl = elements.fade;
    this.fadeBadgeEl = elements.fade?.querySelector('.fade-line-badge') ?? null;
    this.fadeTitleEl = elements.fade?.querySelector('.fade-station-name') ?? null;
    this.onSelect = onSelect;

    this.buildMenuDom();
    this.bindEvents();
  }

  get isOpen(): boolean {
    return this.openState;
  }

  private buildMenuDom(): void {
    if (!this.overlayEl) return;
    this.overlayEl.innerHTML = '';

    const card = document.createElement('div');
    card.className = 'metro-card';
    card.addEventListener('pointerdown', (e) => e.stopPropagation());

    const header = document.createElement('div');
    header.className = 'metro-header';
    const title = document.createElement('strong');
    title.textContent = 'Київський метрополітен';
    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'metro-close';
    closeBtn.textContent = '×';
    closeBtn.setAttribute('aria-label', 'Закрити');
    closeBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      this.close();
    });
    header.append(title, closeBtn);
    card.appendChild(header);

    const grid = document.createElement('div');
    grid.className = 'metro-columns';

    METRO_LINES.forEach((lineMeta, cIdx) => {
      const col = document.createElement('div');
      col.className = 'metro-column';
      col.dataset['line'] = lineMeta.id;

      const colHead = document.createElement('div');
      colHead.className = 'metro-col-header';
      colHead.style.borderColor = lineMeta.color;

      const badge = document.createElement('span');
      badge.className = 'metro-badge';
      badge.style.backgroundColor = lineMeta.color;
      badge.textContent = lineMeta.code;

      const lineName = document.createElement('span');
      lineName.textContent = lineMeta.nameUk;
      colHead.append(badge, lineName);
      col.appendChild(colHead);

      const list = document.createElement('div');
      list.className = 'metro-station-list';

      const stations = METRO_STATIONS_BY_LINE[lineMeta.id];
      stations.forEach((station, rIdx) => {
        const btn = document.createElement('button');
        btn.type = 'button';
        btn.className = 'metro-station-btn';
        btn.dataset['stationId'] = station.id;

        const dot = document.createElement('span');
        dot.className = 'metro-dot';
        dot.style.backgroundColor = lineMeta.color;

        const label = document.createElement('span');
        label.textContent = station.nameUk;

        btn.append(dot, label);
        btn.addEventListener('mouseenter', () => {
          if (!this.openState) return;
          this.colIdx = cIdx;
          this.rowIdx = rIdx;
          this.updateSelectionVisuals(false);
        });
        btn.addEventListener('click', (e) => {
          e.stopPropagation();
          this.onSelect(station);
        });
        list.appendChild(btn);
        this.itemButtons[lineMeta.id].push(btn);
      });

      col.appendChild(list);
      grid.appendChild(col);
    });

    card.appendChild(grid);

    const footer = document.createElement('div');
    footer.className = 'metro-footer';
    footer.innerHTML =
      '<kbd>←</kbd><kbd>→</kbd> лінія · <kbd>↑</kbd><kbd>↓</kbd> станція · <kbd>Enter</kbd> телепорт · <kbd>Esc</kbd> закрити';
    card.appendChild(footer);

    this.overlayEl.appendChild(card);
    this.overlayEl.addEventListener('click', (e) => {
      if (e.target === this.overlayEl) {
        this.close();
      }
    });

    if (this.promptEl) {
      this.promptEl.addEventListener('pointerdown', (e) => e.stopPropagation());
      this.promptEl.addEventListener('click', (e) => {
        e.stopPropagation();
        if (this.currentPromptStation) {
          this.open(this.currentPromptStation);
        }
      });
    }
  }

  private bindEvents(): void {
    window.addEventListener('keydown', this.handleKeyDown, true);
  }

  private readonly handleKeyDown = (e: KeyboardEvent): void => {
    if (!this.openState) return;

    if (e.code === 'ArrowLeft') {
      e.preventDefault();
      e.stopPropagation();
      this.colIdx = (this.colIdx + LINE_ORDER.length - 1) % LINE_ORDER.length;
      const lineLen = this.getActiveStations().length;
      this.rowIdx = Math.min(this.rowIdx, lineLen - 1);
      this.updateSelectionVisuals(true);
    } else if (e.code === 'ArrowRight') {
      e.preventDefault();
      e.stopPropagation();
      this.colIdx = (this.colIdx + 1) % LINE_ORDER.length;
      const lineLen = this.getActiveStations().length;
      this.rowIdx = Math.min(this.rowIdx, lineLen - 1);
      this.updateSelectionVisuals(true);
    } else if (e.code === 'ArrowUp') {
      e.preventDefault();
      e.stopPropagation();
      const lineLen = this.getActiveStations().length;
      this.rowIdx = (this.rowIdx + lineLen - 1) % lineLen;
      this.updateSelectionVisuals(true);
    } else if (e.code === 'ArrowDown') {
      e.preventDefault();
      e.stopPropagation();
      const lineLen = this.getActiveStations().length;
      this.rowIdx = (this.rowIdx + 1) % lineLen;
      this.updateSelectionVisuals(true);
    } else if (e.code === 'Enter' || e.code === 'NumpadEnter') {
      e.preventDefault();
      e.stopPropagation();
      const station = this.getActiveStations()[this.rowIdx];
      if (station) {
        this.onSelect(station);
      }
    } else if (e.code === 'Escape' || e.code === 'KeyT') {
      e.preventDefault();
      e.stopPropagation();
      this.close();
    } else {
      // Prevent gameplay hotkeys (M, C, R, N, V, G, WASD, Space) while menu is open
      e.stopPropagation();
    }
  };

  private getActiveLineId(): MetroLineId {
    return LINE_ORDER[this.colIdx] ?? 'green';
  }

  private getActiveStations(): readonly MetroStation[] {
    return METRO_STATIONS_BY_LINE[this.getActiveLineId()];
  }

  private updateSelectionVisuals(scrollIntoView: boolean): void {
    const activeLine = this.getActiveLineId();
    for (const lineId of LINE_ORDER) {
      const buttons = this.itemButtons[lineId];
      for (let i = 0; i < buttons.length; i++) {
        const btn = buttons[i]!;
        const selected = lineId === activeLine && i === this.rowIdx;
        btn.classList.toggle('selected', selected);
        if (selected && scrollIntoView) {
          btn.scrollIntoView({ block: 'nearest' });
        }
      }
    }
  }

  setNearbyStation(station: MetroStation | null): void {
    if (this.currentPromptStation === station) return;
    this.currentPromptStation = station;
    if (!this.promptEl) return;

    if (!station || this.openState) {
      this.promptEl.classList.remove('visible');
      return;
    }

    const line = METRO_LINE_BY_ID[station.line];
    this.promptEl.innerHTML =
      `<span class="metro-badge" style="background:${line.color}">M</span>` +
      `<strong>${station.nameUk}</strong>` +
      `<span class="metro-prompt-hint"><kbd>T</kbd> Метро</span>`;
    this.promptEl.classList.add('visible');
  }

  open(initialStation?: MetroStation | null): void {
    const target = initialStation ?? this.currentPromptStation;
    const targetId = target?.id ?? METRO_DEFAULT_STATION_ID;

    let found = false;
    for (let c = 0; c < LINE_ORDER.length; c++) {
      const lineId = LINE_ORDER[c]!;
      const stations = METRO_STATIONS_BY_LINE[lineId];
      const idx = stations.findIndex((s) => s.id === targetId);
      if (idx >= 0) {
        this.colIdx = c;
        this.rowIdx = idx;
        found = true;
        break;
      }
    }
    if (!found) {
      this.colIdx = 2;
      this.rowIdx = 3;
    }

    this.openState = true;
    this.promptEl?.classList.remove('visible');
    this.overlayEl?.classList.add('open');
    this.updateSelectionVisuals(true);
  }

  close(): void {
    this.openState = false;
    this.overlayEl?.classList.remove('open');
    if (this.currentPromptStation) {
      this.promptEl?.classList.add('visible');
    }
  }

  async fadeOut(station: MetroStation): Promise<void> {
    if (!this.fadeEl) return;
    const line = METRO_LINE_BY_ID[station.line];
    if (this.fadeBadgeEl) {
      this.fadeBadgeEl.textContent = line.code;
      this.fadeBadgeEl.style.backgroundColor = line.color;
    }
    if (this.fadeTitleEl) {
      this.fadeTitleEl.textContent = station.nameUk;
    }
    this.fadeEl.classList.add('active');
    await waitMs(380);
  }

  async fadeIn(): Promise<void> {
    if (!this.fadeEl) return;
    this.fadeEl.classList.remove('active');
    await waitMs(420);
  }

  dispose(): void {
    window.removeEventListener('keydown', this.handleKeyDown, true);
  }
}
