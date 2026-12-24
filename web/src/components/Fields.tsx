// One input per parameter kind of the node catalog. Labels and help come from the catalog; values are checked with
// the Zod schemas of validation.ts before they reach the document.
import { DndContext, KeyboardSensor, PointerSensor, closestCenter, useSensor, useSensors, type DragEndEvent } from "@dnd-kit/core";
import { restrictToParentElement, restrictToVerticalAxis } from "@dnd-kit/modifiers";
import { SortableContext, arrayMove, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy } from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import { ChartSpline, Check, Diff, FolderOpen, GripVertical, ImageOff, Images, Minus, Plus, Search, Settings2, Spline, Trash2, Upload, X } from "lucide-react";
import { DropdownMenu } from "radix-ui";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, type PickerFile, type PickerGroup } from "../api";
import { hexToLinear, linearToHex } from "../color";
import { domain, optionLabel, t } from "../i18n";
import type { Lang, ParamSpec } from "../types";
import { Modal, Spinner, Toggle, toast } from "../ui";
import { isImage, uploadFile, uploadTexture } from "../upload";
import { listShape } from "../validation";
import { sliderScale } from "../sliderScale";
import CurveEditor from "./CurveEditor";
import SeasonsField from "./SeasonsField";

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
  spec: Pick<ParamSpec, "kind" | "min" | "max" | "step"> & { unit?: string; default?: unknown };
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
  const slider01 = sliderScale(spec, step);
  const at = hasRange ? slider01.toSlider(value) : 0;
  return (
    <span className="num">
      {hasRange && (
        <input
          type="range"
          min={0}
          max={1}
          step="any"
          value={at}
          style={{ "--fill": `${at * 100}%` } as React.CSSProperties}
          onChange={(e) => {
            const next = slider01.toValue(+e.target.value);
            if (next !== value) onChange(next);
          }}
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
        {spec.unit && <span className="num-unit">{spec.unit}</span>}
      </span>
    </span>
  );
}

function guessStep(min: number | null, max: number | null): number {
  if (min === null || max === null) return 0.01;
  const span = max - min;
  return span <= 1 ? 0.005 : span <= 10 ? 0.01 : span <= 100 ? 0.1 : 1;
}

type Points = [number, number][];
type VaryingObject = { value?: number; variance?: number; curve?: Points; domain?: string; above?: Points[]; even?: boolean };

/** The range a curve of factors is drawn in. */
const factorRange = (pts: Points): [number, number] => {
  const ys = pts.map((p) => p[1]);
  return [Math.min(0, ...ys), Math.max(1, ...ys)];
};

const MODES = [
  { id: "const", label: "constant", Icon: Minus },
  { id: "var", label: "withVariance", Icon: Diff },
  { id: "times", label: "valueTimesCurve", Icon: ChartSpline },
  { id: "curve", label: "curve", Icon: Spline },
] as const;

/** How a number varies along the tree: a constant, with chance, times a curve, or a curve. */
function VaryingMode({ mode, lang, onMode, onAbove }: { mode: string; lang: Lang; onMode: (m: string) => void; onAbove?: () => void }) {
  const now = MODES.find((m) => m.id === mode) ?? MODES[0];
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger asChild>
        <button type="button" className={`icon-btn small var-mode${mode === "const" ? "" : " active"}`} title={t(lang, now.label)} aria-label={t(lang, now.label)} data-varying={mode}>
          <now.Icon size={13} />
        </button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content className="menu" align="end" sideOffset={4}>
          {MODES.map(({ id, label, Icon }) => (
            <DropdownMenu.Item key={id} className="menu-item" data-varying-mode={id} onSelect={() => id !== mode && onMode(id)}>
              <Icon size={14} />
              <span className="menu-label">{t(lang, label)}</span>
              {id === mode && <Check size={13} className="menu-chev" />}
            </DropdownMenu.Item>
          ))}
          {onAbove && (
            <>
              <DropdownMenu.Separator className="menu-sep" />
              <DropdownMenu.Item className="menu-item" title={t(lang, "addAboveHelp")} data-varying-mode="above" onSelect={onAbove}>
                <span className="menu-gap" />
                <span className="menu-label">{t(lang, "addAbove")}</span>
              </DropdownMenu.Item>
            </>
          )}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

function VaryingField({ spec, value, lang, onChange }: FieldProps) {
  const obj = (value && typeof value === "object" ? value : {}) as VaryingObject;
  const pts = obj.curve ?? [];
  const mode = typeof value === "number" ? "const" : pts.length ? (obj.value === undefined ? "curve" : "times") : "var";
  const base = mode === "const" ? num(value) : mode === "curve" ? num(pts[0]?.[1]) : num(obj.value);
  const setMode = (m: string) => {
    const rest = { variance: obj.variance ?? 0, ...(obj.above?.length ? { above: obj.above } : {}), ...(obj.even ? { even: true } : {}) };
    const along = obj.domain ?? "along_parent";
    if (m === "const") onChange(base);
    else if (m === "var") onChange({ value: base, ...rest });
    else if (m === "times") {
      // a curve of values becomes its highest value times a curve of factors, and back: the tree stays the same
      const top = mode === "curve" ? pts.reduce((a, p) => (Math.abs(p[1]) > Math.abs(a) ? p[1] : a), 0) : base;
      const curve = mode === "curve" && top ? pts.map(([x, y]) => [x, y / top]) : [[0, 1], [1, 1]];
      onChange({ value: top, curve, domain: along, ...rest });
    } else {
      const curve = mode === "times" ? pts.map(([x, y]) => [x, y * base]) : [[0, base], [1, base]];
      onChange({ curve, domain: along, ...rest });
    }
  };
  const ys = pts.map((p) => p[1]);
  const [yMin, yMax] =
    mode === "times"
      ? factorRange(pts)
      : [
          spec.min ?? Math.min(0, ...ys),
          spec.max !== null && spec.max <= 4 * Math.max(1, ...ys.map(Math.abs)) ? spec.max : Math.max(1, ...ys) * 1.5,
        ];
  const spread = (
    <NumberInput prefix="±" value={num(obj.variance)} spec={{ ...spec, min: 0 }} slider={false} onChange={(v) => onChange({ ...obj, variance: v })} />
  );
  const above = obj.above ?? [];
  const setAbove = (list: Points[]) => {
    const { above: _old, ...rest } = obj;
    onChange(list.length ? { ...rest, above: list } : rest);
  };
  return (
    <div className="varying">
      <div className="var-row">
        {mode === "const" && <NumberInput value={base} spec={spec} onChange={onChange} />}
        {(mode === "var" || mode === "times") && (
          <>
            <NumberInput value={base} spec={spec} onChange={(v) => onChange({ ...obj, value: v })} />
            {spread}
          </>
        )}
        {mode === "curve" && spread}
        <VaryingMode mode={mode} lang={lang} onMode={setMode} onAbove={mode === "const" ? undefined : () => setAbove([...above, [[0, 1], [1, 1]]])} />
      </div>
      {(mode === "curve" || mode === "times") && (
        <>
          <CurveEditor points={pts} yMin={yMin} yMax={yMax} onChange={(c) => onChange({ ...obj, curve: c })} />
          <div className="curve-opts">
            <label className="sub">
              {t(lang, "domain")}{" "}
              <select value={obj.domain ?? "along_stem"} onChange={(e) => onChange({ ...obj, domain: e.target.value })}>
                {["along_parent", "along_stem", "level"].map((d) => (
                  <option key={d} value={d}>
                    {domain(lang, d)}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="hint">{t(lang, "curveHelp")}</div>
        </>
      )}
      {mode !== "const" && (
        <>
          {above.map((curve, i) => {
            const [lo, hi] = factorRange(curve);
            return (
              <div className="above-curve" key={i}>
                <div className="curve-opts">
                  <span className="sub">{t(lang, "aboveCurve").replace("{n}", String(i + 1))}</span>
                  {i === above.length - 1 && (
                    <button type="button" className="link" onClick={() => setAbove(above.slice(0, -1))}>
                      {t(lang, "delete")}
                    </button>
                  )}
                </div>
                <CurveEditor points={curve} yMin={lo} yMax={hi} onChange={(c) => setAbove(above.map((a, k) => (k === i ? c : a)))} />
              </div>
            );
          })}
          {obj.value !== undefined && (above.length > 0 || mode === "times") && (
            <label className="sub" title={t(lang, "evenVarianceHelp")}>
              <input type="checkbox" data-varying-even checked={!!obj.even} onChange={(e) => onChange({ ...obj, even: e.target.checked })} />{" "}
              {t(lang, "evenVariance")}
            </label>
          )}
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

/** [position, multiplier] pairs that may be absent: a flat line stands for "no profile" until a point is moved. */
function ProfileField({ value, onChange, lang }: FieldProps) {
  const own = Array.isArray(value) && value.length > 1;
  const pts = (own ? value : [[0, 1], [1, 1]]) as [number, number][];
  return (
    <div className="varying" data-profile={own ? "own" : "none"}>
      <CurveEditor points={pts} yMin={0} yMax={Math.max(1, ...pts.map((p) => p[1])) * 1.25} onChange={onChange} />
      <div className="hint">{t(lang, "curveHelp")}</div>
    </div>
  );
}

/** Rows an importer wrote, often thousands: counted, never listed. The parameter's reset button clears them. */
function SavedRows({ value, lang }: FieldProps) {
  const n = Array.isArray(value) ? value.length : 0;
  return (
    <div className="hint" data-saved-rows={n}>
      {n ? `${n.toLocaleString(lang === "pt" ? "pt-BR" : "en-US")} ${t(lang, n === 1 ? "savedRow" : "savedRows")}` : t(lang, "savedNone")}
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

function ObjectField({ spec, value, lang, onChange }: FieldProps) {
  const obj = { ...((spec.default as object) ?? {}), ...((value as object) ?? {}) } as Record<string, unknown>;
  if (spec.fields?.length) {
    // the registry describes each key: a labelled control and its explanation under it
    return (
      <div className="object described">
        {spec.fields.map((f) => {
          const v = obj[f.name];
          const set = (n: unknown) => onChange({ ...obj, [f.name]: n });
          return (
            <div key={f.name} className="sub" data-object-key={f.name}>
              <label className="row">
                <span>{f.label[lang] ?? f.label.en}</span>
                {f.kind === "bool" ? (
                  <Toggle checked={!!v} onChange={set} />
                ) : f.kind === "enum" ? (
                  <select value={String(v)} onChange={(e) => set(typeof f.options?.[0] === "number" ? +e.target.value : e.target.value)}>
                    {(f.options ?? []).map((o) => (
                      <option key={String(o)} value={String(o)}>
                        {String(o)}
                      </option>
                    ))}
                  </select>
                ) : (
                  <NumberInput
                    value={num(v)}
                    slider={false}
                    spec={{ kind: f.kind, min: f.min ?? null, max: f.max ?? null, step: f.step ?? null }}
                    onChange={set}
                  />
                )}
              </label>
              <small className="field-help">{f.help[lang] ?? f.help.en}</small>
            </div>
          );
        })}
      </div>
    );
  }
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

type FileList = { files: string[]; groups: PickerGroup[] };
const fileCache = new Map<string, Promise<FileList>>();
/** The files a picker offers, by source (project folder, library textures, app textures); `files` = the flat list of
 * those a document can reference directly. */
function useFileGroups(ext: string, project: string | null, enabled = true): FileList {
  const [list, setList] = useState<FileList>({ files: [], groups: [] });
  useEffect(() => {
    if (!enabled) return;
    const key = ext + "|" + (project ?? "");
    if (!fileCache.has(key))
      fileCache.set(
        key,
        api
          .files(ext, project ?? undefined)
          .then((r) => ({ files: r.files, groups: r.groups ?? [] }))
          .catch(() => ({ files: [], groups: [] })),
      );
    let live = true;
    fileCache.get(key)!.then((f) => live && setList(f));
    return () => {
      live = false;
    };
  }, [ext, project, enabled]);
  return list;
}

/** What to store for a picked file: its relative path, or a copy of it inside the project when it is out of reach. */
async function resolvePicked(f: PickerFile, project: string | null): Promise<string> {
  if (f.path !== null) return f.path;
  const r = await api.adopt(project, f.abs);
  invalidateFiles();
  return r.path;
}

export function invalidateFiles() {
  fileCache.clear();
}

/** Pick an image from thumbnails, grouped by source: the project's folder, the library's textures, the app's. */
function ImagePicker({ open, onClose, onPick, project, lang }: { open: boolean; onClose: () => void; onPick: (file: PickerFile) => void; project: string | null; lang: Lang }) {
  const { groups } = useFileGroups(".png,.jpg,.jpeg,.webp", project, open);
  const [q, setQ] = useState("");
  const shown = useMemo(
    () => groups.map((g) => ({ id: g.id, files: g.files.filter((f) => f.abs.toLowerCase().includes(q.trim().toLowerCase())).slice(0, 400) })).filter((g) => g.files.length),
    [groups, q],
  );
  const total = groups.reduce((n, g) => n + g.files.length, 0);
  const hits = shown.reduce((n, g) => n + g.files.length, 0);
  const label = (id: PickerGroup["id"]) => t(lang, id === "project" ? "pickSourceProject" : id === "library" ? "pickSourceLibrary" : "pickSourceApp");
  return (
    <Modal open={open} onClose={onClose} title={t(lang, "pickImage")} wide="lg" name="image-picker">
      <div className="picker-bar">
        <Search size={14} />
        <input autoFocus placeholder={t(lang, "search")} value={q} onChange={(e) => setQ(e.target.value)} data-picker="search" />
        <span className="muted">
          {hits} / {total}
        </span>
      </div>
      {hits === 0 ? (
        <p className="muted empty-note">{t(lang, "noImages")}</p>
      ) : (
        shown.map((g) => (
          <section key={g.id} className="picker-group" data-picker-group={g.id}>
            <h4 className="picker-group-title">{label(g.id)}</h4>
            <div className="picker-grid">
              {g.files.map((f) => {
                const name = (f.path ?? f.abs).split("/");
                return (
                  <button key={f.abs} type="button" className="picker-item" title={f.abs} data-pick={f.path ?? f.abs} onClick={() => onPick(f)}>
                    <img src={api.fileUrl(f.abs)} alt="" loading="lazy" />
                    <span>{name.pop()}</span>
                    <small>{name.slice(-2).join("/") || "."}</small>
                  </button>
                );
              })}
            </div>
          </section>
        ))
      )}
    </Modal>
  );
}

type Tex = { path?: string; color_space?: string; channel?: string; normal_convention?: string; invert?: boolean };

export function TextureField({ spec, value, lang, project, onChange }: FieldProps) {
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
  const pick = async (file: PickerFile) => {
    setPicking(false);
    if (/\.png$/i.test(file.abs)) {
      // a file the project can reach by a relative path stays a reference; any other is copied into the project
      try {
        return setPath(await resolvePicked(file, project));
      } catch (e) {
        return toast((e as Error).message, "error");
      }
    }
    // the core reads PNG only: bring other formats in as a PNG copy
    const blob = await fetch(api.fileUrl(file.abs)).then((r) => r.blob());
    await send(blob, file.abs.split("/").pop() ?? "texture");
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
  const { groups: all } = useFileGroups(ext, project);
  const groups = all
    .map((g) => ({ id: g.id, files: manifest ? g.files.filter((f) => f.abs.endsWith("_manifest.json")) : g.files }))
    .filter((g) => g.files.length);
  const v = (value as string) ?? "";
  const known = groups.some((g) => g.files.some((f) => f.path === v));
  const pickFile = async (key: string) => {
    if (!key.startsWith("adopt:")) return onChange(key || null);
    try {
      onChange(await resolvePicked({ path: null, abs: key.slice(6) }, project));
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  return (
    <div className="path-field">
      <select className="file" value={v} onChange={(e) => void pickFile(e.target.value)}>
        <option value="">{t(lang, "none")}</option>
        {v && !known && <option value={v}>{v}</option>}
        {groups.map((g) => (
          <optgroup key={g.id} label={t(lang, g.id === "project" ? "pickSourceProject" : g.id === "library" ? "pickSourceLibrary" : "pickSourceApp")}>
            {g.files.map((f) => (
              <option key={f.abs} value={f.path ?? "adopt:" + f.abs}>
                {f.path ?? f.abs.split("/").slice(-2).join("/")}
              </option>
            ))}
          </optgroup>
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
        <select className="wide" value={String(value)} onChange={(e) => onChange(e.target.value)}>
          {spec.options.map((o) => (
            <option key={o} value={o}>
              {optionLabel(props.lang, o)}
            </option>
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
        case "profile":
          return <ProfileField {...props} />;
        case "saved":
          return <SavedRows {...props} />;
        case "cutouts": {
          const n = Array.isArray(value) ? value.filter((r) => r?.outline?.length).length : 0;
          return (
            <div className="hint" data-cutouts={n}>
              {n ? `${n} ${t(props.lang, n === 1 ? "cutOne" : "cutMany")}` : t(props.lang, "cutNone")}
            </div>
          );
        }
        case "edits":
          return (
            <div className="hint" data-hand-edits={Array.isArray(value) ? value.length : 0}>
              {Array.isArray(value) && value.length ? `${value.length} ${t(props.lang, value.length === 1 ? "editsOne" : "editsMany")}` : t(props.lang, "editsNone")}
            </div>
          );
        default:
          return <JsonField value={value} onChange={onChange} />;
      }
    case "object":
      if (spec.name === "seasons") return <SeasonsField {...props} />;
      return <ObjectField {...props} />;
    case "texture":
      return <TextureField {...props} />;
    case "path":
      return <PathField {...props} />;
  }
}
