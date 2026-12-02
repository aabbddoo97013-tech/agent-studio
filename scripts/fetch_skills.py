#!/usr/bin/env python3
"""Vendor third-party Agent Skills (SKILL.md + markdown references) into ./skills.

Only text files are vendored (.md/.yaml/.yml/.json/.txt) — no scripts, no binaries.
Every skill is recorded in skills/index.json with its source repo, path and license.

Sources are resolved without the GitHub REST API (no token, no rate limit):
  1. a local tree-only clone at --clone-dir/<owner>_<repo>  (git ls-tree / git show), else
  2. the repository tarball from codeload.github.com (only the needed text files are extracted).

Usage:  python scripts/fetch_skills.py [--clone-dir /tmp/skills-src]
"""
from __future__ import annotations

import argparse
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
SKILLS_DIR = ROOT / "skills"
TEXT_EXT = {".md", ".yaml", ".yml", ".json", ".txt"}
SKIP_DIRS = {"scripts", "assets", "data", "eval", "tests", "site", "docs"}
MAX_FILE_BYTES = 200_000

# pack -> repo, license, category, list of skill directories (or a SKILL.md file path)
PACKS: dict[str, dict] = {
    "anthropics": dict(repo="anthropics/skills", license="Apache-2.0 (see repo)", category="بناء وتطوير المهارات",
                       dirs=["skills/skill-creator", "skills/frontend-design", "skills/mcp-builder", "skills/webapp-testing"]),
    "superpowers": dict(repo="obra/superpowers", license="MIT", category="منهجية التطوير",
                        dirs=["skills/brainstorming", "skills/writing-plans", "skills/systematic-debugging",
                              "skills/test-driven-development", "skills/verification-before-completion",
                              "skills/dispatching-parallel-agents", "skills/subagent-driven-development"]),
    "hallmark": dict(repo="Nutlope/hallmark", license="MIT", category="تصميم الواجهات", dirs=["skills/hallmark"]),
    "impeccable": dict(repo="pbakaus/impeccable", license="Apache-2.0", category="تصميم الواجهات", dirs=["plugin/skills/impeccable"]),
    "stitch": dict(repo="google-labs-code/stitch-skills", license="Apache-2.0", category="تصميم الواجهات",
                   dirs=["plugins/stitch-design/skills/generate-design", "plugins/stitch-utilities/skills/design-md",
                         "plugins/stitch-utilities/skills/enhance-prompt", "plugins/stitch-build/skills/remotion"]),
    "cloudflare": dict(repo="cloudflare/security-audit-skill", license="MIT", category="الأمن", dirs=["skills/security-audit"]),
    "bughunter": dict(repo="elementalsouls/Claude-BugHunter", license="MIT", category="الأمن",
                      dirs=["skills/bb-methodology", "skills/evidence-hygiene"]),
    "ffmpeg": dict(repo="kajisho5/ffmpeg-skill", license="MIT", category="الوسائط", dirs=["skills/ffmpeg-skill"]),
    "claude-seo": dict(repo="AgriciDaniel/claude-seo", license="MIT", category="التسويق",
                       dirs=["skills/seo-audit", "skills/seo-content-brief", "skills/seo-agentic", "skills/seo-cluster"]),
    "instagram": dict(repo="Jakeschincariol/instagram-agent-skill", license="MIT", category="التسويق",
                      dirs=["skills/ig-plan", "skills/ig-reel", "skills/ig-caption", "skills/ig-viral"]),
    "rea-video": dict(repo="JuneYaooo/rea-video", license="Apache-2.0", category="الوسائط", dirs=["skills/rea-video"]),
    "hyperframes": dict(repo="heygen-com/hyperframes", license="Apache-2.0", category="الوسائط",
                        dirs=["skills/hyperframes", "skills/hyperframes-cli", "skills/slideshow",
                              "skills/captions-overlay", "skills/remotion-to-hyperframes", "skills/media-use"]),
    "deeptutor": dict(repo="HKUDS/DeepTutor", license="Apache-2.0", category="التعليم", dirs=["SKILL.md"]),
    "cli-anything": dict(repo="HKUDS/CLI-Anything", license="Apache-2.0", category="أدوات CLI",
                         dirs=["cli-hub-meta-skill", "comfyui/agent-harness/cli_anything/comfyui/skills"]),
}


