"""Merge facts extracted from several resumes into one de-duplicated profile.

Students often have 3–5 domain-specific resumes that repeat the same projects and
experience. Merging keys items on normalized names so repeats collapse, and gives every item
a stable id that later tailoring and the anti-hallucination guard refer to.
"""

import re
import secrets
from typing import TypeVar

from pydantic import BaseModel

from app.schemas.profile import Bullet, Education, Experience, ProfileFacts, Project

M = TypeVar("M", bound=BaseModel)


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9+#]+", " ", text.lower()).strip()


def _new_id(prefix: str) -> str:
    return f"{prefix}_{secrets.token_hex(4)}"


def _merge_strings(a: list[str], b: list[str]) -> list[str]:
    out: dict[str, str] = {}
    for s in [*a, *b]:
        s = " ".join(s.split())
        if s and norm(s) not in out:
            out[norm(s)] = s
    return list(out.values())


def _merge_bullets(a: list[Bullet], b: list[Bullet], prefix: str) -> list[Bullet]:
    out: dict[str, Bullet] = {}
    for bullet in [*a, *b]:
        text = " ".join(bullet.text.split())
        key = norm(text)
        if key and key not in out:
            out[key] = Bullet(id=bullet.id or _new_id(prefix), text=text)
    return list(out.values())


def _keyed_merge[M: BaseModel](
    a: list[M], b: list[M], key_fields: tuple[str, ...], prefix: str
) -> list[M]:
    merged: dict[str, M] = {}
    for item in [*a, *b]:
        key = "|".join(norm(str(getattr(item, f))) for f in key_fields)
        if key.strip("|") == "":
            continue
        if key not in merged:
            if not getattr(item, "id", ""):
                item = item.model_copy(update={"id": _new_id(prefix)})
            merged[key] = item
            continue
        existing = merged[key]
        updates: dict[str, object] = {}
        for name in type(existing).model_fields:
            old, new = getattr(existing, name), getattr(item, name)
            if name == "id":
                continue
            if name == "bullets":
                updates[name] = _merge_bullets(old, new, "b")
            elif name == "tech":
                updates[name] = _merge_strings(old, new)
            elif isinstance(old, str) and not old and new:
                updates[name] = new
        merged[key] = existing.model_copy(update=updates)
    # Bullets inside new items still need ids.
    result = []
    for item in merged.values():
        if hasattr(item, "bullets"):
            item = item.model_copy(update={"bullets": _merge_bullets([], item.bullets, "b")})
        result.append(item)
    return result


def merge_facts(base: ProfileFacts, incoming: ProfileFacts) -> ProfileFacts:
    return ProfileFacts(
        summary=base.summary or incoming.summary,
        skills=_merge_strings(base.skills, incoming.skills),
        experience=_keyed_merge(base.experience, incoming.experience, ("company", "title"), "exp"),
        projects=_keyed_merge(base.projects, incoming.projects, ("name",), "prj"),
        education=_keyed_merge(
            base.education, incoming.education, ("institution", "degree"), "edu"
        ),
        achievements=_merge_bullets(base.achievements, incoming.achievements, "ach"),
        certifications=_merge_bullets(base.certifications, incoming.certifications, "cert"),
        languages=_merge_strings(base.languages, incoming.languages),
    )


def ensure_ids(facts: ProfileFacts) -> ProfileFacts:
    """Assign ids to anything the student added by hand in the editor."""
    return merge_facts(ProfileFacts(), facts)


__all__ = ["Education", "Experience", "Project", "ensure_ids", "merge_facts", "norm"]
