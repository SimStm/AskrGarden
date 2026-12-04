// Help > Leave your feedback: name, e-mail, kind, a 1-5 star rating and comments, plus optional "liked" /
// "disliked" fields. The page posts to the local server (POST /api/feedback), which relays only the fields the
// author's feedback API accepts (treegen/feedback.py, knowledge/product/feedback.md).
import { Send } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { t } from "../i18n";
import type { Lang } from "../types";
import { Modal, Spinner, toast } from "../ui";

export const FEEDBACK_TYPES = ["general", "bug", "feature", "suggestion", "complaint", "other"] as const;
type FeedbackType = (typeof FEEDBACK_TYPES)[number];
const LIMITS = { name: 120, email: 254, comment: 2000, liked: 1000, disliked: 1000 };
const CONTACT_KEY = "askrgarden.feedback.contact"; // name and e-mail, kept on this computer only
const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const TYPE_KEY: Record<FeedbackType, Parameters<typeof t>[1]> = {
  general: "feedbackTypeGeneral",
  bug: "feedbackTypeBug",
  feature: "feedbackTypeFeature",
  suggestion: "feedbackTypeSuggestion",
  complaint: "feedbackTypeComplaint",
  other: "feedbackTypeOther",
};
const STAR_KEY = ["feedbackStar1", "feedbackStar2", "feedbackStar3", "feedbackStar4", "feedbackStar5"] as const;
const ERROR_KEY: Record<string, Parameters<typeof t>[1]> = {
  name: "feedbackErrorName",
  email: "feedbackErrorEmail",
  rating: "feedbackErrorRating",
  comment: "feedbackErrorComment",
  type: "feedbackErrorType",
  tooLong: "feedbackErrorTooLong",
  key: "feedbackErrorKey",
  rateLimited: "feedbackErrorRateLimited",
  rejected: "feedbackErrorRejected",
  server: "feedbackErrorServer",
  offline: "feedbackErrorOffline",
};

function remembered(): { name?: string; email?: string } {
  try {
    return JSON.parse(localStorage.getItem(CONTACT_KEY) ?? "{}") ?? {};
  } catch {
    return {};
  }
}

function remember(name: string, email: string) {
  try {
    localStorage.setItem(CONTACT_KEY, JSON.stringify({ name, email }));
  } catch {
    /* private window */
  }
}

