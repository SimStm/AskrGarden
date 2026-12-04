import { Package, Sparkles } from "lucide-react";
import { useRef, useState } from "react";
import { t } from "../i18n";
import { packParams, toastPackApplied, uploadTexturePack } from "../texpack";
import type { Lang } from "../types";
import { Spinner } from "../ui";
import PbrgenDialog from "./PbrgenDialog";

/** "Import texture pack…" under a PBR material's manifest field: one .pbrpack fills the manifest and the material params. */
export default function PackImport({
  nodeId,
  lang,
  project,
  onParams,
}: {
  nodeId: string;
  lang: Lang;
  project: string | null;
  /** sets all params in one undoable edit */
  onParams: (id: string, patch: Record<string, unknown>) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [making, setMaking] = useState(false);
  return (
    <div className="pack-import">
      <button type="button" className="chip-btn" title={t(lang, "importPackHelp")} onClick={() => input.current?.click()} disabled={busy} data-path="import-pack">
        {busy ? <Spinner size={12} /> : <Package size={12} />} {t(lang, "importPack")}
      </button>
      <button type="button" className="chip-btn" title={t(lang, "makePbrokkrHelp")} onClick={() => setMaking(true)} disabled={busy} data-path="make-pbrokkr">
        <Sparkles size={12} /> {t(lang, "makePbrokkr")}
      </button>
      {making && <PbrgenDialog open={making} onClose={() => setMaking(false)} nodeId={nodeId} lang={lang} project={project} onParams={onParams} />}
      <input
        ref={input}
        type="file"
        accept=".pbrpack,.zip"
        hidden
        data-pack-input
        onChange={async (e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (!f) return;
          setBusy(true);
          try {
            const pack = await uploadTexturePack(f, project);
            if (!pack) return;
            onParams(nodeId, packParams(pack));
            toastPackApplied(lang, nodeId, pack);
          } finally {
            setBusy(false);
          }
        }}
      />
    </div>
  );
}
