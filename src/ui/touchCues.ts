import type { RenderFrameSnapshot } from '../render/types';

export type SwingCue = 'idle' | 'ready' | 'attached' | 'release';
export type JumpCue = 'idle' | 'launch' | 'spent';

export interface TouchCues {
  airborne: boolean;
  swing: SwingCue;
  zipReady: boolean;
  jump: JumpCue;
}

/** Upswing window worth releasing in; mirrors the ramps in `SwingController.launchFromSwing`. */
const RELEASE = { minAngle: 0.15, maxAngle: 1, minAcross: 12, minSpeed: 20, minTension: 0.2 } as const;

/** Writes into `out` so the render loop allocates nothing. */
export function readTouchCues(snap: RenderFrameSnapshot, out: TouchCues): TouchCues {
  const { mode, playerVelocity: v } = snap;
  const airborne = mode === 'air' || mode === 'jump' || mode === 'swing' || mode === 'zip';
  out.airborne = airborne;

  if (mode === 'swing' && snap.webActive) {
    const across = Math.hypot(v.x, v.z);
    const angle = Math.atan2(v.y, across);
    const release =
      snap.webTension > RELEASE.minTension &&
      angle > RELEASE.minAngle &&
      angle < RELEASE.maxAngle &&
      across > RELEASE.minAcross &&
      Math.hypot(across, v.y) > RELEASE.minSpeed;
    out.swing = release ? 'release' : 'attached';
  } else {
    out.swing = airborne && !snap.webActive ? 'ready' : 'idle';
  }

  out.zipReady = (snap.zipTarget ?? null) !== null && !snap.webActive;

  if (snap.zipPointLaunchReady) {
    out.jump = 'launch';
  } else {
    out.jump = airborne && !snap.webActive && snap.airJumpReady === false ? 'spent' : 'idle';
  }
  return out;
}
