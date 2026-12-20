// Export, preferences, shortcuts and about dialogs.
import { Download, ExternalLink, FolderOpen, FolderOutput, PackageCheck, Terminal } from "lucide-react";
import { useEffect, useState } from "react";
import { api, type ExportResult, type ServerSettings } from "../api";
import { pickPath } from "./FileDialog";
import { t } from "../i18n";
import { resetPrefs, setPrefs, usePrefs, type Prefs } from "../prefs";
import type { Lang, TreeDoc } from "../types";
import { Modal, Segmented, Spinner, Toggle, toast } from "../ui";
import type { Command } from "./Shell";

const FORMATS: { id: string; label: string; note: "fmtGlb" | "fmtGltf" | "fmtFbx" | "fmtObj" | "fmtUsda" | "fmtSpm" }[] = [
  { id: "glb", label: "GLB", note: "fmtGlb" },
  { id: "gltf", label: "glTF", note: "fmtGltf" },
  { id: "fbx", label: "FBX", note: "fmtFbx" },
  { id: "obj", label: "OBJ", note: "fmtObj" },
  { id: "usda", label: "USD", note: "fmtUsda" },
  { id: "spm", label: "SpeedTree", note: "fmtSpm" },
];

const kb = (n: number) => (n > 1048576 ? `${(n / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);

/** N vertical planes crossed at the stem, seen from above. */
function CardIcon({ planes }: { planes: number }) {
  return (
    <svg width={14} height={14} viewBox="-8 -8 16 16" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" aria-hidden>
      {Array.from({ length: planes }, (_, i) => {
        const a = (Math.PI * i) / planes;
        return <line key={i} x1={-6.5 * Math.cos(a)} y1={-6.5 * Math.sin(a)} x2={6.5 * Math.cos(a)} y2={6.5 * Math.sin(a)} />;
      })}
    </svg>
  );
}

export function ExportDialog({ open, doc, path, library, lang, onClose, onBusy }: { open: boolean; doc: TreeDoc; path: string | null; library: string; lang: Lang; onClose: () => void; onBusy: (text: string | null) => void }) {
  const slug = [...(doc.name || "tree")].map((ch) => (/[\p{L}\p{N}_-]/u.test(ch) ? ch : "_")).join("").toLowerCase();
  const defaultDir = `${library.replace(/\/$/, "")}/exports/${slug}`;
  const o = usePrefs().export;
  const set = (patch: Partial<Prefs["export"]>) => setPrefs((p) => ({ export: { ...p.export, ...patch } }));
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ExportResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const formats = o.formats.filter((f) => FORMATS.some((x) => x.id === f));
  // "Include impostor" starts on when the output node asks for it or it was on in the last export
  const nodeImpostor = doc.graph.nodes.some((n) => n.type === "tree_output" && !!(n.params.impostor as { enabled?: boolean } | undefined)?.enabled);
  const [impChoice, setImpChoice] = useState<boolean | null>(null);
  const withImpostor = o.textures && !(o.cards && o.cardsOnly) && (impChoice ?? (nodeImpostor || o.impostor));
  // SpeedTree write-back: only for a tree imported from a .spm, and it overwrites that file, so it always starts off
  const spmOriginal = typeof doc.source?.spm?.original === "string" ? doc.source.spm.original : "";
  const canWriteBack = formats.includes("spm") && !!spmOriginal;
  const [writeBack, setWriteBack] = useState(false);
  useEffect(() => {
    if (!open || !canWriteBack) setWriteBack(false);
  }, [open, canWriteBack]);
  const spmWriteBack = canWriteBack && writeBack;
  const cli =
    `askrgarden-cli export "${path ?? "<project>.treegen.json"}" -f ${formats.join(",") || "glb"}` +
    (o.delivery === "folder" ? ` -o "${o.outDir || defaultDir}"` : "") +
    (spmWriteBack ? " --spm-write-back" : "") +
    (o.textures ? "" : " --no-textures") +
    (o.textures && o.atlas ? " --atlas" : "") +
    (withImpostor && !nodeImpostor ? " --impostor" : "") +
    (o.textures && o.cards ? ` --cards ${o.cards} --card-px ${o.cardPx}${o.cardsOnly ? " --cards-only" : ""}${o.cardBack ? " --card-back render" : ""}` : "");

  const run = async () => {
    setBusy(true);
    setError(null);
    setResult(null);
    onBusy(t(lang, "exporting"));
    try {
      const r = await api.exportTree(doc, path, { ...o, formats, impostor: withImpostor, spm_write_back: spmWriteBack });
      setResult(r);
      if (r.delivery === "download" && r.download && r.filename) {
        const a = document.createElement("a");
        a.href = api.downloadUrl(r.download, r.filename);
        a.download = r.filename;
        document.body.appendChild(a);
        a.click();
        a.remove();
      }
      toast(t(lang, "exported"), "ok");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      onBusy(null);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t(lang, "export")}
      wide="lg"
      name="export"
      footer={
        <>
          <button
            type="button"
            className="ghost"
            title={cli}
            data-export="cli"
            onClick={() => navigator.clipboard?.writeText(cli).then(() => toast(`${t(lang, "copied")}: ${cli}`), () => toast(cli))}
          >
            <Terminal size={14} /> {t(lang, "copyCli")}
          </button>
          <span className="spacer" />
          <button type="button" onClick={onClose}>
            {t(lang, "close")}
          </button>
          <button type="button" className="primary" disabled={busy || !formats.length} onClick={run} data-export="run">
            {busy ? <Spinner /> : o.delivery === "download" ? <Download size={14} /> : <FolderOutput size={14} />}
            {busy ? t(lang, "exporting") : o.delivery === "download" ? t(lang, "exportDownload") : t(lang, "exportToFolder")}
          </button>
        </>
      }
    >
      <h4 className="form-title">{t(lang, "formats")}</h4>
      <div className="format-cards cols-3">
        {FORMATS.map((f) => {
          const on = formats.includes(f.id);
          return (
            <label key={f.id} className={`format-card${on ? " on" : ""}`} data-format={f.id}>
              <input type="checkbox" checked={on} onChange={(e) => set({ formats: e.target.checked ? [...formats, f.id] : formats.filter((x) => x !== f.id) })} />
              <strong>{f.label}</strong>
              <small>{t(lang, f.note)}</small>
            </label>
          );
        })}
      </div>

      {canWriteBack && (
        <div className={`spm-writeback${spmWriteBack ? " on" : ""}`} data-export="spm-box">
          <Toggle checked={spmWriteBack} onChange={setWriteBack} label={t(lang, "spmWriteBack")} data-export="spm-writeback" />
          <p className={spmWriteBack ? "warn-line" : "muted"} data-export="spm-writeback-note">
            {spmWriteBack ? `⚠ ${t(lang, "spmWriteBackWarning")}` : t(lang, "spmWriteBackHelp")}
          </p>
          <p className="muted spm-orig">
            {t(lang, "spmOriginalFile")}: <code>{spmOriginal}</code>
          </p>
        </div>
      )}

      <h4 className="form-title">{t(lang, "destination")}</h4>
      <Segmented
        name="delivery"
        value={o.delivery}
        onChange={(v) => set({ delivery: v })}
        options={[
          { value: "download", label: <><Download size={13} /> {t(lang, "deliveryDownload")}</> },
          { value: "folder", label: <><FolderOutput size={13} /> {t(lang, "deliveryFolder")}</> },
        ]}
      />
      {o.delivery === "folder" ? (
        <label className="block">
          {t(lang, "folder")}
          <span className="path-row">
            <input value={o.outDir} onChange={(e) => set({ outDir: e.target.value })} placeholder={defaultDir} data-export="folder" spellCheck={false} />
            <button
              type="button"
              data-export="browse"
              onClick={async () => {
                const p = await pickPath({ mode: "folder", native: true, title: t(lang, "destination"), dir: o.outDir || `${library}/exports` });
                if (p) set({ outDir: p });
              }}
            >
              <FolderOpen size={14} /> {t(lang, "chooseFolder")}
            </button>
          </span>
        </label>
      ) : (
        <div className="form-row">
          <span>{t(lang, "archive")}</span>
          <Segmented
            name="archive"
            value={o.archive}
            onChange={(v) => set({ archive: v })}
            options={[
              { value: "auto", label: t(lang, "archiveAuto"), title: t(lang, "archiveAutoHelp") },
              { value: "zip", label: t(lang, "archiveZip") },
            ]}
          />
        </div>
      )}
      <div className="form-row">
        <Toggle checked={o.textures} onChange={(v) => set({ textures: v })} label={t(lang, "withTextures")} data-export="textures" />
        <span className="muted">{o.textures ? t(lang, "withTexturesHelp") : t(lang, "noTexturesHelp")}</span>
      </div>
      {o.textures && (
        <>
          <div className="form-row">
            <Toggle
              checked={withImpostor}
              onChange={(v) => {
                setImpChoice(v);
                set({ impostor: v });
              }}
              label={t(lang, "withImpostor")}
              data-export="impostor"
            />
            <span className="muted">{t(lang, "withImpostorHelp")}</span>
          </div>
          <div className="form-row">
            <span>{t(lang, "textureLayout")}</span>
            <Segmented
              name="atlas"
              value={o.atlas ? "atlas" : "files"}
              onChange={(v) => set({ atlas: v === "atlas" })}
              options={[
                { value: "files", label: t(lang, "layoutFiles"), title: t(lang, "layoutFilesHelp") },
                { value: "atlas", label: t(lang, "layoutAtlas"), title: t(lang, "layoutAtlasHelp") },
              ]}
            />
            <span className="muted">{o.atlas ? t(lang, "layoutAtlasHelp") : t(lang, "layoutFilesHelp")}</span>
          </div>

          <h4 className="form-title">{t(lang, "vegCards")}</h4>
          <div className="form-row">
            <Segmented
              name="cards"
              value={String(o.cards)}
              onChange={(v) => set({ cards: +v })}
              options={[
                { value: "0", label: t(lang, "cardsNone") },
                { value: "1", label: <><CardIcon planes={1} /> 1</>, title: t(lang, "cards1") },
                { value: "2", label: <><CardIcon planes={2} /> X</>, title: t(lang, "cards2") },
                { value: "3", label: <><CardIcon planes={3} /> 3</>, title: t(lang, "cards3") },
                { value: "4", label: <><CardIcon planes={4} /> 4</>, title: t(lang, "cards4") },
              ]}
            />
            {o.cards > 0 && (
              <>
                <select value={o.cardPx} onChange={(e) => set({ cardPx: +e.target.value })} title={t(lang, "cardPx")} data-export="card-px">
                  {[256, 512, 1024, 2048].map((px) => (
                    <option key={px} value={px}>
                      {px} px
                    </option>
                  ))}
                </select>
                <Toggle checked={o.cardsOnly} onChange={(v) => set({ cardsOnly: v })} label={t(lang, "cardsOnly")} data-export="cards-only" />
                <Toggle checked={o.cardBack} onChange={(v) => set({ cardBack: v })} label={<span title={t(lang, "cardBackHelp")}>{t(lang, "cardBack")}</span>} data-export="card-back" />
              </>
            )}
          </div>
          <p className="muted small">{t(lang, "vegCardsHelp")}</p>
        </>
      )}

      {error && <p className="error-line">{error}</p>}
      {result && (
        <div className="export-result" data-export-result={result.delivery}>
          <h4>
            <PackageCheck size={15} />{" "}
            {result.delivery === "download"
              ? `${result.filename} · ${kb(result.bytes ?? 0)}`
              : result.out_dir
                ? `${t(lang, "exportedTo")} ${result.out_dir}`
                : t(lang, "exported")}
          </h4>
          {result.delivery === "folder" && result.out_dir && (
            <button type="button" className="ghost" data-export="reveal" onClick={() => api.reveal(result.out_dir!).catch((e) => toast((e as Error).message, "error"))}>
              <FolderOpen size={14} /> {t(lang, "openFolder")}
            </button>
          )}
          {result.delivery === "download" && result.download && result.filename && (
            <a className="link" href={api.downloadUrl(result.download, result.filename)} download={result.filename}>
              {t(lang, "downloadAgain")}
            </a>
          )}
          <ul>
            {result.files.map((f) => (
              <li key={f}>
                <code>{f}</code>
              </li>
            ))}
          </ul>
          {result.warnings.map((w, i) => (
            <p key={i} className="warn-line">
              ⚠ {w.message}
            </p>
          ))}
        </div>
      )}
    </Modal>
  );
}

export function PrefsDialog({ open, lang, onClose, onResetLayout, onLibrary }: { open: boolean; lang: Lang; onClose: () => void; onResetLayout: () => void; onLibrary: (library: string) => void }) {
  const p = usePrefs();
  const [cfg, setCfg] = useState<ServerSettings | null>(null);
  useEffect(() => {
    if (open) api.settings().then(setCfg, () => setCfg(null));
  }, [open]);
  const setLibrary = async (path: string) => {
    try {
      const r = await api.setLibrary(path);
      setCfg(r);
      onLibrary(r.library);
      toast(`${t(lang, "folderChanged")}: ${r.library}`, "ok");
    } catch (e) {
      toast((e as Error).message, "error");
    }
  };
  const g = (patch: Partial<Prefs["graph"]>) => setPrefs((x) => ({ graph: { ...x.graph, ...patch } }));
  const i = (patch: Partial<Prefs["inspector"]>) => setPrefs((x) => ({ inspector: { ...x.inspector, ...patch } }));
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t(lang, "preferences")}
      wide="lg"
      name="prefs"
      footer={
        <>
          <button
            type="button"
            className="ghost"
            data-prefs="reset"
            onClick={() => {
              resetPrefs();
              onResetLayout();
              toast(t(lang, "prefsReset"));
            }}
          >
            {t(lang, "resetAll")}
          </button>
          <span className="spacer" />
          <span className="muted">{t(lang, "prefsSaved")}</span>
          <button type="button" className="primary" onClick={onClose}>
            {t(lang, "close")}
          </button>
        </>
      }
    >
      <div className="prefs-grid">
        <section className="prefs-wide">
          <h4 className="form-title">{t(lang, "prefsFiles")}</h4>
          <div className="block">
            <span>
              {t(lang, "defaultFolder")}. {t(lang, "defaultFolderHelp")}
            </span>
            <span className="path-row">
              <code className="path-box" data-pref="library" title={cfg?.library}>
                {cfg?.library ?? "…"}
              </code>
              <button
                type="button"
                data-pref="library-change"
                disabled={!cfg}
                onClick={async () => {
                  const dir = await pickPath({ mode: "folder", title: t(lang, "defaultFolder"), dir: cfg?.library });
                  if (dir) void setLibrary(dir);
                }}
              >
                <FolderOpen size={14} /> {t(lang, "changeFolder")}
              </button>
              <button type="button" className="ghost" data-pref="library-default" disabled={!cfg || cfg.library === cfg.library_default} onClick={() => void setLibrary("")}>
                {t(lang, "useDefault")}
              </button>
              <button type="button" className="ghost" disabled={!cfg?.library_exists} onClick={() => cfg && api.reveal(cfg.library).catch((e) => toast((e as Error).message, "error"))}>
                {t(lang, "openFolder")}
              </button>
            </span>
          </div>
          <div className="block">
            <span>
              {t(lang, "pbkLocation")}. {t(lang, "pbkLocationHelp")}
            </span>
            <span className="path-row">
              <code className="path-box" data-pref="pbrgen" title={cfg?.pbrgen_status.path ?? ""}>
                {cfg ? cfg.pbrgen || cfg.pbrgen_status.path || "—" : "…"}
              </code>
              <button
                type="button"
                data-pref="pbrgen-change"
                disabled={!cfg}
                onClick={async () => {
                  const dir = await pickPath({ mode: "folder", title: t(lang, "pbkFolder"), dir: cfg?.pbrgen || cfg?.pbrgen_status.path || undefined });
                  if (!dir) return;
                  try {
                    setCfg(await api.setPbrgen(dir));
                  } catch (e) {
                    toast((e as Error).message, "error");
                  }
                }}
              >
                <FolderOpen size={14} /> {t(lang, "changeFolder")}
              </button>
              <button
                type="button"
                className="ghost"
                data-pref="pbrgen-auto"
                disabled={!cfg?.pbrgen}
                onClick={() => api.setPbrgen("").then(setCfg, (e) => toast((e as Error).message, "error"))}
              >
                {t(lang, "pbkAuto")}
              </button>
              {cfg && !cfg.pbrgen_status.found && <span className="error-line">{cfg.pbrgen_status.error ?? t(lang, "pbkNotFound")}</span>}
            </span>
          </div>
        </section>
        <section>
          <h4 className="form-title">{t(lang, "prefsGeneral")}</h4>
          <div className="form-row">
            <span>{t(lang, "language")}</span>
            <Segmented name="lang" value={p.lang} onChange={(v) => setPrefs({ lang: v })} options={[{ value: "pt", label: "Português" }, { value: "en", label: "English" }]} />
          </div>
          <div className="form-row">
            <span>{t(lang, "theme")}</span>
            <Segmented
              name="theme"
              value={p.theme}
              onChange={(v) => setPrefs({ theme: v })}
              options={[
                { value: "dark", label: t(lang, "themeDark") },
                { value: "light", label: t(lang, "themeLight") },
                { value: "system", label: t(lang, "themeSystem") },
              ]}
            />
          </div>
          <div className="form-row">
            <span>{t(lang, "accent")}</span>
            <div className="accents">
              {(["green", "blue", "amber", "violet"] as const).map((a) => (
                <button key={a} type="button" className={`accent-dot a-${a}${p.accent === a ? " on" : ""}`} aria-label={a} data-accent={a} onClick={() => setPrefs({ accent: a })} />
              ))}
            </div>
          </div>
          <div className="form-row">
            <span>{t(lang, "density")}</span>
            <Segmented
              name="density"
              value={p.density}
              onChange={(v) => setPrefs({ density: v })}
              options={[
                { value: "comfortable", label: t(lang, "densityComfortable") },
                { value: "compact", label: t(lang, "densityCompact") },
              ]}
            />
          </div>
          <Toggle checked={p.autosave} onChange={(v) => setPrefs({ autosave: v })} label={t(lang, "autosave")} data-pref="autosave" />
          <Toggle checked={p.confirmUnsaved} onChange={(v) => setPrefs({ confirmUnsaved: v })} label={t(lang, "confirmUnsaved")} data-pref="confirmUnsaved" />
          <label className="form-row">
            <span>{t(lang, "rebuildDelay")}</span>
            <input type="range" min={0} max={1000} step={50} value={p.rebuildDelay} onChange={(e) => setPrefs({ rebuildDelay: +e.target.value })} />
            <code>{p.rebuildDelay} ms</code>
          </label>
          <Toggle checked={p.livePreview} onChange={(v) => setPrefs({ livePreview: v })} label={t(lang, "livePreview")} data-pref="livePreview" />
        </section>
        <section>
          <h4 className="form-title">{t(lang, "prefsGraph")}</h4>
          <Toggle checked={p.graph.snap} onChange={(v) => g({ snap: v })} label={t(lang, "snapGrid")} data-pref="snap" />
          <Toggle checked={p.graph.minimap} onChange={(v) => g({ minimap: v })} label={t(lang, "minimap")} data-pref="minimap" />
          <Toggle checked={p.graph.previews} onChange={(v) => g({ previews: v })} label={t(lang, "nodePreviews")} data-pref="previews" />
          <Toggle checked={p.graph.animated} onChange={(v) => g({ animated: v })} label={t(lang, "animatedEdges")} data-pref="animated" />
          <div className="form-row">
            <span>{t(lang, "edgeStyle")}</span>
            <Segmented
              name="edges"
              value={p.graph.edges}
              onChange={(v) => g({ edges: v })}
              options={[
                { value: "bezier", label: t(lang, "edgeBezier") },
                { value: "smoothstep", label: t(lang, "edgeStep") },
                { value: "straight", label: t(lang, "edgeStraight") },
              ]}
            />
          </div>
          <div className="form-row">
            <span>{t(lang, "graphBackground")}</span>
            <Segmented
              name="graphbg"
              value={p.graph.background}
              onChange={(v) => g({ background: v })}
              options={[
                { value: "dots", label: "⋯" },
                { value: "lines", label: "▦" },
                { value: "cross", label: "＋" },
                { value: "none", label: "∅" },
              ]}
            />
          </div>
          <h4 className="form-title">{t(lang, "inspector")}</h4>
          <Toggle checked={p.inspector.inlineHelp} onChange={(v) => i({ inlineHelp: v })} label={t(lang, "inlineHelp")} data-pref="inlineHelp" />
          <Toggle checked={p.inspector.showKeys} onChange={(v) => i({ showKeys: v })} label={t(lang, "showKeys")} data-pref="showKeys" />
          <h4 className="form-title">{t(lang, "layout")}</h4>
          <button type="button" onClick={onResetLayout} data-prefs="reset-layout">
            {t(lang, "resetLayout")}
          </button>
        </section>
      </div>
    </Modal>
  );
}

export function ShortcutsDialog({ open, lang, onClose, commands }: { open: boolean; lang: Lang; onClose: () => void; commands: Command[] }) {
  const groups = [...new Set(commands.filter((c) => c.shortcut).map((c) => c.group))];
  const mouse: [string, "mousePan" | "mouseBox" | "mouseMulti" | "mouseContext" | "mouseTab" | "mouseScrub" | "mouseOrbit"][] = [
    ["Drag", "mousePan"],
    ["Shift + Drag", "mouseBox"],
    ["Ctrl / Shift + Click", "mouseMulti"],
    ["Right click", "mouseContext"],
    ["Drag a tab", "mouseTab"],
    ["Drag X · Y · Z", "mouseScrub"],
    ["Drag in 3D", "mouseOrbit"],
  ];
  return (
    <Modal open={open} onClose={onClose} title={t(lang, "shortcuts")} wide="lg" name="shortcuts">
      <div className="shortcut-cols">
        {groups.map((g) => (
          <section key={g}>
            <h4 className="form-title">{g}</h4>
            <dl className="shortcuts">
              {commands
                .filter((c) => c.group === g && c.shortcut)
                .map((c) => (
                  <div key={c.id}>
                    <dt>{c.label}</dt>
                    <dd>
                      <kbd>{c.shortcut}</kbd>
                    </dd>
                  </div>
                ))}
            </dl>
          </section>
        ))}
        <section>
          <h4 className="form-title">{t(lang, "mouse")}</h4>
          <dl className="shortcuts">
            {mouse.map(([k, v]) => (
              <div key={k}>
                <dt>{t(lang, v)}</dt>
                <dd>
                  <kbd>{k}</kbd>
                </dd>
              </div>
            ))}
          </dl>
        </section>
      </div>
    </Modal>
  );
}

const CREATOR = {
  name: "Lucas Sims",
  links: [
    { label: "sims.dev.br", href: "https://sims.dev.br" },
    { label: "github.com/simstm", href: "https://github.com/simstm" },
  ],
};

export function AboutDialog({ open, lang, onClose, version, root }: { open: boolean; lang: Lang; onClose: () => void; version: string; root: string }) {
  return (
    <Modal open={open} onClose={onClose} title={t(lang, "about")} name="about">
      <div className="about">
        <div className="about-head">
          <img className="about-logo" src="/brand/askrgarden-logo.png" alt="AskrGarden" draggable={false} />
          <p className="about-slogan">{t(lang, "slogan")}</p>
        </div>
        <p>{t(lang, "aboutText")}</p>
        <p className="muted">{t(lang, "aboutOffline")}</p>
        <section>
          <h4>{t(lang, "aboutName")}</h4>
          <p>{t(lang, "aboutOrigin")}</p>
          <p>{t(lang, "aboutOrigin2")}</p>
        </section>
        <section className="about-creator" data-about="creator">
          <h4>{t(lang, "aboutCreator")}</h4>
          <p>
            <strong>{CREATOR.name}</strong>
          </p>
          <div className="about-links">
            {CREATOR.links.map((l) => (
              <a key={l.href} href={l.href} target="_blank" rel="noopener noreferrer">
                <ExternalLink size={12} />
                {l.label}
              </a>
            ))}
          </div>
          <a className="about-logos" href="https://sims.dev.br" target="_blank" rel="noopener noreferrer" aria-label="Sims.dev">
            <img className="square" src="/brand/simsdev-new-logo-square-750.png" alt="" draggable={false} />
            <img src="/brand/simsdev-new-logo-text.png" alt="Sims.dev" draggable={false} />
          </a>
        </section>
        <p className="muted about-meta">
          AskrGarden {version}
          <br />
          {t(lang, "workingFolder")}: <code>{root}</code>
        </p>
      </div>
    </Modal>
  );
}
