"""The frames of an impostor drawn by the graphics card: the same sums as ``impostor._Frames.draw``, in shaders.

Optional. It needs the ``wgpu`` package (WebGPU for Python: Direct3D 12, Vulkan or Metal, no window) and a real card;
without either, or when anything fails, the numpy rasteriser draws and ``on_give_up`` is told why. Cards round
differently, so pixels on an edge may differ from the numpy picture and from one card to another: ``TREEGEN_GPU=0`` gives
the same bytes on every computer.
"""

from __future__ import annotations

import os
import threading

import numpy as np

chosen = True  # what the preferences of the app say; ``TREEGEN_GPU`` (0 or 1) wins
on_give_up = None  # called as (kind, reason) when the card was wanted and could not draw; kind: "missing" or "failed"
_lock = threading.Lock()
_failed = ""  # why the last drawing gave up
_found: list | None = None  # [device, name of the card] once looked for; [None, why not] when there is none

SHADER = """
struct Frame { right: vec4f, up: vec4f, dir: vec4f };   // right.w = radius, up.w = depth radius
struct Material { factor: vec4f, cutoff: f32, channel: u32, flags: u32, pad: u32 };
@group(0) @binding(0) var<uniform> frame: Frame;
@group(1) @binding(0) var<uniform> mat: Material;
@group(1) @binding(1) var base_tex: texture_2d<f32>;
@group(1) @binding(2) var alpha_tex: texture_2d<f32>;
@group(1) @binding(3) var normal_tex: texture_2d<f32>;

struct Corner {
  @builtin(position) at: vec4f,
  @location(0) normal: vec3f,
  @location(1) tangent: vec3f,
  @location(2) uv: vec2f,
  @location(3) @interpolate(flat, first) side: f32,
};

@vertex fn corner(@location(0) p: vec3f, @location(1) n: vec3f, @location(2) t: vec4f, @location(3) uv: vec2f) -> Corner {
  var o: Corner;
  let r = frame.right.w;
  let dr = frame.up.w;
  o.at = vec4f(dot(p, frame.right.xyz) / r, dot(p, frame.up.xyz) / r, (dr - dot(p, frame.dir.xyz)) / (2.0 * dr), 1.0);
  o.normal = n; o.tangent = t.xyz; o.uv = uv; o.side = sign(t.w);
  return o;
}

fn has(bit: u32) -> bool { return (mat.flags & bit) != 0u; }

fn texel(tex: texture_2d<f32>, uv: vec2f, repeats: bool) -> vec4f {
  let size = vec2f(textureDimensions(tex));
  let q = select(uv, uv - floor(uv), repeats);
  return textureLoad(tex, vec2i(clamp(trunc(q * size), vec2f(0.0), size - 1.0)), 0);
}

fn unit(v: vec3f) -> vec3f { return v / max(length(v), 1e-9); }

struct Pixel { @location(0) color: vec4f, @location(1) normal: vec4f };

@fragment fn pixel(i: Corner) -> Pixel {
  if (has(2u) && texel(alpha_tex, i.uv, has(16u))[mat.channel] < mat.cutoff) { discard; }
  var rgb = mat.factor.rgb;
  if (has(1u)) {
    let c = texel(base_tex, i.uv, has(16u)).rgb;
    rgb *= select(pow((c + 0.055) / 1.055, vec3f(2.4)), c / 12.92, c <= vec3f(0.04045));
  }
  var n = unit(i.normal);
  if (has(4u)) {
    let t = unit(i.tangent - n * dot(i.tangent, n));
    let b = cross(n, t) * i.side;
    var m = texel(normal_tex, i.uv, has(16u)).rgb * 2.0 - 1.0;
    if (has(8u)) { m.y = -m.y; }
    n = unit(t * m.x + b * m.y + n * m.z);
  }
  if (dot(n, frame.dir.xyz) < 0.0) { n = -n; }
  return Pixel(vec4f(rgb, 1.0), vec4f(n, i.at.z));
}
"""

