// Small shared UI pieces (Radix primitives + our CSS): tooltips, icon buttons, info popovers, dialogs, toasts.
import { AlertTriangle, CheckCircle2, Info as InfoIcon, Loader2, X, XCircle } from "lucide-react";
import { Dialog, Popover, Switch, Tabs as RTabs, Tooltip } from "radix-ui";
import { useEffect, useRef, useState, useSyncExternalStore, type ReactNode } from "react";

// ---- tooltip + icon button ------------------------------------------------------------------------------------------

export function Tip({ text, children, side = "bottom" }: { text: ReactNode; children: ReactNode; side?: "top" | "bottom" | "left" | "right" }) {
  if (!text) return <>{children}</>;
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content className="tip" side={side} sideOffset={6}>
          {text}
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

export function IconBtn({
  label,
  shortcut,
  active,
  children,
  side,
  ...rest
}: {
  label: string;
  shortcut?: string;
  active?: boolean;
  side?: "top" | "bottom" | "left" | "right";
  children: ReactNode;
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <Tip
      side={side}
      text={
        <>
          {label}
          {shortcut ? <kbd>{shortcut}</kbd> : null}
        </>
      }
    >
      <button type="button" aria-label={label} {...rest} className={`icon-btn${active ? " active" : ""} ${rest.className ?? ""}`}>
        {children}
      </button>
    </Tip>
  );
}

export const Spinner = ({ size = 14 }: { size?: number }) => <Loader2 size={size} className="spin" aria-hidden />;

// ---- info popover ---------------------------------------------------------------------------------------------------

/** An ⓘ that opens a didactic card. The text itself comes from the node catalog, never from UI code. */
export function Info({ title, children, label }: { title: string; children: ReactNode; label: string }) {
  return (
    <Popover.Root>
      <Popover.Trigger asChild>
        <button type="button" className="info-btn" aria-label={label} data-info>
          <InfoIcon size={13} />
        </button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content className="popover info-card" side="left" align="start" sideOffset={8} collisionPadding={12}>
          <h4>{title}</h4>
          {children}
          <Popover.Arrow className="popover-arrow" />
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}

// ---- switch, segmented ----------------------------------------------------------------------------------------------

export function Toggle({ checked, onChange, label, ...rest }: { checked: boolean; onChange: (v: boolean) => void; label?: ReactNode } & Record<`data-${string}`, string>) {
  const sw = (
    <Switch.Root className="switch" checked={checked} onCheckedChange={onChange} {...rest}>
      <Switch.Thumb className="switch-thumb" />
    </Switch.Root>
  );
  return label ? (
    <label className="switch-row">
      {sw}
      <span>{label}</span>
    </label>
  ) : (
    sw
  );
}

export function Segmented<T extends string>({
  value,
  options,
  onChange,
  name,
}: {
  value: T;
  options: { value: T; label: ReactNode; title?: string }[];
  onChange: (v: T) => void;
  name?: string;
}) {
  return (
    <div className="segmented" role="radiogroup" data-seg={name}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          role="radio"
          aria-checked={o.value === value}
          title={o.title}
          data-value={o.value}
          className={o.value === value ? "on" : ""}
          onClick={() => onChange(o.value)}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

// ---- dialog ---------------------------------------------------------------------------------------------------------

export function Modal({
  open,
  onClose,
  title,
  children,
  footer,
  wide,
  name,
}: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
  wide?: "md" | "lg" | "xl";
  name?: string;
}) {
  return (
    <Dialog.Root open={open} onOpenChange={(o) => !o && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="modal-back" />
        <Dialog.Content className={`modal ${wide ?? "md"}`} data-dialog={name} aria-describedby={undefined}>
          <header className="modal-head">
            <Dialog.Title>{title}</Dialog.Title>
            <Dialog.Close asChild>
              <button type="button" className="icon-btn" aria-label="Close">
                <X size={16} />
              </button>
            </Dialog.Close>
          </header>
          <div className="modal-body">{children}</div>
          {footer && <footer className="modal-foot">{footer}</footer>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

// ---- imperative confirm / prompt (replace window.confirm and window.prompt) -----------------------------------------

type Ask = {
  id: number;
  kind: "confirm" | "prompt";
  title: string;
  message?: string;
  value?: string;
  ok: string;
  cancel: string;
  danger?: boolean;
  resolve: (v: string | boolean | null) => void;
};
let asks: Ask[] = [];
const askListeners = new Set<() => void>();
const emitAsk = () => askListeners.forEach((l) => l());
let askId = 0;

export function confirmBox(o: { title: string; message?: string; ok: string; cancel: string; danger?: boolean }): Promise<boolean> {
  return new Promise((resolve) => {
    asks = [...asks, { ...o, id: ++askId, kind: "confirm", resolve: (v) => resolve(v === true) }];
    emitAsk();
  });
}
export function promptBox(o: { title: string; message?: string; value: string; ok: string; cancel: string }): Promise<string | null> {
  return new Promise((resolve) => {
    asks = [...asks, { ...o, id: ++askId, kind: "prompt", resolve: (v) => resolve(typeof v === "string" ? v : null) }];
    emitAsk();
  });
}

export function AskHost() {
  const list = useSyncExternalStore(
    (l) => {
      askListeners.add(l);
      return () => askListeners.delete(l);
    },
    () => asks,
  );
  const a = list[0];
  const [text, setText] = useState("");
  const input = useRef<HTMLInputElement>(null);
  useEffect(() => {
    setText(a?.value ?? "");
    if (a?.kind === "prompt") window.setTimeout(() => input.current?.select(), 30);
  }, [a?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!a) return null;
  const done = (v: string | boolean | null) => {
    asks = asks.filter((x) => x.id !== a.id);
    emitAsk();
    a.resolve(v);
  };
  return (
    <Modal
      open
      name="ask"
      onClose={() => done(a.kind === "confirm" ? false : null)}
      title={a.title}
      footer={
        <>
          <button type="button" onClick={() => done(a.kind === "confirm" ? false : null)} data-ask="cancel">
            {a.cancel}
          </button>
          <button
            type="button"
            className={a.danger ? "danger" : "primary"}
            data-ask="ok"
            onClick={() => done(a.kind === "confirm" ? true : text)}
          >
            {a.ok}
          </button>
        </>
      }
    >
      {a.message && <p className="muted">{a.message}</p>}
      {a.kind === "prompt" && (
        <input
          ref={input}
          className="wide"
          value={text}
          data-ask="input"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && done(text)}
        />
      )}
    </Modal>
  );
}

// ---- toasts ---------------------------------------------------------------------------------------------------------
// toast(text, kind, { title, detail, action }): a card at the bottom right. Kinds: info (blue), ok (green), warn (amber),
// error (red). `text` is the message; `title` defaults to the kind's word; `detail` is a second line in a monospaced
// box (a path, a file); `action` adds one button (e.g. "Open folder"). Errors stay longer. At most 4 at once.

export type ToastKind = "info" | "ok" | "warn" | "error";
export interface ToastOptions {
  title?: string;
  detail?: string;
  action?: { label: string; run: () => void };
  /** milliseconds on screen (default: info/ok 5 s, warn 7 s, error 10 s) */
  duration?: number;
}
type Toast = ToastOptions & { id: number; text: string; kind: ToastKind; duration: number };
const DURATION: Record<ToastKind, number> = { info: 5000, ok: 5000, warn: 7000, error: 10000 };
const KIND_TITLE: Record<ToastKind, Record<"pt" | "en", string>> = {
  info: { pt: "Informação", en: "Information" },
  ok: { pt: "Pronto", en: "Done" },
  warn: { pt: "Atenção", en: "Warning" },
  error: { pt: "Erro", en: "Error" },
};
let toasts: Toast[] = [];
const toastListeners = new Set<() => void>();
let toastId = 0;
const notify = () => toastListeners.forEach((l) => l());

export function dismissToast(id: number): void {
  toasts = toasts.filter((t) => t.id !== id);
  notify();
}

export function toast(text: string, kind: ToastKind = "info", opts: ToastOptions = {}): number {
  const id = ++toastId;
  const duration = opts.duration ?? DURATION[kind];
  toasts = [...toasts.slice(-3), { ...opts, id, text, kind, duration }];
  notify();
  window.setTimeout(() => dismissToast(id), duration);
  return id;
}

const TOAST_ICON: Record<ToastKind, ReactNode> = {
  info: <InfoIcon size={18} />,
  ok: <CheckCircle2 size={18} />,
  warn: <AlertTriangle size={18} />,
  error: <XCircle size={18} />,
};

export function Toaster() {
  const list = useSyncExternalStore(
    (l) => {
      toastListeners.add(l);
      return () => toastListeners.delete(l);
    },
    () => toasts,
  );
  const lang = document.documentElement.lang.startsWith("pt") ? "pt" : "en";
  return (
    <div className="toasts" role="region" aria-live="polite" aria-label="notifications">
      {list.map((t) => (
        <div key={t.id} className={`toast ${t.kind}`} role={t.kind === "error" ? "alert" : "status"} data-toast={t.kind}>
          <span className="toast-icon">{TOAST_ICON[t.kind]}</span>
          <div className="toast-body">
            <strong className="toast-title">{t.title ?? KIND_TITLE[t.kind][lang]}</strong>
            <span className="toast-text">{t.text}</span>
            {t.detail && (
              <code className="toast-detail" title={t.detail}>
                {t.detail}
              </code>
            )}
            {t.action && (
              <button
                type="button"
                className="toast-action"
                onClick={() => {
                  t.action?.run();
                  dismissToast(t.id);
                }}
              >
                {t.action.label}
              </button>
            )}
          </div>
          <button type="button" className="toast-close" aria-label="close" onClick={() => dismissToast(t.id)}>
            <X size={14} />
          </button>
          <span className="toast-timer" style={{ animationDuration: `${t.duration}ms` }} />
        </div>
      ))}
    </div>
  );
}

/** Tabs at the top of a dialog or panel (Radix Tabs: arrow keys move between tabs). Every tab's content stays
 * mounted only while shown. `name` becomes data-tabs, each tab gets data-tab-id for tests. */
export function Tabs<T extends string>({
  name,
  value,
  onChange,
  tabs,
}: {
  name: string;
  value: T;
  onChange: (v: T) => void;
  tabs: { id: T; label: string; icon?: ReactNode; content: ReactNode }[];
}) {
  return (
    <RTabs.Root className="tabs" value={value} onValueChange={(v) => onChange(v as T)} data-tabs={name}>
      <RTabs.List className="tabs-list" aria-label={name}>
        {tabs.map((tab) => (
          <RTabs.Trigger key={tab.id} value={tab.id} className="tabs-trigger" data-tab-id={tab.id}>
            {tab.icon}
            <span>{tab.label}</span>
          </RTabs.Trigger>
        ))}
      </RTabs.List>
      {tabs.map((tab) => (
        <RTabs.Content key={tab.id} value={tab.id} className="tabs-content">
          {tab.content}
        </RTabs.Content>
      ))}
    </RTabs.Root>
  );
}
