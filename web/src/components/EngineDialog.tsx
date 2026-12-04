// File > Install engine support: copy the Unity / Godot / Unreal package into a project or folder, or save it as a zip.
// The server does the work (POST /api/engine-package, treegen/engines.py); this only collects the three choices.
import { FolderOpen, PackageCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type EngineInfo, type EngineInstall } from "../api";
import { t } from "../i18n";
import type { Lang } from "../types";
import { Modal, Spinner, Toggle, toast } from "../ui";
import { pickPath } from "./FileDialog";

let lastDest = ""; // remembered while the page lives, so a second engine goes to the same project

export default function EngineDialog({ open, library, lang, onClose }: { open: boolean; library: string; lang: Lang; onClose: () => void }) {
  const [engines, setEngines] = useState<EngineInfo[] | null>(null);
  const [engine, setEngine] = useState("");
  const [dest, setDest] = useState(lastDest);
  const [zip, setZip] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<EngineInstall | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setResult(null);
    setError(null);
    api
      .engines()
      .then((r) => {
        setEngines(r.engines);
        setEngine((cur) => (r.engines.some((e) => e.id === cur && e.available) ? cur : (r.engines.find((e) => e.available)?.id ?? "")));
      })
      .catch((e) => setError((e as Error).message));
  }, [open]);

  const run = async () => {
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const r = await api.installEngine(engine, dest.trim(), zip);
      lastDest = dest.trim();
      setResult(r);
      toast(t(lang, "engineDone"), "ok");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const anyAvailable = !!engines?.some((e) => e.available);
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t(lang, "engineInstall")}
      name="engines"
      footer={
        <>
          <span className="spacer" />
          <button type="button" onClick={onClose}>
            {t(lang, "close")}
          </button>
          <button type="button" className="primary" disabled={busy || !engine || !dest.trim()} onClick={run} data-engines="run">
            {busy ? <Spinner /> : <PackageCheck size={14} />} {busy ? t(lang, "engineInstalling") : zip ? t(lang, "engineRunZip") : t(lang, "engineRun")}
          </button>
        </>
      }
    >
      <p className="muted">{t(lang, "engineIntro")}</p>
      <h4 className="form-title">{t(lang, "engineWhich")}</h4>
      {engines === null && !error && <Spinner />}
      {engines && !anyAvailable && <p className="warn-line">{t(lang, "engineNone")}</p>}
      <div className="format-cards" data-engines="list">
        {(engines ?? []).map((e) => (
          <label key={e.id} className={`format-card${engine === e.id ? " on" : ""}${e.available ? "" : " disabled"}`} data-engine={e.id} data-available={String(e.available)} title={e.available ? undefined : t(lang, "engineMissing")}>
            <input type="radio" name="engine" value={e.id} checked={engine === e.id} disabled={!e.available} onChange={() => setEngine(e.id)} />
            <strong>{e.title}</strong>
            <small>{e.available ? e.project_path : t(lang, "engineMissing")}</small>
          </label>
        ))}
      </div>

      <h4 className="form-title">{zip ? t(lang, "engineDestZip") : t(lang, "engineDest")}</h4>
      <label className="block">
        <span className="path-row">
          <input value={dest} onChange={(e) => setDest(e.target.value)} placeholder={library} data-engines="dest" spellCheck={false} />
          <button
            type="button"
            data-engines="browse"
            onClick={async () => {
              const p = await pickPath({ mode: "folder", title: zip ? t(lang, "engineDestZip") : t(lang, "engineDest"), dir: dest.trim() || library });
              if (p) setDest(p);
            }}
          >
            <FolderOpen size={14} /> {t(lang, "chooseFolder")}
          </button>
        </span>
      </label>
      {!zip && <p className="muted small">{t(lang, "engineDestHelp")}</p>}
      <div className="form-row">
        <Toggle checked={zip} onChange={setZip} label={t(lang, "engineAsZip")} data-engines="zip" />
        <span className="muted">{t(lang, "engineAsZipHelp")}</span>
      </div>

      {error && <p className="error-line" data-engines="error">{error}</p>}
      {result && (
        <div className="export-result" data-engines-result={result.mode}>
          <h4>
            <PackageCheck size={15} /> {t(lang, "engineWrote")} <code>{result.path}</code>
          </h4>
          <p className="muted small">
            {result.files} {t(lang, "engineFiles")} ·{" "}
            {result.mode === "zip" ? t(lang, "engineZipMade") : result.detected_project ? t(lang, "engineProject") : t(lang, "engineNoProject")}
          </p>
          <p>
            <strong>{t(lang, "engineNext")}:</strong> {result.hint}
          </p>
          {result.mode !== "zip" && (
            <button type="button" className="ghost" data-engines="reveal" onClick={() => api.reveal(result.path).catch((e) => toast((e as Error).message, "error"))}>
              <FolderOpen size={14} /> {t(lang, "openFolder")}
            </button>
          )}
        </div>
      )}
    </Modal>
  );
}