# what ``impostor`` does to a drawn frame: average the samples of a texel, spread the outline outwards (jump flooding,
# Rong & Tan 2006) and write bytes
FINISH = """
struct Job { px: i32, small: i32, down: i32, step: i32 };
struct Cell { color: vec4f, normal: vec4f };           // color.a = coverage, normal.w = depth
@group(0) @binding(0) var<uniform> job: Job;
@group(0) @binding(1) var color_tex: texture_2d<f32>;
@group(0) @binding(2) var normal_tex: texture_2d<f32>;
@group(0) @binding(3) var<storage, read_write> cells: array<Cell>;
@group(0) @binding(4) var<storage, read_write> old: array<i32>;   // nearest solid texel, y * px + x, or -1
@group(0) @binding(5) var<storage, read_write> now: array<i32>;
@group(0) @binding(6) var<storage, read_write> sums: array<Cell>; // one per row, then the average of the frame
@group(0) @binding(7) var<storage, read_write> bytes: array<u32>; // the colour picture, then the normal one

@compute @workgroup_size(8, 8) fn gather(@builtin(global_invocation_id) id: vec3u) {
  let p = vec2i(id.xy);
  if (p.x >= job.px || p.y >= job.px) { return; }
  var c = vec4f(0.0); var n = vec3f(0.0); var z = 2.0;
  for (var k = 0; k < SAMPLES * SAMPLES; k++) {
    let q = p * SAMPLES + vec2i(k % SAMPLES, k / SAMPLES);
    let a = textureLoad(color_tex, q, 0);
    if (a.a > 0.5) {
      let b = textureLoad(normal_tex, q, 0);
      c += vec4f(a.rgb, 1.0); n += b.xyz; z = min(z, b.w);
    }
  }
  let at = p.y * job.px + p.x;
  cells[at] = Cell(vec4f(c.rgb / max(c.a, 1.0), c.a / f32(SAMPLES * SAMPLES)),
                   vec4f(n / max(length(n), 1e-9), select(z, 1.0, z > 1.5)));
  old[at] = select(-1, at, c.a > 0.0);
}

@compute @workgroup_size(16) fn add_row(@builtin(global_invocation_id) id: vec3u) {
  let y = i32(id.x);
  if (y >= job.px) { return; }
  var s = Cell(vec4f(0.0), vec4f(0.0));
  for (var x = 0; x < job.px; x++) {
    let c = cells[y * job.px + x];
    if (c.color.a > 0.0) { s.color += vec4f(c.color.rgb, 1.0); s.normal += c.normal; }
  }
  sums[y] = s;
}

@compute @workgroup_size(1) fn add_all() {
  var s = Cell(vec4f(0.0), vec4f(0.0));
  for (var y = 0; y < job.px; y++) { s.color += sums[y].color; s.normal += sums[y].normal; }
  let n = max(s.color.a, 1.0);
  sums[job.px] = Cell(vec4f(s.color.rgb / n, 0.0), s.normal / n);
}

@compute @workgroup_size(8, 8) fn flood(@builtin(global_invocation_id) id: vec3u) {
  let p = vec2i(id.xy);
  if (p.x >= job.px || p.y >= job.px) { return; }
  let at = p.y * job.px + p.x;
  var best = old[at];
  var near = 1 << 30u;
  if (best >= 0) { let d = vec2i(best % job.px, best / job.px) - p; near = d.x * d.x + d.y * d.y; }
  for (var k = 0; k < 9; k++) {
    let q = p + (vec2i(k % 3, k / 3) - 1) * job.step;
    if (any(q < vec2i(0)) || any(q >= vec2i(job.px))) { continue; }
    let s = old[q.y * job.px + q.x];
    if (s < 0) { continue; }
    let d = vec2i(s % job.px, s / job.px) - p;
    let far = d.x * d.x + d.y * d.y;
    if (far < near) { near = far; best = s; }
  }
  now[at] = best;
}

fn filled(at: i32) -> Cell {
  let s = old[at];
  if (s >= 0) { return cells[s]; }
  return sums[job.px];
}

fn pack(v: vec4f) -> u32 {
  let b = vec4u(round(clamp(v, vec4f(0.0), vec4f(1.0)) * 255.0));
  return b.x | b.y << 8u | b.z << 16u | b.w << 24u;
}

@compute @workgroup_size(8, 8) fn write_color(@builtin(global_invocation_id) id: vec3u) {
  let p = vec2i(id.xy);
  if (p.x >= job.px || p.y >= job.px) { return; }
  let at = p.y * job.px + p.x;
  let c = clamp(filled(at).color.rgb, vec3f(0.0), vec3f(1.0));
  bytes[at] = pack(vec4f(select(1.055 * pow(c, vec3f(1.0 / 2.4)) - 0.055, 12.92 * c, c <= vec3f(0.0031308)),
                         cells[at].color.a));
}

@compute @workgroup_size(8, 8) fn write_normal(@builtin(global_invocation_id) id: vec3u) {
  let p = vec2i(id.xy);
  if (p.x >= job.small || p.y >= job.small) { return; }
  var v = vec4f(0.0);
  for (var k = 0; k < job.down * job.down; k++) {
    let q = p * job.down + vec2i(k % job.down, k / job.down);
    v += filled(q.y * job.px + q.x).normal;
  }
  v /= f32(job.down * job.down);
  if (job.down > 1) { v = vec4f(v.xyz / max(length(v.xyz), 1e-9), v.w); }
  bytes[job.px * job.px + p.y * job.small + p.x] = pack(vec4f(v.xyz * 0.5 + 0.5, v.w));
}
"""
REACH = (32, 16, 8, 4, 2, 1)  # the jumps of ``impostor.nearest_seed``; an even number, so the last lands in ``old``


