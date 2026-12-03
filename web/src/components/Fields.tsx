// One input per parameter kind of the node catalog. Labels and help come from the catalog; values are checked with
// the Zod schemas of validation.ts before they reach the document.
import { DndContext, KeyboardSensor, PointerSensor, closestCenter, useSensor, useSensors, type DragEndEvent } from "@dnd-kit/core";
import { restrictToParentElement, restrictToVerticalAxis } from "@dnd-kit/modifiers";
import { SortableContext, arrayMove, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { FolderOpen, GripVertical, ImageOff, Images, Plus, Search, Settings2, Trash2, Upload, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { hexToLinear, linearToHex } from "../color";
import { domain, t } from "../i18n";
import type { Lang, ParamSpec } from "../types";
import { Modal, Spinner, Toggle, toast } from "../ui";
import { isImage, uploadFile, uploadTexture } from "../upload";
import { listShape } from "../validation";
import CurveEditor from "./CurveEditor";

export interface FieldProps {
  spec: ParamSpec;
  value: unknown;
  lang: Lang;
  project: string | null;
  onChange: (v: unknown) => void;
  /** URL of the node's base colour texture, when it has one (shown under the atlas cells) */
  image?: string;
}

const num = (v: unknown, d = 0) => (typeof v === "number" && isFinite(v) ? v : d);

// ---- numbers ---------------------------------------------------------------------------------------------------

export function NumberInput({
  value,
  spec,
  onChange,
  slider = true,
  prefix,
}: {
  value: number;
  spec: Pick<ParamSpec, "kind" | "min" | "max" | "step">;
  onChange: (v: number) => void;
  slider?: boolean;
  /** a short label inside the box (X, Y, Z, ±); drag it sideways to scrub the value */
  prefix?: string;
}) {
  const isInt = spec.kind === "int";
  const step = spec.step ?? (isInt ? 1 : guessStep(spec.min, spec.max));
  const [text, setText] = useState(String(value));
  const [bad, setBad] = useState(false);
  useEffect(() => {
    setText(String(value));
    setBad(false);
  }, [value]);
  const clamp = (v: number) => {
    if (isInt) v = Math.round(v);
    if (spec.min !== null) v = Math.max(spec.min, v);
    if (spec.max !== null) v = Math.min(spec.max, v);
    return +v.toFixed(6);
  };
  const commit = (s: string) => {
    const v = Number(s.replace(",", "."));
    if (s.trim() === "" || !isFinite(v)) {
      setBad(false);
      return setText(String(value));
    }
    const c = clamp(v);
    if (c !== value) onChange(c);
    setText(String(c));
    setBad(false);
  };
  const scrub = (ev: React.PointerEvent) => {
    ev.preventDefault();
    const start = ev.clientX;
    const from = value;
    const move = (m: PointerEvent) => {
      const fine = m.shiftKey ? 0.1 : 1;
      const next = clamp(from + Math.round((m.clientX - start) / 3) * step * fine);
      if (next !== value) onChange(next);
    };
    const up = () => {
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      document.body.classList.remove("resizing", "resizing-row");
    };
    document.body.classList.add("resizing", "resizing-row");
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  };
  const hasRange = slider && spec.min !== null && spec.max !== null && spec.max - spec.min <= 2000;
  return (
    <span className="num">
      {hasRange && (
        <input
          type="range"
          min={spec.min!}
          max={spec.max!}
          step={step}
          value={value}
          onChange={(e) => onChange(isInt ? Math.round(+e.target.value) : +e.target.value)}
        />
      )}
      <span className={`num-box${bad ? " bad" : ""}`}>
        {prefix && (
          <span className="num-prefix" onPointerDown={scrub} title="⇔">
            {prefix}
          </span>
        )}
        <input
          type="text"
          inputMode="decimal"
          className="num-text"
          value={text}
          aria-invalid={bad}
          onChange={(e) => {
            setText(e.target.value);
            const v = Number(e.target.value.replace(",", "."));
            setBad(e.target.value.trim() !== "" && !isFinite(v));
          }}
          onBlur={(e) => commit(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") commit((e.target as HTMLInputElement).value);
            if (e.key === "ArrowUp" || e.key === "ArrowDown") {
              e.preventDefault();
              const next = clamp(value + (e.key === "ArrowUp" ? 1 : -1) * step * (e.shiftKey ? 10 : 1));
              if (next !== value) onChange(next);
            }
          }}
        />
      </span>
    </span>
  );
}

function guessStep(min: number | null, max: number | null): number {
  if (min === null || max === null) return 0.01;
  const span = max - min;
  return span <= 1 ? 0.005 : span <= 10 ? 0.01 : span <= 100 ? 0.1 : 1;
}

function VaryingField({ spec, value, lang, onChange }: FieldProps) {
  const mode = typeof value === "number" ? "const" : value && typeof value === "object" && "curve" in value ? "curve" : "var";
  const obj = (value ?? {}) as { value?: number; variance?: number; curve?: [number, number][]; domain?: string };
  const base = mode === "const" ? num(value) : mode === "var" ? num(obj.value) : num(obj.curve?.[0]?.[1]);
  const setMode = (m: string) => {
    if (m === "const") onChange(base);
    else if (m === "var") onChange({ value: base, variance: obj.variance ?? 0 });
    else onChange({ curve: [[0, base], [1, base]], domain: "along_parent", variance: obj.variance ?? 0 });
  };
  const pts = obj.curve ?? [];
  const ys = pts.map((p) => p[1]);
  const yMin = spec.min ?? Math.min(0, ...ys);
  const yMax = spec.max !== null && spec.max <= 4 * Math.max(1, ...ys.map(Math.abs)) ? spec.max : Math.max(1, ...ys) * 1.5;
  return (
    <div className="varying">
      <select value={mode} onChange={(e) => setMode(e.target.value)} className="mode">
        <option value="const">{t(lang, "constant")}</option>
        <option value="var">{t(lang, "withVariance")}</option>
        <option value="curve">{t(lang, "curve")}</option>
      </select>
      {mode === "const" && <NumberInput value={base} spec={spec} onChange={onChange} />}
      {mode === "var" && (
        <>
          <NumberInput value={base} spec={spec} onChange={(v) => onChange({ ...obj, value: v })} />
          <NumberInput prefix="±" value={num(obj.variance)} spec={{ ...spec, min: 0 }} slider={false} onChange={(v) => onChange({ ...obj, variance: v })} />
        </>
      )}
      {mode === "curve" && (
        <>
          <CurveEditor points={pts} yMin={yMin} yMax={yMax} onChange={(c) => onChange({ ...obj, curve: c })} />
          <div className="curve-opts">
            <label className="sub">
              {t(lang, "domain")}{" "}
              <select value={obj.domain ?? "along_parent"} onChange={(e) => onChange({ ...obj, domain: e.target.value })}>
                {["along_parent", "along_stem", "level"].map((d) => (
                  <option key={d} value={d}>
                    {domain(lang, d)}
                  </option>
                ))}
              </select>
            </label>
            <NumberInput prefix="±" value={num(obj.variance)} spec={{ ...spec, min: 0 }} slider={false} onChange={(v) => onChange({ ...obj, variance: v })} />
          </div>
          <div className="hint">{t(lang, "curveHelp")}</div>
        </>
      )}
    </div>
  );
}

// ---- colours (factors are linear, the picker is sRGB) --------------------------------------------------------------

function ColorField({ value, onChange }: { value: number[]; onChange: (v: number[]) => void }) {
  const hex = linearToHex(value);
  const [text, setText] = useState(hex);
  useEffect(() => setText(hex), [hex]);
  const setHex = (h: string) => onChange([...hexToLinear(h), ...(value.length > 3 ? [value[3]] : [])]);
  return (
    <div className="color">
      <input type="color" value={hex} onChange={(e) => setHex(e.target.value)} />
      <input
        className="hex"
        value={text}
        spellCheck={false}
        onChange={(e) => setText(e.target.value)}
        onBlur={() => (/^#[0-9a-f]{6}$/i.test(text) ? setHex(text.toLowerCase()) : setText(hex))}
        onKeyDown={(e) => e.key === "Enter" && (e.target as HTMLInputElement).blur()}
      />
      {value.length > 3 && (
        <NumberInput
          prefix="A"
          value={value[3]}
          slider={false}
          spec={{ kind: "float", min: 0, max: 1, step: 0.01 }}
          onChange={(a) => onChange([...value.slice(0, 3), a])}
        />
      )}
    </div>
  );
}

// ---- lists ------------------------------------------------------------------------------------------------------------

function SortRow({ id, children, onRemove, canRemove }: { id: string; children: React.ReactNode; onRemove: () => void; canRemove: boolean }) {
  const s = useSortable({ id });
  return (
    <div
      ref={s.setNodeRef}
      className={`list-row${s.isDragging ? " dragging" : ""}`}
      style={{ transform: CSS.Translate.toString(s.transform), transition: s.transition }}
    >
      <button type="button" className="grip" aria-label="⇅" {...s.attributes} {...s.listeners}>
        <GripVertical size={13} />
      </button>
      {children}
      <button type="button" className="icon-btn small" disabled={!canRemove} onClick={onRemove} aria-label="−" data-list="remove">
        <X size={12} />
      </button>
    </div>
  );
}

/** A list whose rows can be reordered by drag (pointer or keyboard), added and removed. */
function SortableList<T>({
  items,
  onChange,
  render,
  make,
  min = 0,
  addLabel,
}: {
  items: T[];
  onChange: (v: T[]) => void;
  render: (item: T, i: number, set: (v: T) => void) => React.ReactNode;
  make: () => T;
  min?: number;
  addLabel: string;
}) {
  const sensors = useSensors(
    useSensor(PointerSensor, { activationConstraint: { distance: 4 } }),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );
  const ids = items.map((_, i) => `row-${i}`);
  const onDragEnd = (e: DragEndEvent) => {
    if (!e.over || e.active.id === e.over.id) return;
    onChange(arrayMove(items, ids.indexOf(String(e.active.id)), ids.indexOf(String(e.over.id))));
  };
  return (
    <div className="list" data-list>
      <DndContext sensors={sensors} collisionDetection={closestCenter} modifiers={[restrictToVerticalAxis, restrictToParentElement]} onDragEnd={onDragEnd}>
        <SortableContext items={ids} strategy={verticalListSortingStrategy}>
          {items.map((it, i) => (
            <SortRow key={ids[i]} id={ids[i]} canRemove={items.length > min} onRemove={() => onChange(items.filter((_, j) => j !== i))}>
              {render(it, i, (v) => onChange(items.map((x, j) => (j === i ? v : x))))}
            </SortRow>
          ))}
        </SortableContext>
      </DndContext>
      <button type="button" className="list-add" onClick={() => onChange([...items, make()])} data-list="add">
        <Plus size={12} /> {addLabel}
      </button>
    </div>
  );
}

const FREE = { kind: "float" as const, min: null, max: null, step: null };
const UNIT = { kind: "float" as const, min: 0, max: 1, step: 0.01 };

function NumberList({ spec, value, lang, onChange }: FieldProps) {
  const items = (Array.isArray(value) ? value : []) as number[];
  const isLods = spec.name === "lods";
  return (
    <SortableList
      items={items}
      onChange={onChange}
      min={isLods ? 1 : 0}
      addLabel={t(lang, "addItem")}
      make={() => (isLods ? +Math.max(0.05, (items[items.length - 1] ?? 1) * 0.5).toFixed(3) : (items[items.length - 1] ?? 1))}
      render={(v, i, set) => (
        <NumberInput prefix={isLods ? `LOD${i}` : String(i + 1)} value={num(v)} spec={isLods ? { ...UNIT, min: 0.01 } : { ...FREE, min: 0 }} slider={isLods} onChange={set} />
      )}
    />
  );
}

function RectList({ value, lang, onChange, image }: FieldProps) {
  const items = (Array.isArray(value) ? value : []) as number[][];
  return (
    <div className="rects">
      <div className="rects-preview" data-rects>
        {image ? <img src={image} alt="" draggable={false} /> : <div className="rects-empty" />}
        <svg viewBox="0 0 1 1" preserveAspectRatio="none">
          {items.map((r, i) => (
            <rect key={i} x={r[0]} y={r[1]} width={r[2]} height={r[3]} className={`cell c${i % 6}`} />
          ))}
        </svg>
      </div>
      <SortableList
        items={items}
        onChange={onChange}
        min={1}
        addLabel={t(lang, "addCell")}
        make={() => [0, 0, 0.5, 0.5]}
        render={(r, _i, set) => (
          <span className="rect-row">
            {["U", "V", "W", "H"].map((k, j) => (
              <NumberInput key={k} prefix={k} value={num(r[j])} spec={UNIT} slider={false} onChange={(n) => set(r.map((x, q) => (q === j ? n : x)))} />
            ))}
          </span>
        )}
      />
      <div className="grid-split">
        <span className="hint">{t(lang, "atlasGrid")}</span>
        {[1, 2, 3, 4].map((n) => (
          <button
            key={n}
            type="button"
            className="chip-btn"
            data-atlas-grid={n}
            onClick={() =>
              onChange(
                Array.from({ length: n * n }, (_, i) => [+((i % n) / n).toFixed(4), +(Math.floor(i / n) / n).toFixed(4), +(1 / n).toFixed(4), +(1 / n).toFixed(4)]),
              )
            }
          >
            {n}×{n}
          </button>
        ))}
      </div>
    </div>
  );
}

function PointsField({ value, onChange, lang }: FieldProps) {
  const pts = (Array.isArray(value) ? value : []) as [number, number][];
  return (
    <div className="varying">
      <CurveEditor points={pts} yMin={0} yMax={1} onChange={onChange} />
      <div className="hint">{t(lang, "curveHelp")}</div>
    </div>
  );
}

function JsonField({ value, onChange }: { value: unknown; onChange: (v: unknown) => void }) {
  const [text, setText] = useState(JSON.stringify(value));
  const [bad, setBad] = useState(false);
  useEffect(() => setText(JSON.stringify(value)), [value]);
  const commit = () => {
    try {
      const v = JSON.parse(text);
      setBad(false);
      if (JSON.stringify(v) !== JSON.stringify(value)) onChange(v);
    } catch {
      setBad(true);
    }
  };
  return (
    <input
      className={`json${bad ? " bad" : ""}`}
      value={text}
      aria-invalid={bad}
      onChange={(e) => setText(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => e.key === "Enter" && commit()}
    />
  );
}

function ObjectField({ spec, value, onChange }: FieldProps) {
  const obj = { ...((spec.default as object) ?? {}), ...((value as object) ?? {}) } as Record<string, unknown>;
  return (
    <div className="object">
      {Object.entries(obj).map(([k, v]) => (
        <label key={k} className="sub row">
          <span>{k}</span>
          {typeof v === "boolean" ? (
            <Toggle checked={v} onChange={(c) => onChange({ ...obj, [k]: c })} data-object-key={k} />
          ) : typeof v === "number" ? (
            <NumberInput
              value={v}
              slider={false}
              spec={{ kind: Number.isInteger(v) ? "int" : "float", min: null, max: null, step: null }}
              onChange={(n) => onChange({ ...obj, [k]: n })}
            />
          ) : typeof v === "string" ? (
            <input value={v} onChange={(e) => onChange({ ...obj, [k]: e.target.value })} />
          ) : (
            <JsonField value={v} onChange={(n) => onChange({ ...obj, [k]: n })} />
          )}
        </label>
      ))}
    </div>
  );
}

// ---- files ------------------------------------------------------------------------------------------------------------

const fileCache = new Map<string, Promise<string[]>>();
function useFiles(ext: string, project: string | null, enabled = true): string[] {
  const [files, setFiles] = useState<string[]>([]);
  useEffect(() => {
    if (!enabled) return;
    const key = ext + "|" + (project ?? "");
    if (!fileCache.has(key)) fileCache.set(key, api.files(ext, project ?? undefined).then((r) => r.files).catch(() => []));
    let live = true;
    fileCache.get(key)!.then((f) => live && setFiles(f));
    return () => {
      live = false;
    };
  }, [ext, project, enabled]);
  return files;
}

export function invalidateFiles() {
  fileCache.clear();
}

/** Pick an image that is already in the working folder, from thumbnails. */
function ImagePicker({ open, onClose, onPick, project, lang }: { open: boolean; onClose: () => void; onPick: (path: string) => void; project: string | null; lang: Lang }) {
  const files = useFiles(".png,.jpg,.jpeg,.webp", project, open);
  const [q, setQ] = useState("");
  const hits = useMemo(() => files.filter((f) => f.toLowerCase().includes(q.trim().toLowerCase())).slice(0, 400), [files, q]);
  return (
    <Modal open={open} onClose={onClose} title={t(lang, "pickImage")} wide="lg" name="image-picker">
      <div className="picker-bar">
        <Search size={14} />
        <input autoFocus placeholder={t(lang, "search")} value={q} onChange={(e) => setQ(e.target.value)} data-picker="search" />
        <span className="muted">
          {hits.length} / {files.length}
        </span>
      </div>
      {hits.length === 0 ? (
        <p className="muted empty-note">{t(lang, "noImages")}</p>
      ) : (
        <div className="picker-grid">
          {hits.map((f) => (
            <button key={f} type="button" className="picker-item" title={f} data-pick={f} onClick={() => onPick(f)}>
              <img src={api.fileUrl(f, project)} alt="" loading="lazy" />
              <span>{f.split("/").pop()}</span>
              <small>{f.split("/").slice(0, -1).join("/") || "."}</small>
            </button>
          ))}
        </div>
      )}
    </Modal>
  );
}

type Tex = { path?: string; color_space?: string; channel?: string; normal_convention?: string; invert?: boolean };

function TextureField({ spec, value, lang, project, onChange }: FieldProps) {
  const tex = (value ?? null) as Tex | null;
  const srgb = ["base_color", "translucency", "emissive"].includes(spec.name);
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const [picking, setPicking] = useState(false);
  const [more, setMore] = useState(false);
  const [broken, setBroken] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => setBroken(false), [tex?.path]);
  const set = (patch: Partial<Tex>) => onChange({ ...(tex ?? {}), ...patch });
  const setPath = (p: string) =>
    onChange({
      ...(tex ?? {}),
      path: p,
      color_space: tex?.color_space ?? (srgb ? "srgb" : "linear"),
      channel: tex?.channel ?? (spec.name === "base_color" ? "rgba" : "rgb"),
      ...(spec.name === "normal" ? { normal_convention: tex?.normal_convention ?? "opengl" } : {}),
    });
  const send = async (file: File | Blob, name: string) => {
    setBusy(true);
    try {
      setPath(await uploadTexture(file, name, project));
      invalidateFiles();
    } catch (e) {
      toast((e as Error).message, "error");
    } finally {
      setBusy(false);
    }
  };
  const pick = async (path: string) => {
    setPicking(false);
    if (/\.png$/i.test(path)) return setPath(path);
    // the core reads PNG only: bring other formats in as a PNG copy
    const blob = await fetch(api.fileUrl(path, project)).then((r) => r.blob());
    await send(blob, path.split("/").pop() ?? "texture");
  };
  return (
    <div className="texture" data-texture={spec.name}>
      <div
        className={`tex-drop${over ? " over" : ""}${tex?.path ? " has" : ""}`}
        onDragOver={(e) => {
          if (!e.dataTransfer.types.includes("Files")) return;
          e.preventDefault();
          e.stopPropagation();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOver(false);
          const f = e.dataTransfer.files?.[0];
          if (f && isImage(f)) send(f, f.name);
          else if (f) toast(t(lang, "notAnImage"), "error");
        }}
      >
        <button type="button" className="tex-thumb" onClick={() => (tex?.path ? setPicking(true) : input.current?.click())} title={tex?.path ?? t(lang, "browse")}>
          {busy ? (
            <Spinner size={18} />
          ) : tex?.path && !broken ? (
            <img src={api.fileUrl(tex.path, project)} alt="" onError={() => setBroken(true)} data-tex-preview />
          ) : tex?.path ? (
            <ImageOff size={18} />
          ) : (
            <Upload size={16} />
          )}
        </button>
        <div className="tex-main">
          <div className="tex-name" title={tex?.path ?? ""}>
            {tex?.path ? tex.path.split("/").pop() : <span className="muted">{t(lang, "dropImage")}</span>}
          </div>
          {tex?.path && <div className="tex-dir">{tex.path.split("/").slice(0, -1).join("/") || "."}</div>}
          <div className="tex-actions">
            <button type="button" className="chip-btn" onClick={() => input.current?.click()} data-tex="browse">
              <FolderOpen size={12} /> {t(lang, "browse")}
            </button>
            <button type="button" className="chip-btn" onClick={() => setPicking(true)} data-tex="library">
              <Images size={12} /> {t(lang, "fromProject")}
            </button>
            {tex?.path && (
              <>
                <button type="button" className={`chip-btn icon${more ? " on" : ""}`} onClick={() => setMore(!more)} title={t(lang, "textureOptions")} data-tex="options">
                  <Settings2 size={12} />
                </button>
                <button type="button" className="chip-btn icon" onClick={() => onChange(null)} title={t(lang, "clear")} data-tex="clear">
                  <Trash2 size={12} />
                </button>
              </>
            )}
          </div>
        </div>
        <input
          ref={input}
          type="file"
          accept="image/*"
          hidden
          data-tex-input={spec.name}
          onChange={(e) => {
            const f = e.target.files?.[0];
            e.target.value = "";
            if (f) send(f, f.name);
          }}
        />
      </div>
      {tex?.path && more && (
        <div className="tex-opts">
          <label className="sub" title={t(lang, "colorSpace")}>
            <select value={tex.color_space ?? "linear"} onChange={(e) => set({ color_space: e.target.value })}>
              <option value="srgb">sRGB</option>
              <option value="linear">linear</option>
            </select>
          </label>
          <label className="sub" title={t(lang, "channel")}>
            <select value={tex.channel ?? "rgb"} onChange={(e) => set({ channel: e.target.value })}>
              {["rgb", "rgba", "r", "g", "b", "a"].map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
          </label>
          {spec.name === "normal" && (
            <label className="sub" title={t(lang, "convention")}>
              <select value={tex.normal_convention ?? "opengl"} onChange={(e) => set({ normal_convention: e.target.value })}>
                <option value="opengl">OpenGL (+Y)</option>
                <option value="directx">DirectX (−Y)</option>
              </select>
            </label>
          )}
          <Toggle checked={!!tex.invert} onChange={(c) => set({ invert: c })} label={t(lang, "invert")} />
        </div>
      )}
      <ImagePicker open={picking} onClose={() => setPicking(false)} onPick={pick} project={project} lang={lang} />
    </div>
  );
}

function PathField({ spec, value, lang, project, onChange }: FieldProps) {
  const manifest = spec.name === "pbrgen_manifest";
  const ext = manifest ? ".json" : ".glb,.gltf,.obj,.fbx";
  const all = useFiles(ext, project);
  const files = manifest ? all.filter((f) => f.endsWith("_manifest.json")) : all;
  const v = (value as string) ?? "";
  const list = v && !files.includes(v) ? [v, ...files] : files;
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  return (
    <div className="path-field">
      <select className="file" value={v} onChange={(e) => onChange(e.target.value || null)}>
        <option value="">{t(lang, "none")}</option>
        {list.map((f) => (
          <option key={f} value={f}>
            {f}
          </option>
        ))}
      </select>
      <button type="button" className="chip-btn" onClick={() => input.current?.click()} disabled={busy} data-path="browse">
        {busy ? <Spinner size={12} /> : <FolderOpen size={12} />} {t(lang, "browse")}
      </button>
      <input
        ref={input}
        type="file"
        accept={ext}
        hidden
        onChange={async (e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f) return;
          setBusy(true);
          try {
            onChange(await uploadFile(f, project, manifest ? "manifest" : "mesh"));
            invalidateFiles();
          } catch (err) {
            toast((err as Error).message, "error");
          } finally {
            setBusy(false);
          }
        }}
      />
    </div>
  );
}

// ---- dispatcher ---------------------------------------------------------------------------------------------------

export function Field(props: FieldProps) {
  const { spec, value, onChange } = props;
  switch (spec.kind) {
    case "float":
    case "int":
      return spec.varying ? (
        <VaryingField {...props} />
      ) : (
        <NumberInput value={num(value, num(spec.default))} spec={spec} onChange={onChange} />
      );
    case "bool":
      return <Toggle checked={!!value} onChange={onChange} data-bool={spec.name} />;
    case "enum":
      return (
        <select value={String(value)} onChange={(e) => onChange(e.target.value)}>
          {spec.options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
      );
    case "string":
      return <input className="wide" value={(value as string) ?? ""} onChange={(e) => onChange(e.target.value)} />;
    case "vec3": {
      const v = (Array.isArray(value) ? value : (spec.default as number[])) as number[];
      return (
        <span className="vec3">
          {["X", "Y", "Z"].map((axis, i) => (
            <NumberInput key={axis} prefix={axis} value={num(v[i])} slider={false} spec={{ ...FREE, step: 0.05 }} onChange={(n) => onChange(v.map((x, j) => (j === i ? n : x)))} />
          ))}
        </span>
      );
    }
    case "list":
      switch (listShape(spec)) {
        case "color":
          return <ColorField value={(Array.isArray(value) ? value : spec.default) as number[]} onChange={onChange} />;
        case "numbers":
          return <NumberList {...props} />;
        case "points":
          return <PointsField {...props} />;
        case "rects":
          return <RectList {...props} />;
        default:
          return <JsonField value={value} onChange={onChange} />;
      }
    case "object":
      return <ObjectField {...props} />;
    case "texture":
      return <TextureField {...props} />;
    case "path":
      return <PathField {...props} />;
  }
}
