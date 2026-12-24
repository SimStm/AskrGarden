// "Save tree" dialog: a new tree or an example is filed in the library as <kind>/<category>/<name>.askrgarden.
// The kind (tree, bush, grass) is guessed from the document, the category is a combobox over the folders that exist
// plus suggestions (a new name creates its folder on save), and "Other folder…" opens the free file dialog.
import { useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { api, type LibraryInfo, type LibraryKind } from "../api";
import { getPrefs } from "../prefs";
import type { Lang, TreeDoc } from "../types";
import { Modal, Segmented, Spinner, confirmBox } from "../ui";
import { PROJECT_EXT, PROJECT_EXTS, projectStem } from "../projectFile";
import { pickPath } from "./FileDialog";


const S = {
  trees: { pt: "Árvore", en: "Tree" },
  bushes: { pt: "Arbusto", en: "Bush" },
  grass: { pt: "Grama", en: "Grass" },
  name: { pt: "Nome", en: "Name" },
  kind: { pt: "Tipo", en: "Kind" },
  category: { pt: "Categoria", en: "Category" },
  categoryHint: { pt: "Escolha uma pasta ou digite um nome novo para criá-la.", en: "Pick a folder or type a new name to create it." },
  existing: { pt: "Existentes", en: "Existing" },
  suggestions: { pt: "Sugestões", en: "Suggestions" },
  willSave: { pt: "Será salvo em", en: "Will be saved to" },
  exists: { pt: "Já existe uma árvore com este nome aqui: ela será substituída.", en: "A tree with this name already exists here: it will be replaced." },
  other: { pt: "Outra pasta…", en: "Other folder…" },
  cancel: { pt: "Cancelar", en: "Cancel" },
  save: { pt: "Salvar", en: "Save" },
  replaceTitle: { pt: "Substituir o arquivo?", en: "Replace the file?" },
  replace: { pt: "Substituir", en: "Replace" },
  loading: { pt: "Carregando a biblioteca…", en: "Loading the library…" },
} as const;
const s = (lang: Lang, k: keyof typeof S) => S[k][lang];

/** Folder name of a category: lower case, letters and digits, `_` between words (a name is never a path). */
export function slugify(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "");
}

