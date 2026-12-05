"""Versioned prompts, skills and brains (prompt_versions). Production reads the version marked active; nothing edits
an active version in place.

Protected (Chato only, by hand): every brain, the compliance gate, and anything about opt-outs, quiet hours, consent
or budget caps. Coach can only create drafts of unprotected items and can never activate anything without an approval
on record. Postgres enforces this with a trigger (00016); this module enforces it too, so SQLite runs the same rules.
"""
from __future__ import annotations

import re
from pathlib import Path

from .config import config_dir
from .util import iso

PROTECTED_NAMES = {"compliance-gate", "nepq-lead-brain", "conversation-brain"}
PROTECTED_WORDS = re.compile(r"(opt.?out|quiet.?hours|consent|budget|cap)", re.I)


class VersionError(Exception):
    pass


def is_protected(name: str, kind: str) -> bool:
    return kind == "brain" or name in PROTECTED_NAMES or bool(PROTECTED_WORDS.search(name))


def _repo() -> Path:
    return Path(config_dir()).parent


def seed(ctx) -> int:
    """Load the files in the repo as v1, active, when a name has no versions yet."""
    root = _repo()
    sources = [("brain", "nepq-lead-brain", Path(config_dir()) / "brain/nepq-lead-brain.md"),
               ("brain", "conversation-brain", Path(config_dir()) / "brain/conversation_brain.md")]
    for f in sorted((root / "docs/system/agents").glob("*.md")) if (root / "docs/system/agents").is_dir() else []:
        sources.append(("agent", f.stem, f))
    for f in sorted((root / "skills").glob("*/SKILL.md")) if (root / "skills").is_dir() else []:
        sources.append(("skill", f.parent.name, f))
    n = 0
    for kind, name, path in sources:
        if not path.exists() or ctx.db.one("SELECT 1 FROM prompt_versions WHERE name=?", (name,)):
            continue
        ctx.db.x("INSERT INTO prompt_versions(id,kind,name,body,status,protected,created_by,created_at,approved_by,approved_at) "
                 "VALUES(?,?,?,?,?,?,?,?,?,?)", (f"{name}@v1", kind, name, path.read_text(), "active",
                                                 is_protected(name, kind), "system", iso(ctx.now), "chato", iso(ctx.now)))
        n += 1
    return n


def active(ctx, name: str) -> dict | None:
    return ctx.db.one("SELECT * FROM prompt_versions WHERE name=? AND status='active'", (name,))


def create_draft(ctx, name: str, body: str, created_by: str, kind: str | None = None) -> str:
    cur = ctx.db.one("SELECT kind, protected FROM prompt_versions WHERE name=? ORDER BY created_at DESC LIMIT 1", (name,))
    kind = kind or (cur["kind"] if cur else "skill")
    protected = bool(cur and cur["protected"]) or is_protected(name, kind)
    if created_by == "coach" and protected:
        raise VersionError(f"Coach cannot create or modify protected versions ({name})")
    n = ctx.db.one("SELECT COUNT(*) AS n FROM prompt_versions WHERE name=?", (name,))["n"]
    vid = f"{name}@v{n + 1}"
    ctx.db.x("INSERT INTO prompt_versions(id,kind,name,body,status,protected,created_by,created_at) VALUES(?,?,?,?,?,?,?,?)",
             (vid, kind, name, body, "draft", protected, created_by, iso(ctx.now)))
    ctx.db.audit(ctx.now, created_by, "VERSION_DRAFT", version=vid)
    return vid


def activate(ctx, version_id: str, approved_by: str):
    """Make a version the active one (the previous active one is retired). Needs a named human approver."""
    v = ctx.db.one("SELECT * FROM prompt_versions WHERE id=?", (version_id,))
    if not v:
        raise VersionError(f"No version {version_id}")
    if not approved_by or approved_by.lower() == "coach":
        raise VersionError("Activation needs a person's approval on record")
    ctx.db.x("UPDATE prompt_versions SET status='retired' WHERE name=? AND status='active'", (v["name"],))
    ctx.db.x("UPDATE prompt_versions SET status='active', approved_by=?, approved_at=? WHERE id=?",
             (approved_by, iso(ctx.now), version_id))
    ctx.db.audit(ctx.now, "versions", "VERSION_ACTIVATED", version=version_id, by=approved_by)


def set_status(ctx, version_id: str, status: str):
    if status == "active":
        raise VersionError("Use activate() with an approver")
    ctx.db.x("UPDATE prompt_versions SET status=? WHERE id=? AND status!='active'", (status, version_id))