// One logical submission = one Idempotency-Key (a UUID v4). A retry after a network error, a 429 or a 5xx reuses
// it, so the API never stores the same feedback twice; after a refusal (400) nothing was stored and a new key is used.
function newKey(): string {
  if (crypto.randomUUID) return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

function Counter({ value, limit }: { value: string; limit: number }) {
  return (
    <small className="muted fb-counter">
      {value.length} / {limit}
    </small>
  );
}

export default function FeedbackDialog({ open, lang, version, onClose }: { open: boolean; lang: Lang; version: string; onClose: () => void }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [kind, setKind] = useState<FeedbackType>("general");
  const [rating, setRating] = useState(0);
  const [hover, setHover] = useState(0);
  const [comment, setComment] = useState("");
  const [more, setMore] = useState(false);
  const [liked, setLiked] = useState("");
  const [disliked, setDisliked] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const key = useRef(newKey());
  const nameRef = useRef<HTMLInputElement>(null);
  const emailRef = useRef<HTMLInputElement>(null);
  const commentRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (!open) return;
    const c = remembered();
    setName(c.name ?? "");
    setEmail(c.email ?? "");
    setKind("general");
    setRating(0);
    setHover(0);
    setComment("");
    setMore(false);
    setLiked("");
    setDisliked("");
    setNote(null);
    key.current = newKey(); // a new dialog is a new submission
  }, [open]);

  const problem = (): [string, HTMLElement | null] | null => {
    if (!name.trim()) return ["name", nameRef.current];
    if (!EMAIL.test(email.trim())) return ["email", emailRef.current];
    if (!rating) return ["rating", null];
    if (!comment.trim()) return ["comment", commentRef.current];
    return null;
  };

  const send = async () => {
    const bad = problem();
    if (bad) {
      setNote(t(lang, ERROR_KEY[bad[0]]));
      bad[1]?.focus();
      return;
    }
    const body = {
      key: key.current,
      type: kind,
      rating,
      name: name.trim(),
      email: email.trim(),
      comment: comment.trim(),
      liked: more ? liked.trim() : "",
      disliked: more ? disliked.trim() : "",
      locale: lang === "pt" ? "pt-BR" : "en",
    };
    setBusy(true);
    setNote(null);
    try {
      const res = await fetch("/api/feedback", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      const data = await res.json().catch(() => ({ error: "server" }));
      if (res.ok) {
        remember(body.name, body.email);
        toast(t(lang, data.status === 200 ? "feedbackAgain" : "feedbackThanks"), "ok");
        onClose();
        return;
      }
      if (res.status === 400) key.current = newKey(); // refused: nothing stored, the next try is a new submission
      const text = t(lang, ERROR_KEY[data.error] ?? "feedbackErrorServer").replace("{after}", String(data.retry_after ?? "?"));
      setNote(data.detail ? `${text} (${data.detail})` : text);
    } catch {
      setNote(t(lang, "feedbackErrorOffline"));
    } finally {
      setBusy(false);
    }
  };

  const shown = hover || rating;
  return (
    <Modal
      open={open}
      onClose={onClose}
      title={t(lang, "feedbackTitle")}
      name="feedback"
      footer={
        <>
          <span className="spacer" />
          <button type="button" onClick={onClose}>
            {t(lang, "cancel")}
          </button>
          <button type="button" className="primary" disabled={busy} onClick={send} data-feedback="send">
            {busy ? <Spinner /> : <Send size={14} />} {busy ? t(lang, "feedbackSending") : t(lang, "feedbackSend")}
          </button>
        </>
      }
    >
      <div className="feedback">
        <p className="muted">{t(lang, "feedbackIntro")}</p>
        <div className="fb-two">
          <label className="block">
            <span>
              {t(lang, "feedbackName")} <span className="fb-req">*</span>
            </span>
            <input ref={nameRef} value={name} maxLength={LIMITS.name} onChange={(e) => setName(e.target.value)} data-feedback="name" spellCheck={false} />
          </label>
          <label className="block">
            <span>
              {t(lang, "feedbackEmail")} <span className="fb-req">*</span>
            </span>
            <input ref={emailRef} type="email" value={email} maxLength={LIMITS.email} onChange={(e) => setEmail(e.target.value)} data-feedback="email" spellCheck={false} />
          </label>
        </div>
        <label className="block">
          <span>{t(lang, "feedbackType")}</span>
          <select value={kind} onChange={(e) => setKind(e.target.value as FeedbackType)} data-feedback="type">
            {FEEDBACK_TYPES.map((v) => (
              <option key={v} value={v}>
                {t(lang, TYPE_KEY[v])}
              </option>
            ))}
          </select>
        </label>
        <div className="block">
          <span>
            {t(lang, "feedbackRating")} <span className="fb-req">*</span>
          </span>
          <div className="fb-stars-row">
            <div className="fb-stars" role="radiogroup" data-feedback="stars" onMouseLeave={() => setHover(0)}>
              {[1, 2, 3, 4, 5].map((v) => (
                <button
                  key={v}
                  type="button"
                  role="radio"
                  aria-checked={rating === v}
                  aria-label={t(lang, STAR_KEY[v - 1])}
                  title={t(lang, STAR_KEY[v - 1])}
                  className={`fb-star${v <= shown ? " on" : ""}`}
                  data-star={v}
                  onClick={() => setRating(v)}
                  onMouseEnter={() => setHover(v)}
                >
                  ★
                </button>
              ))}
            </div>
            <small className="muted">{rating ? t(lang, STAR_KEY[rating - 1]) : ""}</small>
          </div>
        </div>
        <label className="block">
          <span>
            {t(lang, "feedbackComment")} <span className="fb-req">*</span>
          </span>
          <textarea ref={commentRef} rows={5} value={comment} maxLength={LIMITS.comment} onChange={(e) => setComment(e.target.value)} data-feedback="comment" />
          <Counter value={comment} limit={LIMITS.comment} />
        </label>
        <label className="fb-check">
          <input type="checkbox" checked={more} onChange={(e) => setMore(e.target.checked)} data-feedback="more" />
          <span>{t(lang, "feedbackMore")}</span>
        </label>
        {more && (
          <>
            <label className="block">
              <span>{t(lang, "feedbackLiked")}</span>
              <textarea rows={3} value={liked} maxLength={LIMITS.liked} onChange={(e) => setLiked(e.target.value)} data-feedback="liked" />
              <Counter value={liked} limit={LIMITS.liked} />
            </label>
            <label className="block">
              <span>{t(lang, "feedbackDisliked")}</span>
              <textarea rows={3} value={disliked} maxLength={LIMITS.disliked} onChange={(e) => setDisliked(e.target.value)} data-feedback="disliked" />
              <Counter value={disliked} limit={LIMITS.disliked} />
            </label>
          </>
        )}
        <p className="muted fb-privacy">{t(lang, "feedbackPrivacy").replace("{version}", version)}</p>
        {note && (
          <p className="error-line" data-feedback="note">
            {note}
          </p>
        )}
      </div>
    </Modal>
  );
}
