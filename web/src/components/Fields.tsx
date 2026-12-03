// One input per parameter kind of the node catalog. Labels and help come from the catalog.
import { useEffect, useState } from "react";
import { api } from "../api";
import { domain, t } from "../i18n";
import type { Lang, ParamSpec } from "../types";
import CurveEditor from "./CurveEditor";

export interface FieldProps {
  spec: ParamSpec;
  value: unknown;
  lang: Lang;
  project: string | null;
  onChange: (v: unknown) => void;
}

const num = (v: unknown, d = 0) => (typeof v === "number" && isFinite(v) ? v : d);

// ---- numbers ---------------------------------------------------------------------------------------------------

export function NumberInput({
  value,
  spec,
  onChange,
  slider = true,
}: {
  value: number;
  spec: Pick<ParamSpec, "kind" | "min" | "max" | "step">;
  onChange: (v: number) => void;
  slider?: boolean;
}) {
  const isInt = spec.kind === "int";
  const step = spec.step ?? (isInt ? 1 : guessStep(spec.min, spec.max));
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const commit = (s: string) => {
    let v = Number(s.replace(",", "."));
    if (!isFinite(v)) return setText(String(value));
    if (isInt) v = Math.round(v);
    if (spec.min !== null) v = Math.max(spec.min, v);
    if (spec.max !== null) v = Math.min(spec.max, v);
    if (v !== value) onChange(v);
    setText(String(v));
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
      <input
        type="text"
        inputMode="decimal"
        className="num-text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        onBlur={(e) => commit(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && commit((e.target as HTMLInputElement).value)}
      />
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
          <label className="sub">
            ± <NumberInput value={num(obj.variance)} spec={{ ...spec, min: 0 }} slider={false} onChange={(v) => onChange({ ...obj, variance: v })} />
          </label>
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
            <label className="sub">
              ± <NumberInput value={num(obj.variance)} spec={{ ...spec, min: 0 }} slider={false} onChange={(v) => onChange({ ...obj, variance: v })} />
            </label>
          </div>
          <div className="hint">{t(lang, "curveHelp")}</div>
        </>
      )}
    </div>
  );
}

// ---- colours (factors are linear, the picker is sRGB) --------------------------------------------------------------

const toSrgb = (c: number) => (c <= 0.0031308 ? 12.92 * c : 1.055 * Math.pow(c, 1 / 2.4) - 0.055);
const toLinear = (c: number) => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4));

function ColorField({ value, onChange }: { value: number[]; onChange: (v: number[]) => void }) {
  const hex =
    "#" +
    value
      .slice(0, 3)
      .map((c) => Math.round(Math.min(1, Math.max(0, toSrgb(c))) * 255).toString(16).padStart(2, "0"))
      .join("");
  return (
    <span className="color">
      <input
        type="color"
        value={hex}
        onChange={(e) => {
          const h = e.target.value;
          const rgb = [1, 3, 5].map((i) => +toLinear(parseInt(h.slice(i, i + 2), 16) / 255).toFixed(4));
          onChange([...rgb, ...(value.length > 3 ? [value[3]] : [])]);
        }}
      />
      <code>{value.map((v) => +v.toFixed(3)).join(", ")}</code>
    </span>
  );
}

// ---- JSON lists and objects ------------------------------------------------------------------------------------------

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
            <input type="checkbox" checked={v} onChange={(e) => onChange({ ...obj, [k]: e.target.checked })} />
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
function useFiles(ext: string, project: string | null): string[] {
  const [files, setFiles] = useState<string[]>([]);
  useEffect(() => {
    const key = ext + "|" + (project ?? "");
    if (!fileCache.has(key)) fileCache.set(key, api.files(ext, project ?? undefined).then((r) => r.files).catch(() => []));
    let live = true;
    fileCache.get(key)!.then((f) => live && setFiles(f));
    return () => {
      live = false;
    };
  }, [ext, project]);
  return files;
}

export function invalidateFiles() {
  fileCache.clear();
}

function FileSelect({
  value,
  ext,
  project,
  lang,
  filter,
  onChange,
}: {
  value: string;
  ext: string;
  project: string | null;
  lang: Lang;
  filter?: (f: string) => boolean;
  onChange: (v: string | null) => void;
}) {
  const files = useFiles(ext, project).filter(filter ?? (() => true));
  const list = value && !files.includes(value) ? [value, ...files] : files;
  return (
    <select className="file" value={value} onChange={(e) => onChange(e.target.value || null)}>
      <option value="">{t(lang, "none")}</option>
      {list.map((f) => (
        <option key={f} value={f}>
          {f}
        </option>
      ))}
    </select>
  );
}

type Tex = { path?: string; color_space?: string; channel?: string; normal_convention?: string; invert?: boolean };

function TextureField({ spec, value, lang, project, onChange }: FieldProps) {
  const tex = (value ?? null) as Tex | null;
  const srgb = ["base_color", "translucency", "emissive"].includes(spec.name);
  const set = (patch: Partial<Tex>) => onChange({ ...(tex ?? {}), ...patch });
  return (
    <div className="texture">
      <FileSelect
        value={tex?.path ?? ""}
        ext=".png,.jpg,.jpeg"
        project={project}
        lang={lang}
        onChange={(p) =>
          onChange(
            p
              ? {
                  ...(tex ?? {}),
                  path: p,
                  color_space: tex?.color_space ?? (srgb ? "srgb" : "linear"),
                  channel: tex?.channel ?? (spec.name === "base_color" ? "rgba" : "rgb"),
                  ...(spec.name === "normal" ? { normal_convention: tex?.normal_convention ?? "opengl" } : {}),
                }
              : null,
          )
        }
      />
      {tex?.path && (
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
          <label className="sub">
            <input type="checkbox" checked={!!tex.invert} onChange={(e) => set({ invert: e.target.checked })} />
            {t(lang, "invert")}
          </label>
        </div>
      )}
    </div>
  );
}

function PathField({ spec, value, lang, project, onChange }: FieldProps) {
  const manifest = spec.name === "pbrgen_manifest";
  return (
    <FileSelect
      value={(value as string) ?? ""}
      ext={manifest ? ".json" : ".glb,.gltf,.obj,.fbx"}
      filter={manifest ? (f) => f.endsWith("_manifest.json") : undefined}
      project={project}
      lang={lang}
      onChange={onChange}
    />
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
      return <input type="checkbox" checked={!!value} onChange={(e) => onChange(e.target.checked)} />;
    case "enum":
      return (
        <select value={String(value)} onChange={(e) => onChange(e.target.value)}>
          {spec.options.map((o) => (
            <option key={o}>{o}</option>
          ))}
        </select>
      );
    case "string":
      return <input value={(value as string) ?? ""} onChange={(e) => onChange(e.target.value)} />;
    case "vec3": {
      const v = (Array.isArray(value) ? value : (spec.default as number[])) as number[];
      return (
        <span className="vec3">
          {[0, 1, 2].map((i) => (
            <NumberInput
              key={i}
              value={num(v[i])}
              slider={false}
              spec={{ kind: "float", min: null, max: null, step: null }}
              onChange={(n) => onChange(v.map((x, j) => (j === i ? n : x)))}
            />
          ))}
        </span>
      );
    }
    case "list":
      if (spec.name.includes("color") && Array.isArray(value) && value.length >= 3)
        return <ColorField value={value as number[]} onChange={onChange} />;
      return <JsonField value={value} onChange={onChange} />;
    case "object":
      return <ObjectField {...props} />;
    case "texture":
      return <TextureField {...props} />;
    case "path":
      return <PathField {...props} />;
  }
}
