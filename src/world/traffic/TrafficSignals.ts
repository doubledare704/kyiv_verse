import { FLAG_PHASE_EW, type LaneRef } from './RoadGraph.ts';

export function junctionKey({ tile, laneIdx }: LaneRef): number {
  // KRGD v1 hashes "node:0" and "node:1" separately for routing. The CRC32
  // difference for that last byte is constant. Both lanes share node:0 timing.
  return tile.endHash[laneIdx]! ^ (tile.laneIndex[laneIdx] === 1 ? 0x77073096 : 0);
}

export function laneSignal(time: number, ref: LaneRef, crossing = false): SignalState {
  const { tile, laneIdx } = ref;
  const hash = junctionKey(ref);
  const ew = (tile.flags[laneIdx]! & FLAG_PHASE_EW) !== 0;
  if (crossing) {
    const t = cycleTime(time, hash);
    return t >= 48 && t < 56 ? 'green' : 'red';
  }
  return getSignalState(time, ew ? 1 : 0, hash);
}

export type SignalState = 'green' | 'yellow' | 'red';

const CYCLE_SEC = 60;
const HALF_CYCLE = 24;
const GREEN_SEC = 20;
const YELLOW_SEC = 3;

function cycleTime(time: number, hash: number): number {
  const offset = (hash & 0xff) * (CYCLE_SEC / 256);
  return ((time + offset) % CYCLE_SEC + CYCLE_SEC) % CYCLE_SEC;
}

// Two vehicle phases followed by exclusive walk and four seconds to clear.
export function getSignalState(
  simTime: number,
  phaseGroup: number,
  nodeHash: number,
): SignalState {
  const t = cycleTime(simTime, nodeHash);
  const phaseStart = phaseGroup === 0 ? 0 : HALF_CYCLE;
  const local = ((t - phaseStart) % CYCLE_SEC + CYCLE_SEC) % CYCLE_SEC;

  if (local < GREEN_SEC) return 'green';
  if (local < GREEN_SEC + YELLOW_SEC) return 'yellow';
  return 'red';
}

// The audit and KPRP use the same centimetre-rounded pole coordinates.
export type PoleStatus = 'cycleway' | 'service' | 'construction' | 'no public incoming lane' | 'pending';

export function poleAudit(csv: string): (x: number, z: number) => PoleStatus {
  const findings = new Map<string, PoleStatus>();
  const key = (x: number, z: number) => Math.round(x * 100) + ',' + Math.round(z * 100);
  for (const row of csv.split('\n')) {
    const [, x, z, , finding] = row.split(',');
    if (finding === 'cycleway' || finding === 'service' || finding === 'construction' ||
        finding === 'no public incoming lane') findings.set(key(Number(x), Number(z)), finding);
  }
  return (x, z) => findings.get(key(x, z)) ?? 'pending';
}

/** Mapped point of a light that stands beside the road, from tools/kyiv/environment/roadside.py. Other lights keep theirs. */
export function mappedPoles(csv: string): (x: number, z: number) => readonly [number, number] {
  const key = (x: number, z: number) => Math.round(x * 100) + ',' + Math.round(z * 100);
  const points = new Map<string, readonly [number, number]>();
  for (const row of csv.trim().split('\n').slice(1)) {
    const [x, z, mappedX, mappedZ] = row.split(',').map(Number);
    points.set(key(x!, z!), [mappedX!, mappedZ!]);
  }
  return (x, z) => points.get(key(x, z)) ?? [x, z];
}

export function cautionLens(status: PoleStatus, time: number): number {
  if (status === 'pending' || status === 'construction') return -1;
  return time % 1 < 0.5 ? 2 : -1;
}