/** File name stem: keeps the user's letters, drops what a file name cannot hold. */
const cleanName = (text: string) =>
  projectStem(text.trim())
    .replace(/[\\/:*?"<>|]/g, "_")
    .replace(/^\.+/, "")
    .trim();

/** Kind and category a document most likely belongs to: from its species (the presets' categories) and its name. */
export function guessTarget(doc: TreeDoc, categories: Record<string, string> = {}): { kind: LibraryKind; category: string } {
  const out = doc.graph.nodes.find((n) => n.type === "tree_output");
  const species = String((out?.params as Record<string, unknown> | undefined)?.species ?? "");
  const text = `${doc.name ?? ""} ${species}`.toLowerCase();
  const cat = categories[species] ?? categories[slugify(species)] ?? categories[slugify(doc.name ?? "")] ?? "";
  if (/(grass|lawn|reed|fern|meadow|capim|grama)/.test(text)) return { kind: "grass", category: "" };
  if (cat === "shrub" || /(bush|shrub|hedge|topiary|boxwood|arbusto)/.test(text)) {
    return { kind: "bushes", category: /hedge/.test(text) ? "hedge" : /topiary/.test(text) ? "topiary" : "shrub" };
  }
  return { kind: "trees", category: cat };
}

/** `<library>/<kind>/<category>/<name>.askrgarden` taken apart; null when the path is not filed that way. */
function parseOwn(own: string, root: string): { kind: LibraryKind; category: string; name: string } | null {
  const p = own.replace(/\\/g, "/");
  const r = root.replace(/\\/g, "/").replace(/\/$/, "");
  if (!p.toLowerCase().startsWith(r.toLowerCase() + "/")) return null;
  const parts = p.slice(r.length + 1).split("/");
  const kind = parts[0] as LibraryKind;
  if (!["trees", "bushes", "grass"].includes(kind) || parts.length < 2 || parts.length > 3) return null;
  return { kind, category: parts.length === 3 ? parts[1] : "", name: projectStem(parts[parts.length - 1]) };
}

export type SaveTreeOptions = {
  title: string;
  /** the document, to guess the kind and the category */
  doc: TreeDoc;
  /** suggested name (without extension) */
  name: string;
  /** the file the tree came from, when it has an own one ("Save as": the dialog starts on its kind and category) */
  own?: string | null;
  /** folder the "Other folder…" dialog starts in (full path); empty: the library */
  otherDir?: string;
};
type Req = SaveTreeOptions & { id: number; resolve: (v: string | null) => void };

let reqs: Req[] = [];
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());
let reqId = 0;

/** Ask where to file a tree; resolves with the full path of the file to write, or null when cancelled. */
export function askSaveTree(o: SaveTreeOptions): Promise<string | null> {
  return new Promise((resolve) => {
    reqs = [...reqs, { ...o, id: ++reqId, resolve }];
    emit();
  });
}

export function SaveDialogHost() {
  const list = useSyncExternalStore(
    (l) => {
      listeners.add(l);
      return () => listeners.delete(l);
    },
    () => reqs,
  );
  return list[0] ? <SaveDialog key={list[0].id} req={list[0]} /> : null;
}

function SaveDialog({ req }: { req: Req }) {
  const lang = getPrefs().lang;
  const [lib, setLib] = useState<LibraryInfo | null>(null);
  const [kind, setKind] = useState<LibraryKind>("trees");
  const [category, setCategory] = useState("");
  const [name, setName] = useState(req.name);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const [info, pre] = await Promise.all([api.library(), api.presets().catch(() => null)]);
        if (!live) return;
        const own = req.own ? parseOwn(req.own, info.root) : null;
        const g = own ?? guessTarget(req.doc, pre?.categories ?? {});
        setKind(g.kind);
        setCategory(g.category);
        if (own) setName(own.name);
        setLib(info);
      } catch (e) {
        if (live) setError((e as Error).message);
      }
    })();
    return () => {
      live = false;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const done = (v: string | null) => {
    reqs = reqs.filter((x) => x.id !== req.id);
    emit();
    req.resolve(v);
  };

  const info = lib?.kinds[kind];
  const slug = slugify(category);
  const stem = cleanName(name);
  const rel = [kind, slug, stem + PROJECT_EXT].filter(Boolean).join("/");
  const path = lib ? `${lib.root.replace(/\/$/, "")}/${rel}` : "";
  const exists = useMemo(() => {
    if (!info || !stem) return false;
    const files = slug ? (info.categories.find((c) => c.name === slug)?.files ?? []) : info.files;
    return files.some((f) => f.toLowerCase() === stem.toLowerCase());
  }, [info, slug, stem]);
  const isOwn = !!req.own && req.own.replace(/\\/g, "/").toLowerCase() === path.toLowerCase();
  const existing = info?.categories ?? [];
  const suggestions = (info?.suggestions ?? []).filter((x) => !existing.some((c) => c.name === x));
  const canSave = !!lib && !!stem;

  const accept = async () => {
    if (!canSave) return;
    if (exists && !isOwn) {
      const ok = await confirmBox({ title: s(lang, "replaceTitle"), message: `${rel}. ${s(lang, "exists")}`, ok: s(lang, "replace"), cancel: s(lang, "cancel"), danger: true });
      if (!ok) return;
    }
    done(path);
  };

  const other = async () => {
    const p = await pickPath({ mode: "save", title: req.title, dir: req.otherDir ?? "", name: (stem || "tree") + PROJECT_EXT, ext: PROJECT_EXTS });
    if (p) done(p);
  };

  return (
    <Modal
      open
      name="save-tree"
      onClose={() => done(null)}
      title={req.title}
      footer={
        <>
          <button type="button" onClick={() => void other()} data-save="other">
            {s(lang, "other")}
          </button>
          <span className="spacer" />
          <button type="button" onClick={() => done(null)} data-save="cancel">
            {s(lang, "cancel")}
          </button>
          <button type="button" className="primary" disabled={!canSave} onClick={() => void accept()} data-save="ok">
            {s(lang, "save")}
          </button>
        </>
      }
    >
      {error && <p className="error-line">{error}</p>}
      {!lib && !error && (
        <p className="muted">
          <Spinner size={12} /> {s(lang, "loading")}
        </p>
      )}
      {lib && (
        <div className="sv">
          <label className="sv-row">
            <span>{s(lang, "name")}</span>
            <input autoFocus value={name} data-save="name" spellCheck={false} onChange={(e) => setName(e.target.value)} onFocus={(e) => e.currentTarget.select()} onKeyDown={(e) => e.key === "Enter" && void accept()} />
          </label>
          <div className="sv-row">
            <span>{s(lang, "kind")}</span>
            <div data-save="kind">
              <Segmented<LibraryKind>
                name="save-kind"
                value={kind}
                options={(["trees", "bushes", "grass"] as const).map((k) => ({ value: k, label: s(lang, k) }))}
                onChange={setKind}
              />
            </div>
          </div>
          <div className="sv-row">
            <span>{s(lang, "category")}</span>
            <div className="sv-cat">
              <input
                list="sv-categories"
                value={category}
                data-save="category"
                spellCheck={false}
                placeholder={s(lang, "categoryHint")}
                onChange={(e) => setCategory(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && void accept()}
              />
              <datalist id="sv-categories">
                {existing.map((c) => (
                  <option key={c.name} value={c.name} />
                ))}
                {suggestions.map((x) => (
                  <option key={x} value={x} />
                ))}
              </datalist>
              {existing.length > 0 && (
                <div className="sv-chips" data-save="existing">
                  <small>{s(lang, "existing")}</small>
                  {existing.map((c) => (
                    <button key={c.name} type="button" className={`chip-btn${slug === c.name ? " on" : ""}`} data-save-cat={c.name} onClick={() => setCategory(c.name)}>
                      {c.name} <small>{c.files.length}</small>
                    </button>
                  ))}
                </div>
              )}
              {suggestions.length > 0 && (
                <div className="sv-chips" data-save="suggestions">
                  <small>{s(lang, "suggestions")}</small>
                  {suggestions.map((x) => (
                    <button key={x} type="button" className={`chip-btn${slug === x ? " on" : ""}`} data-save-cat={x} onClick={() => setCategory(x)}>
                      {x}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
          <p className="sv-path muted">
            {s(lang, "willSave")} <code data-save="path">{path}</code>
          </p>
          {exists && !isOwn && <p className="error-line">{s(lang, "exists")}</p>}
        </div>
      )}
    </Modal>
  );
}
