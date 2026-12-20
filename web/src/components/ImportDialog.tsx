// File > Import: bring a tree made in another program into the editor. SpeedTree Modeler files are picked with the
// system's own dialog (falling back to the editor's) and converted by the server (GET /api/project, treegen/spm.py).
import { Box, ChevronRight, TreeDeciduous } from "lucide-react";
import { useState } from "react";
import { t } from "../i18n";
import type { Lang } from "../types";
import { Modal, Spinner } from "../ui";
import { pickPath } from "./FileDialog";

/** Mesh formats planned for later: shown disabled with a "coming soon" badge. */
const SOON = [
  { id: "fbx", label: "FBX" },
  { id: "gltf", label: "glTF" },
  { id: "obj", label: "OBJ" },
  { id: "usda", label: "USD" },
];

export default function ImportDialog({
  open,
  lang,
  onClose,
  onOpen,
}: {
  open: boolean;
  lang: Lang;
  onClose: () => void;
  /** open the picked file as a project (the server converts it and the editor reports what was mapped) */
  onOpen: (path: string) => void;
}) {
  const [busy, setBusy] = useState(false);

  const pickSpeedTree = async () => {
    if (busy) return;
    setBusy(true);
    try {
      const p = await pickPath({ mode: "open", native: true, title: t(lang, "importSpeedTree"), ext: ".spm,.stt" });
      if (!p) return; // cancelled: stay in the dialog so another format can be picked
      onClose();
      onOpen(p);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t(lang, "importFile")}
      wide="md"
      name="import"
      footer={
        <>
          <span className="spacer" />
          <button type="button" onClick={onClose}>
            {t(lang, "close")}
          </button>
        </>
      }
    >
      <p className="muted import-intro">{t(lang, "importIntro")}</p>

      <button type="button" className="import-main" data-import="speedtree" disabled={busy} onClick={() => void pickSpeedTree()}>
        <span className="import-icon">
          <TreeDeciduous size={22} aria-hidden />
        </span>
        <span className="import-body">
          <strong>SpeedTree Modeler</strong>
          <small>.spm · .stt</small>
        </span>
        {busy ? <Spinner /> : <ChevronRight size={16} className="import-arrow" aria-hidden />}
      </button>
      <p className="muted import-help">{t(lang, "importSpeedTreeHelp")}</p>

      <h4 className="form-title">{t(lang, "importSoonTitle")}</h4>
      <div className="import-soon">
        {SOON.map((f) => (
          <div key={f.id} className="import-soon-card" data-import={f.id} aria-disabled="true" title={t(lang, "importSoonHint")}>
            <Box size={15} aria-hidden />
            <strong>{f.label}</strong>
            <span className="import-badge">{t(lang, "comingSoon")}</span>
          </div>
        ))}
      </div>
    </Modal>
  );
}
