// The welcome window: a new tree, a project of this computer, an import, or go on where the user left off; below, ready
// trees to start from and the recent projects. The document stays loaded behind it. It is turned off here or in
// Preferences and reopened from the File menu.
import { ExternalLink, FilePlus2, FolderOpen, History, Import, TreeDeciduous, X } from "lucide-react";
import { Dialog } from "radix-ui";
import { useEffect, useState, type ReactNode } from "react";
import { api, type Draft, type Gallery, type GalleryProject } from "../api";
import { t, type StringKey } from "../i18n";
import { projectStem } from "../projectFile";
import { setPrefs, usePrefs } from "../prefs";
import type { Lang } from "../types";
import { Toggle } from "../ui";

export const DOCS_URL = "https://forge.sims.dev.br/askrgarden/docs/";
export const docsUrl = (lang: Lang, page = "") => DOCS_URL + (lang === "pt" ? "pt-br/" : "") + page;

/** The six starting trees: one textured example of each kind, or its species preset when the examples are missing. */
const MODELS: { id: string; label: StringKey }[] = [
  { id: "english_oak", label: "model_oak" },
  { id: "jacaranda", label: "model_jacaranda" },
  { id: "norway_spruce", label: "model_conifer" },
  { id: "coconut_palm", label: "model_palm" },
  { id: "wild_bush", label: "model_shrub" },
  { id: "bamboo_clump", label: "model_bamboo" },
];

const norm = (p: string) => p.replace(/\\/g, "/").toLowerCase();
const stem = (p: string) => projectStem(p.replace(/\\/g, "/").split("/").pop() ?? p);

function Picture({ src }: { src: string }) {
  const [bad, setBad] = useState(false);
  if (bad) {
    return (
      <span className="welcome-noimage" aria-hidden>
        <TreeDeciduous size={26} />
      </span>
    );
  }
  return <img src={src} alt="" loading="lazy" onError={() => setBad(true)} />;
}

export default function Welcome({
  open,
  lang,
  onClose,
  onNew,
  onOpenFile,
  onOpen,
  onImport,
  onRecover,
  onPreset,
  onTemplates,
  onProjects,
  onExamples,
}: {
  open: boolean;
  lang: Lang;
  onClose: () => void;
  onNew: () => void;
  onOpenFile: () => void;
  onOpen: (path: string) => void;
  onImport: () => void;
  onRecover: () => void;
  onPreset: (preset: string) => void;
  onTemplates: () => void;
  onProjects: () => void;
  onExamples: () => void;
}) {
  const T = (k: StringKey) => t(lang, k);
  const { welcome, recent } = usePrefs();
  const [data, setData] = useState<Gallery | null>(null);
  const [draft, setDraft] = useState<Draft>({ exists: false });
  useEffect(() => {
    if (!open) return;
    api.gallery().then(setData, () => setData(null));
    api.draft().then(setDraft, () => setDraft({ exists: false }));
  }, [open]);

  const all: GalleryProject[] = data ? [...data.projects, ...data.examples] : [];
  const byPath = new Map(all.map((p) => [norm(p.path), p]));
  const last = recent[0];
  const lastName = last ? (byPath.get(norm(last))?.name ?? stem(last)) : "";
  const when = draft.saved ? new Date(draft.saved * 1000).toLocaleString(lang === "pt" ? "pt-BR" : "en", { dateStyle: "short", timeStyle: "short" }) : "";

  const square = (id: string, icon: ReactNode, title: string, help: string, run: () => void, disabled = false) => (
    <button type="button" data-welcome={id} onClick={run} disabled={disabled}>
      {icon}
      <span>{title}</span>
      <small>{help}</small>
    </button>
  );

  return (
    <Dialog.Root open={open} onOpenChange={(o) => !o && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="modal-back" />
        <Dialog.Content className="modal welcome" data-dialog="welcome" aria-describedby={undefined}>
          <header>
            <img src="/brand/askrgarden-icon.png" alt="" draggable={false} />
            <div>
              <Dialog.Title>AskrGarden</Dialog.Title>
              <p className="muted">{T("slogan")}</p>
            </div>
            <Dialog.Close asChild>
              <button type="button" className="icon-btn" aria-label={T("close")} data-welcome="close">
                <X size={16} />
              </button>
            </Dialog.Close>
          </header>
          <div className="welcome-body">
            <div className="welcome-squares">
              {square("new", <FilePlus2 />, T("welcomeNew"), T("welcomeNewHelp"), onNew)}
              {square("open", <FolderOpen />, T("welcomeOpen"), T("welcomeOpenHelp"), onOpenFile)}
              {square("import", <Import />, T("importFile"), T("welcomeImportHelp"), onImport)}
              {square("continue", <History />, T("welcomeContinue"), last ? `${lastName}, ${T("welcomeContinueHelp")}` : T("welcomeNoRecent"), () => onOpen(last), !last)}
            </div>
            <h3>
              {T("welcomeModels")}
              <button type="button" className="ghost" data-welcome="templates" onClick={onTemplates}>
                {T("welcomeAllModels")}
              </button>
            </h3>
            <div className="welcome-cards">
              {MODELS.map((m) => {
                const sample = all.find((p) => p.file && stem(p.path) === m.id && !p.error);
                return (
                  <button type="button" key={m.id} data-model={m.id} onClick={() => (sample ? onOpen(sample.path) : onPreset(m.id))}>
                    {data ? <Picture src={sample ? api.thumbUrl(sample.path, sample.modified) : api.presetThumbUrl(m.id)} /> : <span className="welcome-noimage" aria-hidden />}
                    <span>{T(m.label)}</span>
                  </button>
                );
              })}
            </div>
            {recent.length > 0 && (
              <>
                <h3>
                  {T("welcomeRecent")}
                  <button type="button" className="ghost" data-welcome="projects" onClick={onProjects}>
                    {T("welcomeAllProjects")}
                  </button>
                </h3>
                <div className="welcome-cards">
                  {recent.slice(0, 6).map((path) => {
                    const p = byPath.get(norm(path));
                    return (
                      <button type="button" key={path} data-recent={path} title={path} onClick={() => onOpen(path)}>
                        {data ? <Picture src={api.thumbUrl(path, p?.modified ?? 0)} /> : <span className="welcome-noimage" aria-hidden />}
                        <span>{p?.name ?? stem(path)}</span>
                      </button>
                    );
                  })}
                </div>
              </>
            )}
          </div>
          <footer>
            <Toggle checked={welcome} onChange={(v) => setPrefs({ welcome: v })} label={T("welcomeShow")} data-pref="welcome" />
            <button
              type="button"
              className="ghost"
              data-welcome="recover"
              disabled={!draft.exists}
              title={draft.exists ? `${T("draftKept")} ${when}: ${draft.name || T("unsaved")}` : T("noDraft")}
              onClick={onRecover}
            >
              {T("recoverDraft")}
            </button>
            <button type="button" className="ghost" data-welcome="examples" onClick={onExamples}>
              {T("welcomeExamples")}
            </button>
            <a href={docsUrl(lang, "tutorials/1-autumn-oak/")} target="_blank" rel="noopener noreferrer" data-welcome="tutorials">
              {T("welcomeTutorials")} <ExternalLink size={12} />
            </a>
          </footer>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
