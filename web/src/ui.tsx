// Small shared UI pieces (Radix primitives + our CSS): tooltips, icon buttons, info popovers, dialogs, toasts.
import { Info as InfoIcon, Loader2, X } from "lucide-react";
import { Dialog, Popover, Switch, Tooltip } from "radix-ui";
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

type Toast = { id: number; text: string; kind: "info" | "ok" | "error" };
let toasts: Toast[] = [];
const toastListeners = new Set<() => void>();
let toastId = 0;

export function toast(text: string, kind: Toast["kind"] = "info"): void {
  const id = ++toastId;
  toasts = [...toasts.slice(-3), { id, text, kind }];
  toastListeners.forEach((l) => l());
  window.setTimeout(
    () => {
      toasts = toasts.filter((t) => t.id !== id);
      toastListeners.forEach((l) => l());
    },
    kind === "error" ? 6000 : 3500,
  );
}

export function Toaster() {
  const list = useSyncExternalStore(
    (l) => {
      toastListeners.add(l);
      return () => toastListeners.delete(l);
    },
    () => toasts,
  );
  return (
    <div className="toasts" role="status" aria-live="polite">
      {list.map((t) => (
        <div key={t.id} className={`toast ${t.kind}`}>
          {t.text}
        </div>
      ))}
    </div>
  );
}
