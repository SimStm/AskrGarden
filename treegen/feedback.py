"""Help > Leave your feedback: relays the user's feedback to the author's feedback API.

The editor posts to the local server (``POST /api/feedback``), and the server relays to the API with urllib: the API
needs no CORS set-up, and only the fields the API accepts ever leave this computer. Standard library only. Design:
``knowledge/product/feedback.md`` (the same contract as PBrokkR, origin ``askrgarden``).

API contract (owner's guide, 2026-12-04):
  POST https://api.zapbot.sims.dev.br/feedbacks, no auth, headers Content-Type: application/json and
  Idempotency-Key: a UUID v4 per logical submission (a retry reuses it). Body keys: origin, type, rating (1..5),
  liked / disliked (<= 1000), comment (<= 2000), at least one of the three; email (required), name (<= 120),
  client {platform, appVersion, locale}. Any other key is a 400. 201 = created, 200 = already sent with that key,
  429 = rate limited (Retry-After), 413 = body over 16 KiB.

``ASKRGARDEN_FEEDBACK_URL`` overrides the endpoint (the tests and the UI smoke test point it at a local fake API).
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request

from . import __version__

DEFAULT_URL = "https://api.zapbot.sims.dev.br/feedbacks"
ENV_URL = "ASKRGARDEN_FEEDBACK_URL"
ORIGIN = "askrgarden"
TYPES = ("general", "bug", "feature", "suggestion", "complaint", "other")
LIMITS = {"name": 120, "comment": 2000, "liked": 1000, "disliked": 1000}
TIMEOUT_S = 20

_UUID4 = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class FeedbackError(Exception):
    """A refusal to show in the form: ``code`` is a key the editor translates (``feedbackError_<code>``)."""

    def __init__(self, code: str, status: int = 400, detail: str = "", retry_after: str | None = None):
        super().__init__(detail or code)
        self.code, self.status, self.detail, self.retry_after = code, status, detail, retry_after


def endpoint() -> str:
    return os.environ.get(ENV_URL) or DEFAULT_URL


def platform() -> str:
    if sys.platform.startswith("linux"):
        return "linux"
    return {"win32": "windows", "darwin": "macos"}.get(sys.platform, sys.platform)


def _text(value, limit: int, field: str) -> str | None:
    text = value.strip() if isinstance(value, str) else ""
    if len(text) > limit:
        raise FeedbackError("tooLong", detail=field)
    return text or None


def build_body(form: dict) -> dict:
    """The API body from the form, checked the way the API checks it, so a form error never costs a request."""
    kind = form.get("type")
    if kind not in TYPES:
        raise FeedbackError("type")
    rating = form.get("rating")
    if not isinstance(rating, int) or isinstance(rating, bool) or not 1 <= rating <= 5:
        raise FeedbackError("rating")
    email = form.get("email").strip().lower() if isinstance(form.get("email"), str) else ""
    if not _EMAIL.match(email):
        raise FeedbackError("email")
    texts = {field: _text(form.get(field), limit, field) for field, limit in LIMITS.items()}
    if not (texts["comment"] or texts["liked"] or texts["disliked"]):
        raise FeedbackError("comment")
    locale = form.get("locale") if isinstance(form.get("locale"), str) and form.get("locale") else None
    body = {"origin": ORIGIN, "type": kind, "rating": rating, "email": email, **texts}
    body["client"] = {"platform": platform(), "appVersion": __version__, "locale": locale}
    return body


def send(form: dict, url: str | None = None) -> dict:
    """Relays one submission. ``form``: {key, type, rating, email, name, comment, liked, disliked, locale}.

    Returns ``{"status": 201 | 200, "id"}``; raises :class:`FeedbackError` otherwise."""
    key = form.get("key")
    if not isinstance(key, str) or not _UUID4.match(key.lower()):
        raise FeedbackError("key")
    body = build_body(form)
    request = urllib.request.Request(
        url or endpoint(), data=json.dumps(body).encode("utf-8"), method="POST",
        headers={"Content-Type": "application/json", "Idempotency-Key": key.lower(),
                 "User-Agent": f"AskrGarden/{__version__} ({platform()})"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:  # noqa: S310 - fixed https endpoint
            data = json.loads(response.read() or b"{}")
            return {"status": response.status, "id": data.get("_id") if isinstance(data, dict) else None}
    except urllib.error.HTTPError as exc:
        detail = _message(exc)
        if exc.code == 429:
            raise FeedbackError("rateLimited", 429, detail, exc.headers.get("Retry-After")) from None
        if exc.code in (400, 413):
            raise FeedbackError("rejected", 400, detail) from None
        raise FeedbackError("server", 502, f"HTTP {exc.code} {detail}".strip()) from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise FeedbackError("offline", 502, str(getattr(exc, "reason", exc))) from None


def _message(exc: urllib.error.HTTPError) -> str:
    try:
        data = json.loads(exc.read() or b"{}")
    except (ValueError, OSError):
        return ""
    return str(data.get("message") or "")[:300] if isinstance(data, dict) else ""
