"""Skills tools: list the installed Agent Skills and load one (progressive disclosure)."""
from __future__ import annotations

from .. import config
from ..skills import get_library
from . import Tool

MAX_SKILL_CHARS = 18_000


def list_skills(category: str | None = None) -> str:
    lib = get_library()
    skills = lib.all()
    if category:
        skills = [s for s in skills if category.lower() in s.category.lower() or category.lower() in s.pack.lower()]
    if not skills:
        return f"No skills installed under '{category}'. / لا توجد مهارات بهذا التصنيف."
    groups: dict[str, list[str]] = {}
    for s in skills:
        groups.setdefault(s.category or s.pack, []).append(f"  - `{s.name}` — {s.description.split('. ')[0][:160]}")
    header = f"Installed skills ({len(skills)}). Call load_skill(name) to read the full instructions when one matches the task.\n"
    return header + "\n".join(f"[{g}]\n" + "\n".join(v) for g, v in groups.items())


def load_skill(name: str, reference: str | None = None) -> str:
    lib = get_library()
    skill = lib.get(name)
    if skill is None:
        return f"ERROR: no skill named '{name}'. Available: {', '.join(s.name for s in lib.all())}"
    if reference:
        text = skill.read_reference(reference)
        if text is None:
            return f"ERROR: reference '{reference}' not found in skill '{skill.name}'. Files: {', '.join(skill.references()) or 'none'}"
        return f"# {skill.name} — {reference}\n{text[:MAX_SKILL_CHARS]}"
    content = skill.read()
    refs = skill.references()
    header = f"Skill `{skill.name}` · pack {skill.pack} · source {skill.source_url or skill.source_repo} · license {skill.license or 'see source'}\n"
    footer = ("\n\n---\nReference files you can request with load_skill(name, reference=<path>):\n" + "\n".join(f"- {r}" for r in refs[:60])) if refs else ""
    truncated = "\n\n[truncated — ask for a specific reference file for details]" if len(content) > MAX_SKILL_CHARS else ""
    return header + "\n" + content[:MAX_SKILL_CHARS] + truncated + footer


LIST_SKILLS_TOOL = Tool(
    name="list_skills",
    description="List the Agent Skills installed in this workspace (grouped by category) with one-line descriptions. / اعرض المهارات المتاحة.",
    parameters={
        "type": "object",
        "properties": {"category": {"type": "string", "description": "Optional category or pack filter, e.g. 'design', 'SEO', 'superpowers'."}},
    },
    func=list_skills,
    category="skills",
)
LOAD_SKILL_TOOL = Tool(
    name="load_skill",
    description=(
        "Load the full instructions of an Agent Skill (SKILL.md) and follow them for the current task — design, SEO, "
        "video/ffmpeg, security audit, planning, TDD, Instagram, tutoring… Load BEFORE doing specialised work; "
        "pass `reference` to read one of the skill's reference files listed in the output. / حمّل مهارة واتبع تعليماتها."
    ),
    parameters={
        "type": "object",
        "properties": {
            "name": {"type": "string", "description": "Skill name as returned by list_skills, e.g. 'seo-audit', 'impeccable', 'ffmpeg-skill'."},
            "reference": {"type": "string", "description": "Optional path of a reference file inside the skill (e.g. 'reference/colorize.md')."},
        },
        "required": ["name"],
    },
    func=load_skill,
    category="skills",
)

__all__ = ["list_skills", "load_skill", "LIST_SKILLS_TOOL", "LOAD_SKILL_TOOL", "config"]
