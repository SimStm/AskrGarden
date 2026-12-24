// Keeps the preview smooth on any graphics card: while the picture moves, its resolution follows the measured GPU
// time; as soon as it rests, the last frame is drawn again at full resolution.

/** GPU time to stay under while moving (ms): half of a 60 Hz frame, so the rest of the editor stays responsive. */
const BUSY_MS = 9;
const FREE_MS = 4.5;
const MIN_SCALE = 0.5;

/** The next resolution scale (0.5..1) for a measured GPU time. The cost of a frame grows with the pixel count. */
export function nextScale(scale: number, gpuMs: number): number {
  if (gpuMs > BUSY_MS) return Math.max(MIN_SCALE, Math.round(scale * Math.max(Math.sqrt((BUSY_MS * 0.8) / gpuMs), 0.6) * 20) / 20);
  // go up only when the larger picture would still fit, so the scale does not swing
  const up = Math.min(1, scale + 0.1);
  if (scale < 1 && gpuMs * (up / scale) ** 2 < BUSY_MS * 0.8 && gpuMs < Math.max(FREE_MS, BUSY_MS * 0.7)) return Math.round(up * 20) / 20;
  return scale;
}

/**
 * Without a GPU timer only the pace of the frames is known. It is capped by the screen, so it can tell that a frame was
 * too slow but not how much room is left: the cost it returns only ever lowers the resolution.
 */
export function costFromPace(intervalMs: number): number {
  return intervalMs > 24 ? Math.max(intervalMs * 0.5, BUSY_MS + 0.1) : (BUSY_MS * 3) / 4;
}

interface TimerExt {
  TIME_ELAPSED_EXT: number;
  GPU_DISJOINT_EXT: number;
}

/** Measures one frame in every few with a GPU timer query, or the pace of the frames where there is no such query. */
export class GpuClock {
  private gl: WebGL2RenderingContext;
  private ext: TimerExt | null;
  private query: WebGLQuery | null = null;
  private open = false;
  private count = 0;
  private recent: number[] = [];
  private last = 0;

  constructor(gl: WebGL2RenderingContext) {
    this.gl = gl;
    this.ext = gl.getExtension("EXT_disjoint_timer_query_webgl2") as TimerExt | null;
  }

  begin(): void {
    if (!this.ext || this.query || this.count++ % 6) return;
    if (this.gl.getQuery(this.ext.TIME_ELAPSED_EXT, this.gl.CURRENT_QUERY)) return; // somebody else is measuring
    this.query = this.gl.createQuery();
    if (!this.query) return;
    this.gl.beginQuery(this.ext.TIME_ELAPSED_EXT, this.query);
    this.open = true;
  }

  end(): void {
    if (!this.ext || !this.open) return;
    this.gl.endQuery(this.ext.TIME_ELAPSED_EXT);
    this.open = false;
  }

  /** The middle of the last five costs in ms, once there are five; null while there is nothing new. */
  read(now: number, moving: boolean): number | null {
    const { gl, ext, query } = this;
    if (!ext) {
      const interval = now - this.last;
      this.last = moving ? now : 0;
      return moving && interval < 2000 ? this.add(costFromPace(interval)) : null;
    }
    if (!query || this.open || !gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) return null;
    const ok = !gl.getParameter(ext.GPU_DISJOINT_EXT);
    const ms = (gl.getQueryParameter(query, gl.QUERY_RESULT) as number) / 1e6;
    gl.deleteQuery(query);
    this.query = null;
    return ok ? this.add(ms) : null;
  }

  private add(ms: number): number | null {
    this.recent.push(ms);
    if (this.recent.length < 5) return null;
    const mid = [...this.recent].sort((a, b) => a - b)[2];
    this.recent = [];
    return mid;
  }

  dispose(): void {
    if (this.query) this.gl.deleteQuery(this.query);
    this.query = null;
  }
}
