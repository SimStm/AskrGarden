// The desktop-style chrome: menu bar, status bar, problems list and the command palette.
import { Command as Cmdk } from "cmdk";
import { AlertTriangle, Check, ChevronRight, CircleAlert, CircleCheck, Search } from "lucide-react";
import { Dialog, Menubar } from "radix-ui";
import type { ReactNode } from "react";
import { t } from "../i18n";
import type { BuildInfo, Issue, Lang } from "../types";
import { Spinner } from "../ui";

export interface Command {
  id: string;
  label: string;
  /** shown in the palette as "Group: label" */
  group: string;
  shortcut?: string;
  icon?: ReactNode;
  run: () => void;
  disabled?: boolean;
  /** a toggle or a radio choice that is on */
  checked?: boolean;
  /** hidden from the palette (still in the menus) */
  menuOnly?: boolean;
}
export type MenuEntry = Command | "sep" | { label: string; icon?: ReactNode; items: MenuEntry[] };
export interface Menu {
  id: string;
  label: string;
  items: MenuEntry[];
}

function Entry({ e }: { e: MenuEntry }) {
  if (e === "sep") return <Menubar.Separator className="menu-sep" />;
  if ("items" in e) {
    return (
      <Menubar.Sub>
        <Menubar.SubTrigger className="menu-item">
          {e.icon ?? <span className="menu-gap" />}
          <span className="menu-label">{e.label}</span>
          <ChevronRight size={13} className="menu-chev" />
        </Menubar.SubTrigger>
        <Menubar.Portal>
          <Menubar.SubContent className="menu" sideOffset={2} alignOffset={-4}>
            {e.items.length === 0 ? <div className="menu-empty">—</div> : e.items.map((x, i) => <Entry key={i} e={x} />)}
          </Menubar.SubContent>
        </Menubar.Portal>
      </Menubar.Sub>
    );
  }
  return (
    <Menubar.Item className="menu-item" disabled={e.disabled} onSelect={e.run} data-cmd={e.id}>
      {e.checked ? <Check size={14} /> : (e.icon ?? <span className="menu-gap" />)}
      <span className="menu-label">{e.label}</span>
      {e.shortcut && <kbd>{e.shortcut}</kbd>}
    </Menubar.Item>
  );
}

export function MenuBar({ menus }: { menus: Menu[] }) {
  return (
    <Menubar.Root className="menubar">
      {menus.map((m) => (
        <Menubar.Menu key={m.id}>
          <Menubar.Trigger className="menubar-trigger" data-menu={m.id}>
            {m.label}
          </Menubar.Trigger>
          <Menubar.Portal>
            <Menubar.Content className="menu" align="start" sideOffset={4}>
              {m.items.map((e, i) => (
                <Entry key={i} e={e} />
              ))}
            </Menubar.Content>
          </Menubar.Portal>
        </Menubar.Menu>
      ))}
    </Menubar.Root>
  );
}

export function CommandPalette({ open, onClose, commands, lang }: { open: boolean; onClose: () => void; commands: Command[]; lang: Lang }) {
  const groups = [...new Set(commands.map((c) => c.group))];
  return (
    <Dialog.Root open={open} onOpenChange={(o) => !o && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="modal-back" />
        <Dialog.Content className="palette" data-dialog="palette" aria-describedby={undefined}>
          <Dialog.Title className="sr-only">{t(lang, "commandPalette")}</Dialog.Title>
          <Cmdk loop>
            <div className="palette-input">
              <Search size={15} />
              <Cmdk.Input autoFocus placeholder={t(lang, "paletteHint")} />
            </div>
            <Cmdk.List>
              <Cmdk.Empty className="menu-empty">{t(lang, "noResults")}</Cmdk.Empty>
              {groups.map((g) => (
                <Cmdk.Group key={g} heading={g}>
                  {commands
                    .filter((c) => c.group === g && !c.menuOnly && !c.disabled)
                    .map((c) => (
                      <Cmdk.Item
                        key={c.id}
                        value={`${g} ${c.label} ${c.id}`}
                        data-cmd={c.id}
                        onSelect={() => {
                          onClose();
                          window.setTimeout(c.run, 0);
                        }}
                      >
                        {c.checked ? <Check size={14} /> : (c.icon ?? <span className="menu-gap" />)}
                        <span className="menu-label">{c.label}</span>
                        {c.shortcut && <kbd>{c.shortcut}</kbd>}
                      </Cmdk.Item>
                    ))}
                </Cmdk.Group>
              ))}
            </Cmdk.List>
          </Cmdk>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

export function StatusBar({
  lang,
  status,
  baking,
  busyText,
  info,
  errors,
  warnings,
  root,
  version,
  selection,
  onProblems,
}: {
  lang: Lang;
  status: "idle" | "building" | "ready" | "error";
  baking: boolean;
  /** another long job (export, save, upload) */
  busyText: string | null;
  info: BuildInfo | undefined;
  errors: number;
  warnings: number;
  root: string;
  version: string;
  selection: number;
  onProblems: () => void;
}) {
  const s = info?.stats;
  const lod = s?.lods?.[0];
  const working = status === "building" || baking || !!busyText;
  return (
    <footer className="statusbar" data-status={status}>
      <span className={`sb-state ${status}`}>
        {working ? <Spinner size={12} /> : status === "error" ? <CircleAlert size={12} /> : <CircleCheck size={12} />}
        {busyText ?? (status === "building" ? t(lang, "building") : status === "error" ? t(lang, "errors") : baking ? t(lang, "baking") : t(lang, "ready"))}
      </span>
      <button type="button" className="sb-btn" onClick={onProblems} data-sb="problems">
        <CircleAlert size={12} className={errors ? "err" : ""} /> {errors}
        <AlertTriangle size={12} className={warnings ? "warn" : ""} /> {warnings}
      </button>
      {s && (
        <span className="sb-stats">
          {lod?.triangles?.toLocaleString()} {t(lang, "triangles")} · {lod?.vertices?.toLocaleString()} {t(lang, "vertices")} · {s.stems} {t(lang, "stems")} ·{" "}
          {String(s.leaf_cards ?? 0)} {t(lang, "leaves")} · {s.build_ms} ms
        </span>
      )}
      <span className="spacer" />
      {selection > 1 && (
        <span>
          {selection} {t(lang, "selectedNodes")}
        </span>
      )}
      <span className="sb-root" title={root}>
        {root}
      </span>
      <span>AskrGarden {version}</span>
    </footer>
  );
}

export function Problems({ lang, errors, warnings, onPick }: { lang: Lang; errors: Issue[]; warnings: Issue[]; onPick: (node: string) => void }) {
  if (!errors.length && !warnings.length) {
    return (
      <div className="problems empty">
        <div className="empty-state">
          <CircleCheck size={24} />
          <p className="muted">{t(lang, "noProblems")}</p>
        </div>
      </div>
    );
  }
  return (
    <div className="problems" data-problems>
      {errors.map((e, i) => (
        <button type="button" key={"e" + i} className="problem error-line" onClick={() => e.node && onPick(e.node)}>
          <CircleAlert size={13} />
          {e.node ? <code>{e.node}</code> : null} {e.path ? <code>{e.path}</code> : null} <span>{e.message}</span>
        </button>
      ))}
      {warnings.map((w, i) => (
        <button type="button" key={"w" + i} className="problem warn-line" onClick={() => w.node && onPick(w.node)}>
          <AlertTriangle size={13} />
          {w.node ? <code>{w.node}</code> : null} <span>{w.message}</span>
        </button>
      ))}
    </div>
  );
}
