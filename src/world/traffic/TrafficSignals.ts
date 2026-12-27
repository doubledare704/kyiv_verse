export type SignalState = 'green' | 'yellow' | 'red';

const CYCLE_SEC = 48;
const HALF_CYCLE = 24;
const GREEN_SEC = 20;
const YELLOW_SEC = 3;

/**
 * Deterministic global intersection signal controller (48 s cycle: 20 s green,
 * 3 s yellow, 1 s all-red per NS/EW phase), offset deterministically by intersection hash.
 */
export function getSignalState(
  simTime: number,
  phaseGroup: number,
  nodeHash: number,
): SignalState {
  const offset = (nodeHash & 0xff) * (CYCLE_SEC / 256);
  const t = ((simTime + offset) % CYCLE_SEC + CYCLE_SEC) % CYCLE_SEC;
  const phaseStart = phaseGroup === 0 ? 0 : HALF_CYCLE;
  const local = ((t - phaseStart) % CYCLE_SEC + CYCLE_SEC) % CYCLE_SEC;

  if (local < GREEN_SEC) return 'green';
  if (local < GREEN_SEC + YELLOW_SEC) return 'yellow';
  return 'red';
}
