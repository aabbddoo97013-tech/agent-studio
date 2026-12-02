"""Agent Skills loader (Anthropic "Agent Skills" open format: a folder with SKILL.md).

Progressive disclosure: the system prompt lists skill names + one-line descriptions, and the model
calls ``load_skill(name)`` only when a skill is relevant, so the full instructions never bloat the
context by default.  Skills live in ``skills/<pack>/<name>/`` (vendored by scripts/fetch_skills.py).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from . import config


def _frontmatter(text: str) -> tuple[str, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.DOTALL)
    if not m:
        return "", ""
    block = m.group(1)

    def _field(key: str) -> str:
        m = re.search(rf"^{key}:\s*(.*?)(?=^\w[\w-]*:|\Z)", block, re.MULTILINE | re.DOTALL)
        if not m:
            return ""
        value = m.group(1).strip()
        # folded scalars (">-" / "|") and quoted strings
        value = re.sub(r"^[>|][-+]?\s*\n?", "", value)
        return value.strip().strip("\"'").replace("\n", " ").strip()

    return _field("name"), _field("description")


@dataclass(frozen=True)
class Skill:
    name: str
    description: str
    pack: str
    category: str
    path: Path
    source_repo: str
    source_path: str
    license: str

    @property
    def source_url(self) -> str:
        return f"{self.source_repo}/blob/HEAD/{self.source_path}" if self.source_repo else ""

    def read(self) -> str:
        return (self.path / "SKILL.md").read_text(encoding="utf-8", errors="replace")

    def references(self) -> list[str]:
        return sorted(
            str(p.relative_to(self.path)).replace("\\", "/")
            for p in self.path.rglob("*")
            if p.is_file() and p.name not in ("SKILL.md", "SOURCE.md") and p.suffix.lower() in (".md", ".yaml", ".yml", ".json", ".txt")
        )

    def read_reference(self, rel: str) -> Optional[str]:
        target = (self.path / rel).resolve()
        if self.path.resolve() not in target.parents or not target.is_file():
            return None
        return target.read_text(encoding="utf-8", errors="replace")


def _norm_name(name: str) -> str:
    return re.sub(r"[\s/:]+", "-", name.strip().lower())


class SkillLibrary:
    def __init__(self, root: Path = config.SKILLS_DIR) -> None:
        self.root = root
        self._skills: dict[str, Skill] = {}
        self._load()

    def _load(self) -> None:
        index_file = self.root / "index.json"
        entries: list[dict] = []
        if index_file.is_file():
            try:
                entries = json.loads(index_file.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                entries = []
        if not entries:  # fall back to scanning the tree
            for skill_file in sorted(self.root.glob("*/*/SKILL.md")):
                name, description = _frontmatter(skill_file.read_text(encoding="utf-8", errors="replace"))
                entries.append(dict(name=name or skill_file.parent.name, description=description, pack=skill_file.parent.parent.name,
                                    dir=str(skill_file.parent), source_repo="", source_path="", license="", category=""))
        for e in entries:
            path = Path(e.get("dir") or "")
            if not path.is_absolute():
                path = config.PROJECT_ROOT / path
            if not (path / "SKILL.md").is_file():
                continue
            name = _norm_name(e.get("name") or path.name)
            skill = Skill(name=name, description=(e.get("description") or "").strip(), pack=e.get("pack", path.parent.name),
                          category=e.get("category", ""), path=path, source_repo=e.get("source_repo", ""),
                          source_path=e.get("source_path", ""), license=e.get("license", ""))
            self._skills[name] = skill
            if "::" in (e.get("name") or ""):  # keep the raw name addressable too
                self._skills.setdefault(_norm_name(e["name"].replace("::", "-")), skill)

    def __len__(self) -> int:
        return len({id(s) for s in self._skills.values()})

    def all(self) -> list[Skill]:
        seen: dict[str, Skill] = {}
        for s in self._skills.values():
            seen.setdefault(s.path.name, s)
        return sorted(seen.values(), key=lambda s: (s.category, s.pack, s.name))

    def get(self, name: str) -> Optional[Skill]:
        key = _norm_name(name)
        if key in self._skills:
            return self._skills[key]
        for s in self.all():  # tolerate "pack/name" or partial matches
            if key.endswith(s.name) or s.name.endswith(key.split("/")[-1]):
                return s
        return None

    def packs(self) -> list[str]:
        return sorted({s.pack for s in self.all()})

    def summary_for_prompt(self, max_desc: int = 150) -> str:
        lines: list[str] = []
        for s in self.all():
            desc = s.description.split(". ")[0][:max_desc]
            lines.append(f"- `{s.name}` ({s.pack}): {desc}")
        return "\n".join(lines)


_library: Optional[SkillLibrary] = None


def get_library() -> SkillLibrary:
    global _library
    if _library is None:
        _library = SkillLibrary()
    return _library
