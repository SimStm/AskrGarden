// "Make with PBrokkR…": makes a texture set from a photo with PBrokkR (the sibling texture generator, PBRGenerator) and
// binds it to a PBR material. The editor never runs PBrokkR itself: the server does (POST /api/pbrgen/run); this
// dialog only collects the inputs, shows the progress the server reports (GET /api/pbrgen) and the error if any.
// Format and limits: knowledge/product/pbrokkr-integration.md.
import { FolderOpen, ImagePlus } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api, PbrgenRunError, type PbrgenOption, type PbrgenStatus } from "../api";
import { t, type StringKey } from "../i18n";
import { invalidateFiles } from "./Fields";
import { packParams, toastPackApplied } from "../texpack";
import type { Lang } from "../types";
import { Modal, Segmented, Spinner, toast } from "../ui";
import { pickPath } from "./FileDialog";

const stemOf = (name: string) => name.replace(/\.[^.]+$/, "").replace(/[^A-Za-z0-9._-]+/g, "_").replace(/^[._]+/, "") || "material";
const k = (lang: Lang, key: string) => t(lang, key as StringKey);

export default function PbrgenDialog({
  open,
  onClose,
  nodeId,
  lang,
  project,
  onParams,
}: {
  open: boolean;
  onClose: () => void;
  nodeId: string;
  lang: Lang;
  project: string | null;
  onParams: (id: string, patch: Record<string, unknown>) => void;
}) {
  const [status, setStatus] = useState<PbrgenStatus | null>(null);
  const [options, setOptions] = useState<PbrgenOption[]>([]);
  const [presets, setPresets] = useState<string[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [inputKind, setInputKind] = useState("photo");
  const [kind, setKind] = useState("bark");
  const [name, setName] = useState("");
  const [preset, setPreset] = useState("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<"" | "upload" | "run">("");
  const [error, setError] = useState<string | null>(null);
  const [log, setLog] = useState("");
  const [job, setJob] = useState<PbrgenStatus["job"]>(null);
  const [folder, setFolder] = useState("");
  const input = useRef<HTMLInputElement>(null);

  const refresh = async () => {
    try {
      const s = await api.pbrgenStatus();
      setStatus(s);
      if (s.found) {
        const o = await api.pbrgenOptions();
        setOptions(o.options);
        setPresets(o.presets);
      }
      return s;
    } catch (e) {
      setError((e as Error).message);
      return null;
    }
  };

  useEffect(() => {
    if (!open) return;
    setError(null);
    setLog("");
    void refresh();
    api.settings().then((c) => setFolder(c.pbrgen), () => undefined);
  }, [open]);

  // progress: ask the server what the running job printed
  useEffect(() => {
    if (busy !== "run") {
      setJob(null);
      return;
    }
    const timer = window.setInterval(() => {
      api.pbrgenStatus().then((s) => setJob(s.job ?? null), () => undefined);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [busy]);

  const saveFolder = async (path: string) => {
    try {
      const c = await api.setPbrgen(path);
      setFolder(c.pbrgen);
      setStatus(c.pbrgen_status);
      setError(null);
      await refresh();
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };

  const choose = (f: File | undefined) => {
    if (!f) return;
    setFile(f);
    setName((n) => n || stemOf(f.name));
  };

  const run = async () => {
    if (!file) return;
    setError(null);
    setLog("");
    try {
      setBusy("upload");
      const up = await api.upload(file, file.name, project, "photo");
      invalidateFiles();
      setBusy("run");
      const opts: Record<string, unknown> = {};
      for (const o of options) {
        const v = (values[o.key] ?? "").trim();
        if (v) opts[o.key] = o.type === "str" ? v : Number(v);
      }
      const pack = await api.pbrgenRun({ project, source: up.path, kind, input_kind: inputKind, name: name.trim() || stemOf(file.name), preset: preset || undefined, options: opts });
      invalidateFiles();
      onParams(nodeId, packParams(pack));
      toast(`${t(lang, "pbkDone")} (${pack.seconds} s)`, "ok");
      toastPackApplied(lang, nodeId, pack);
      onClose();
    } catch (e) {
      setError((e as Error).message);
      if (e instanceof PbrgenRunError) setLog(e.log);
    } finally {
      setBusy("");
    }
  };

  const found = status?.found === true;
  const lastLines = job?.tail ? job.tail.split("\n").slice(-4).join("\n") : "";
  return (
    <Modal
      open={open}
      onClose={() => busy === "" && onClose()}
      title={t(lang, "pbkTitle")}
      name="pbrgen"
      footer={
        <>
          <span className="spacer" />
          <button type="button" onClick={onClose} disabled={busy !== ""} data-pbrgen="cancel">
            {t(lang, "cancel")}
          </button>
          <button type="button" className="primary" disabled={!found || !file || busy !== ""} onClick={() => void run()} data-pbrgen="run">
            {busy !== "" ? <Spinner size={12} /> : null} {busy === "run" ? t(lang, "pbkRunning") : t(lang, "pbkRun")}
          </button>
        </>
      }
    >
      {status === null && !error && (
        <p className="muted">
          <Spinner size={12} />
        </p>
      )}
      {status !== null && !found && (
        <section className="pbk-missing" data-pbrgen="missing" role="alert">
          <p className="error-line">{t(lang, "pbkNotFound")}</p>
          {status.error && <p className="muted">{status.error}</p>}
          <p className="muted">
            {t(lang, "pbkHowTo")} <code>{status.env}</code>.
          </p>
        </section>
      )}
      <div className="block">
        <span>{t(lang, "pbkFolder")}</span>
        <span className="path-row">
          <code className="path-box" data-pbrgen="folder" title={status?.path ?? folder}>
            {folder || status?.path || "—"}
          </code>
          <button
            type="button"
            data-pbrgen="folder-change"
            disabled={busy !== ""}
            onClick={async () => {
              const dir = await pickPath({ mode: "folder", title: t(lang, "pbkFolder"), dir: folder || status?.path || undefined });
              if (dir) void saveFolder(dir);
            }}
          >
            <FolderOpen size={14} /> {t(lang, "changeFolder")}
          </button>
          <button type="button" className="ghost" data-pbrgen="folder-auto" disabled={busy !== "" || !folder} onClick={() => void saveFolder("")}>
            {t(lang, "pbkAuto")}
          </button>
        </span>
        {found && (
          <span className="muted" data-pbrgen="found">
            {t(lang, "pbkFound")} {status?.path}
            {status?.version ? ` (${status.version})` : ""}
          </span>
        )}
      </div>

      {found && (
        <>
          <h4 className="form-title">{t(lang, "pbkImage")}</h4>
          <div className="path-row">
            <button type="button" onClick={() => input.current?.click()} disabled={busy !== ""} data-pbrgen="choose">
              <ImagePlus size={14} /> {t(lang, "pbkChoose")}
            </button>
            <code className="path-box" data-pbrgen="file">
              {file ? file.name : t(lang, "pbkNoImage")}
            </code>
            <input ref={input} type="file" accept="image/*,.tif,.tiff,.tga" hidden data-pbrgen-input onChange={(e) => { choose(e.target.files?.[0]); e.target.value = ""; }} />
          </div>
          <div className="form-row">
            <span>{t(lang, "pbkInputKind")}</span>
            <Segmented name="pbrgen-input" value={inputKind} onChange={setInputKind} options={(status?.input_kinds ?? ["photo"]).map((v) => ({ value: v, label: k(lang, `pbkInput${v}`) }))} />
          </div>
          <div className="form-row">
            <span>{t(lang, "pbkKind")}</span>
            <Segmented name="pbrgen-kind" value={kind} onChange={setKind} options={(status?.kinds ?? ["bark"]).map((v) => ({ value: v, label: k(lang, `pbkKind${v}`) }))} />
          </div>
          <label className="form-row">
            <span>{t(lang, "pbkName")}</span>
            <input value={name} data-pbrgen="name" onChange={(e) => setName(e.target.value)} disabled={busy !== ""} />
          </label>
          {presets.length > 0 && (
            <label className="form-row">
              <span>{t(lang, "pbkPreset")}</span>
              <select value={preset} data-pbrgen="preset" onChange={(e) => setPreset(e.target.value)} disabled={busy !== ""}>
                <option value="">{t(lang, "pbkPresetNone")}</option>
                {presets.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </label>
          )}
          {options.length > 0 && <h4 className="form-title">{t(lang, "pbkOptions")}</h4>}
          {options.map((o) => (
            <label className="form-row" key={o.key} title={(lang === "pt" ? o.help_pt || o.tip_pt : o.help_en || o.tip_en) || o.key}>
              <span>{o.key}</span>
              {o.choices && o.choices.length > 0 ? (
                <select value={values[o.key] ?? ""} data-pbrgen-option={o.key} disabled={busy !== ""} onChange={(e) => setValues((v) => ({ ...v, [o.key]: e.target.value }))}>
                  <option value="">{`${t(lang, "pbkPresetNone")}${o.default != null ? ` ${String(o.default)}` : ""}`}</option>
                  {o.choices.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  type={o.type === "str" ? "text" : "number"}
                  min={o.range?.[0]}
                  max={o.range?.[1]}
                  step={o.type === "int" ? 1 : "any"}
                  placeholder={o.default != null ? String(o.default) : ""}
                  value={values[o.key] ?? ""}
                  data-pbrgen-option={o.key}
                  disabled={busy !== ""}
                  onChange={(e) => setValues((v) => ({ ...v, [o.key]: e.target.value }))}
                />
              )}
            </label>
          ))}
        </>
      )}

      {busy !== "" && (
        <section className="pbk-progress" data-pbrgen="progress" aria-live="polite">
          <p className="muted">
            <Spinner size={12} /> {busy === "upload" ? t(lang, "pbkUploading") : `${t(lang, "pbkRunning")} ${job ? `${Math.round(job.elapsed)}${t(lang, "pbkElapsed")}` : ""} ${t(lang, "pbkSlow")}`}
          </p>
          {lastLines && <pre className="pbk-log">{lastLines}</pre>}
        </section>
      )}
      {error && (
        <section data-pbrgen="error" role="alert">
          <p className="error-line">{error}</p>
          {log && (
            <details>
              <summary>{t(lang, "pbkLog")}</summary>
              <pre className="pbk-log">{log}</pre>
            </details>
          )}
        </section>
      )}
    </Modal>
  );
}