def _look() -> list:
    try:
        import wgpu
    except Exception:  # not installed, or its library does not load on this system
        return [None, "the wgpu package is not installed"]
    try:
        card = wgpu.gpu.request_adapter_sync(power_preference="high-performance")
        if card is None or card.info["adapter_type"] == "CPU":
            return [None, "no graphics card was found"]
        most = card.limits["max-texture-dimension-2d"]
        return [card.request_device_sync(required_limits={"max-texture-dimension-2d": most}), card.info["device"]]
    except Exception as ex:
        return [None, f"the graphics card did not answer: {ex}"]


def find() -> tuple:
    """(device or None, name of the card or the reason there is none). Looked for once per run."""
    global _found
    with _lock:
        if _found is None:
            _found = _look()
        return tuple(_found)


def wanted() -> bool:
    env = os.environ.get("TREEGEN_GPU", "").strip()
    return env != "0" if env else chosen


def _rgba(img: np.ndarray) -> np.ndarray:
    """Four channels, as cards want: grey goes to red, green and blue."""
    c = img.shape[2]
    if c == 4:
        return img
    one = 255 if img.dtype == np.uint8 else 1
    alpha = img[..., 1:2] if c == 2 else np.full_like(img[..., :1], one)
    return np.concatenate([img[..., :3] if c == 3 else np.repeat(img[..., :1], 3, 2), alpha], 2)


def _picture_index(pm) -> int:
    """Which of the four channels ``_rgba`` makes holds the cut-out: ``impostor._channel`` in other words."""
    c = pm.alpha.img.shape[2]
    k = {"g": 1, "b": 2, "a": 3}.get(pm.alpha_channel, 3 if pm.alpha_channel == "rgba" and c in (2, 4) else 0)
    return (3 if k else 0) if c == 2 else min(k, c - 1)


