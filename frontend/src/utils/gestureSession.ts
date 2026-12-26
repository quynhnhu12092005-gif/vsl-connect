type Limits = { minGestureFrames: number; maxGestureFrames: number; dropHandFrames: number };

// One instance per camera. A sustained release separates intentional repetitions.
export class GestureSession {
  private frames: number[][] = [];
  private observed = 0;
  private missing = 0;
  private segment = 0;
  private last?: { segment: number; label: string };
  private limits: Limits;

  constructor(limits: Limits) { this.limits = limits; }
  get length() { return this.frames.length; }

  reset() {
    this.frames = [];
    this.observed = this.missing = 0;
    this.segment++;
    this.last = undefined;
  }

  accept(segment: number, label: string) {
    if (label === '-1') {
      this.last = undefined;
      return false;
    }
    if (this.last?.segment === segment && this.last.label === label) return false;
    this.last = { segment, label };
    return true;
  }

  push(frame: number[], busy: boolean) {
    const { minGestureFrames, maxGestureFrames, dropHandFrames } = this.limits;
    const segment = this.segment;
    if (!frame.some(value => value !== 0)) {
      if (++this.missing !== dropHandFrames) return;
      this.segment++;
    } else {
      const gap = this.missing;
      this.missing = 0;
      if (busy) return;
      // Only interior gaps are observations. Trailing silence closes the segment.
      if (this.frames.length) {
        for (let i = 0; i < gap; i++) this.frames.push(Array(frame.length).fill(0));
      }
      this.frames.push(frame);
      this.observed++;
      if (this.frames.length < maxGestureFrames) return;
    }
    const frames = this.frames;
    const ready = this.observed >= minGestureFrames;
    this.frames = [];
    this.observed = 0;
    if (ready && !busy) return { frames, segment };
  }
}