# ----------------------------------------------------------------------------- sources
class Source:
    """Lists and reads text files of one repository (local clone preferred, tarball otherwise)."""

    def __init__(self, repo: str, clone_dir: Path | None):
        self.repo = repo
        self.clone = (clone_dir / repo.replace("/", "_")) if clone_dir else None
        self._tar: dict[str, bytes] | None = None

    @property
    def _git(self) -> bool:
        return bool(self.clone and (self.clone / ".git").exists())

    def _tarball(self) -> dict[str, bytes]:
        if self._tar is None:
            url = f"https://codeload.github.com/{self.repo}/tar.gz/HEAD"
            req = urllib.request.Request(url, headers={"User-Agent": "AgentStudio-skills-fetcher/0.1"})
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = resp.read()
            files: dict[str, bytes] = {}
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
                for member in tar.getmembers():
                    if not member.isfile() or member.size > MAX_FILE_BYTES:
                        continue
                    rel = member.name.split("/", 1)[1] if "/" in member.name else member.name
                    if not self._keep(rel):
                        continue
                    files[rel] = tar.extractfile(member).read()  # type: ignore[union-attr]
            self._tar = files
        return self._tar

    def _keep(self, path: str, size: int | None = None) -> bool:
        p = PurePosixPath(path)
        if p.suffix.lower() not in TEXT_EXT or any(part.startswith(".") or part in SKIP_DIRS for part in p.parts):
            return False
        return size is None or size <= MAX_FILE_BYTES

    def list_dir(self, dir_path: str) -> list[str]:
        if self._git:
            # tree-only clones have no blob sizes (-l would fetch every blob); rely on SKIP_DIRS instead
            out = subprocess.run(["git", "-C", str(self.clone), "ls-tree", "-r", "--name-only", "HEAD", "--", dir_path],
                                 capture_output=True, text=True, check=True).stdout
            return [p for p in out.splitlines() if self._keep(p)]
        prefix = dir_path.rstrip("/") + "/"
        blobs = self._tarball()
        return sorted(p for p in blobs if p.startswith(prefix) and self._keep(p, len(blobs[p])))

    def read(self, path: str) -> str | None:
        try:
            if self._git:
                return subprocess.run(["git", "-C", str(self.clone), "show", f"HEAD:{path}"],
                                      capture_output=True, text=True, check=True, timeout=60).stdout
            blob = self._tarball().get(path)
            return blob.decode("utf-8", errors="replace") if blob is not None else None
        except (subprocess.SubprocessError, KeyError) as exc:
            print(f"    ! cannot read {self.repo}/{path}: {exc}")
            return None


def parse_frontmatter(text: str) -> tuple[str, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.DOTALL)
    if not m:
        return "", ""
    block = m.group(1)
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(block) or {}
        return str(data.get("name", "") or ""), str(data.get("description", "") or "")
    except Exception:  # noqa: BLE001
        name = re.search(r"^name:\s*(.+)$", block, re.MULTILINE)
        desc = re.search(r"^description:\s*(.+)$", block, re.MULTILINE)
        return (name.group(1).strip().strip("\"'") if name else ""), (desc.group(1).strip().strip("\"'")[:500] if desc else "")


# ----------------------------------------------------------------------------- vendoring
def vendor_skill(pack: str, info: dict, target: str, src: Source) -> dict | None:
    is_file = target.endswith(".md")
    skill_name = pack if is_file else Path(target).name
    out_dir = SKILLS_DIR / pack / skill_name
    files = [target] if is_file else src.list_dir(target)
    if not is_file and f"{target.rstrip('/')}/SKILL.md" not in files:
        print(f"    ! no SKILL.md in {info['repo']}/{target} — skipped")
        return None
    written, skill_text = 0, ""
    for path in files:
        text = src.read(path)
        if text is None:
            continue
        rel = Path("SKILL.md") if is_file else Path(path).relative_to(target)
        dest = out_dir / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text, encoding="utf-8")
        written += 1
        if rel.name == "SKILL.md":
            skill_text = text
    if not skill_text:
        return None
    name, description = parse_frontmatter(skill_text)
    (out_dir / "SOURCE.md").write_text(
        f"Source: https://github.com/{info['repo']}/blob/HEAD/{target}\nLicense: {info['license']}\n"
        f"Pack: {pack} · vendored by scripts/fetch_skills.py (markdown only — scripts/assets live in the upstream repo).\n",
        encoding="utf-8",
    )
    return {
        "name": name or skill_name,
        "description": description,
        "pack": pack,
        "dir": str(out_dir.relative_to(ROOT)),
        "skill_file": str((out_dir / "SKILL.md").relative_to(ROOT)),
        "source_repo": f"https://github.com/{info['repo']}",
        "source_path": target,
        "license": info["license"],
        "category": info["category"],
        "files": written,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--clone-dir", type=Path, default=None, help="directory with tree-only clones <owner>_<repo>")
    args = ap.parse_args()
    if SKILLS_DIR.exists():
        for old in SKILLS_DIR.iterdir():
            if old.is_dir():
                for sub in old.iterdir():
                    if sub.is_dir():
                        for f in sub.rglob("*"):
                            if f.is_file():
                                f.unlink()
                        for d in sorted((p for p in sub.rglob("*") if p.is_dir()), reverse=True):
                            d.rmdir()
                        sub.rmdir()
    index: list[dict] = []
    for pack, info in PACKS.items():
        print(f"== {pack} ({info['repo']})")
        src = Source(info["repo"], args.clone_dir)
        for target in info["dirs"]:
            entry = vendor_skill(pack, info, target, src)
            if entry:
                index.append(entry)
                print(f"    ✓ {entry['name']:40} {entry['files']} file(s)")
    # keep packs that are not vendored from GitHub (e.g. the hand-written "local-ai" pack)
    index_file = SKILLS_DIR / "index.json"
    if index_file.is_file():
        try:
            kept = [e for e in json.loads(index_file.read_text(encoding="utf-8")) if e.get("pack") not in PACKS]
            index = kept + index
        except (ValueError, OSError):
            pass
    SKILLS_DIR.mkdir(exist_ok=True)
    index_file.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n{len(index)} skills vendored → {SKILLS_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