class _Drawer:
    """The meshes of one bake on the card."""

    def __init__(self, dev, meshes: list, centre: np.ndarray, px: int, down: int, samples: int):
        import wgpu

        self.device, self.px, self.small = dev, px, px // down
        size = px * samples
        U, T, S = wgpu.BufferUsage, wgpu.TextureUsage, wgpu.ShaderStage
        self.camera = dev.create_buffer(size=48, usage=U.UNIFORM | U.COPY_DST)
        code = dev.create_shader_module(code=SHADER)
        layouts = [
            dev.create_bind_group_layout(entries=[
                {"binding": 0, "visibility": S.VERTEX | S.FRAGMENT, "buffer": {}}]),
            dev.create_bind_group_layout(entries=[
                {"binding": 0, "visibility": S.FRAGMENT, "buffer": {}},
                *({"binding": k, "visibility": S.FRAGMENT, "texture": {"sample_type": "unfilterable-float"}}
                  for k in (1, 2, 3))])]
        self.pipeline = dev.create_render_pipeline(
            layout=dev.create_pipeline_layout(bind_group_layouts=layouts),
            vertex={"module": code, "entry_point": "corner", "buffers": [{"array_stride": 48, "attributes": [
                {"shader_location": k, "offset": o, "format": f} for k, (o, f) in enumerate(
                    [(0, "float32x3"), (12, "float32x3"), (24, "float32x4"), (40, "float32x2")])]}]},
            fragment={"module": code, "entry_point": "pixel",
                      "targets": [{"format": "rgba16float"}, {"format": "rgba32float"}]},
            primitive={"topology": "triangle-list", "cull_mode": "none"},
            depth_stencil={"format": "depth32float", "depth_write_enabled": True, "depth_compare": "less"})
        self.camera_group = dev.create_bind_group(layout=layouts[0], entries=[
            {"binding": 0, "resource": {"buffer": self.camera}}])
        self.color, self.normal, self.depth = (
            dev.create_texture(size=(size, size, 1), format=f, usage=T.RENDER_ATTACHMENT | T.TEXTURE_BINDING).create_view()
            for f in ("rgba16float", "rgba32float", "depth32float"))
        self.meshes = []
        images: dict = {}
        for pm in meshes:
            if pm.mesh.triangle_count:
                self.meshes.append(self._upload(pm, centre, layouts[1], images, U, T))
        self._prepare_finish(size, down, samples, U, S)

    def _upload(self, pm, centre, layout, images: dict, U, T) -> tuple:
        dev, m = self.device, pm.mesh

        def picture(tex):
            img = np.zeros((1, 1, 4), np.uint8) if tex is None else tex.img
            if id(img) not in images:
                data = np.ascontiguousarray(_rgba(img) if img.dtype == np.uint8 else _rgba(img).astype(np.float32))
                h, w = data.shape[:2]
                made = dev.create_texture(size=(w, h, 1), usage=T.TEXTURE_BINDING | T.COPY_DST,
                                          format="rgba8unorm" if data.dtype == np.uint8 else "rgba32float")
                dev.queue.write_texture({"texture": made}, data, {"bytes_per_row": data.strides[0]}, (w, h, 1))
                images[id(img)] = made.create_view(), img  # keeping the image keeps its id its own
            return images[id(img)][0]

        corners = np.concatenate([m.positions.astype(np.float64) - centre, m.normals, m.tangents, m.uv0], 1)
        masked = pm.masked and pm.alpha is not None
        repeats = any(t is not None and t.repeat for t in (pm.base, pm.alpha, pm.normal))
        about = np.zeros(8, np.float32)
        about[:3], about[4] = pm.factor[:3], pm.cutoff
        about.view(np.uint32)[5:7] = (_picture_index(pm) if masked else 0,
                                      (pm.base is not None) + 2 * masked + 4 * (pm.normal is not None)
                                      + 8 * bool(pm.normal_flip_g) + 16 * repeats)
        group = dev.create_bind_group(layout=layout, entries=[
            {"binding": 0, "resource": {"buffer": dev.create_buffer_with_data(data=about, usage=U.UNIFORM)}},
            *({"binding": k, "resource": picture(t)}
              for k, t in ((1, pm.base), (2, pm.alpha if masked else None), (3, pm.normal)))])
        index = np.ascontiguousarray(m.indices, np.uint32).reshape(-1)
        return (dev.create_buffer_with_data(data=np.ascontiguousarray(corners, np.float32), usage=U.VERTEX),
                dev.create_buffer_with_data(data=index, usage=U.INDEX), len(index), group)

    def _prepare_finish(self, size: int, down: int, samples: int, U, S) -> None:
        dev, px = self.device, self.px
        code = dev.create_shader_module(code=FINISH.replace("SAMPLES", str(samples)))
        layout = dev.create_bind_group_layout(entries=[
            {"binding": 0, "visibility": S.COMPUTE, "buffer": {}},
            *({"binding": k, "visibility": S.COMPUTE, "texture": {"sample_type": "unfilterable-float"}} for k in (1, 2)),
            *({"binding": k, "visibility": S.COMPUTE, "buffer": {"type": "storage"}} for k in (3, 4, 5, 6, 7))])
        whole = dev.create_pipeline_layout(bind_group_layouts=[layout])
        self.out_bytes = 4 * (px * px + self.small * self.small)
        cells, one, two, sums = (dev.create_buffer(size=n, usage=U.STORAGE)
                                 for n in (32 * px * px, 4 * px * px, 4 * px * px, 32 * (px + 1)))
        self.out = dev.create_buffer(size=self.out_bytes, usage=U.STORAGE | U.COPY_SRC)
        self.back = dev.create_buffer(size=self.out_bytes, usage=U.COPY_DST | U.MAP_READ)

        def group(step: int, old, now):
            job = dev.create_buffer_with_data(data=np.array([px, self.small, down, step], np.int32), usage=U.UNIFORM)
            return dev.create_bind_group(layout=layout, entries=[
                {"binding": 0, "resource": {"buffer": job}}, {"binding": 1, "resource": self.color},
                {"binding": 2, "resource": self.normal},
                *({"binding": k, "resource": {"buffer": b}}
                  for k, b in ((3, cells), (4, old), (5, now), (6, sums), (7, self.out)))])

        run = {n: dev.create_compute_pipeline(layout=whole, compute={"module": code, "entry_point": n})
               for n in ("gather", "add_row", "add_all", "flood", "write_color", "write_normal")}
        tiles, plain = -(-px // 8), group(0, one, two)
        self.steps = [(run["gather"], plain, (tiles, tiles)), (run["add_row"], plain, (-(-px // 16),)),
                      (run["add_all"], plain, (1,)),
                      *((run["flood"], group(r, *((two, one) if k % 2 else (one, two))), (tiles, tiles))
                        for k, r in enumerate(REACH)),
                      (run["write_color"], plain, (tiles, tiles)), (run["write_normal"], plain, (tiles, tiles))]

    def draw(self, right, up, d, radius: float) -> tuple:
        """Base colour with coverage, and normal with depth, as bytes."""
        dev, px, small = self.device, self.px, self.small
        dev.queue.write_buffer(self.camera, 0, np.array([*right, radius, *up, radius, *d, 0], np.float32))
        enc = dev.create_command_encoder()
        rp = enc.begin_render_pass(
            color_attachments=[{"view": v, "clear_value": (0, 0, 0, 0), "load_op": "clear", "store_op": "store"}
                               for v in (self.color, self.normal)],
            depth_stencil_attachment={"view": self.depth, "depth_clear_value": 1.0, "depth_load_op": "clear",
                                      "depth_store_op": "discard"})
        rp.set_pipeline(self.pipeline)
        rp.set_bind_group(0, self.camera_group)
        for corners, index, count, group in self.meshes:
            rp.set_bind_group(1, group)
            rp.set_vertex_buffer(0, corners)
            rp.set_index_buffer(index, "uint32")
            rp.draw_indexed(count)
        rp.end()
        cp = enc.begin_compute_pass()
        for pipeline, group, groups in self.steps:
            cp.set_pipeline(pipeline)
            cp.set_bind_group(0, group)
            cp.dispatch_workgroups(*groups)
        cp.end()
        enc.copy_buffer_to_buffer(self.out, 0, self.back, 0, self.out_bytes)
        dev.queue.submit([enc.finish()])
        self.back.map_sync("READ")
        data = np.frombuffer(self.back.read_mapped(), np.uint8).copy()
        self.back.unmap()
        return data[:4 * px * px].reshape(px, px, 4), data[4 * px * px:].reshape(small, small, 4)


def _give_up(kind: str, reason: str) -> None:
    if on_give_up is not None and not os.environ.get("TREEGEN_GPU", "").strip():
        on_give_up(kind, reason)


def draw(job, count: int) -> list | None:
    """The frames of an ``impostor._Frames``, as ``frames.draw`` gives them; None when the card cannot draw them."""
    global _found, _failed
    from . import impostor as im

    dev, name = find()
    if dev is None:
        _give_up("missing", name)
        return None
    out, failed = [], None
    with _lock:
        try:
            card = _Drawer(dev, job.meshes, job.centre, job.px, job.down, im.SUPERSAMPLE)
            for k in range(count):
                d = im.grid_direction(k % job.grid, k // job.grid, job.grid, job.layout)
                color, normal = card.draw(*im.frame_axes(d), d, job.radius)
                out.append((color, normal, im.strip_bounds(color[..., 3] / 255)))
        except Exception as ex:  # no memory left, a picture too large, a driver that went away
            _found = None  # looked for again next time
            _failed = failed = str(ex) or type(ex).__name__
    if failed is not None:  # told outside the lock: the listener may ask for the card again
        _give_up("failed", failed)
        return None
    return out
