from agent_studio.prompts import build_system_prompt
from agent_studio.skills import get_library
from agent_studio.tools.skills_tools import list_skills, load_skill


def test_library_loads_vendored_skills():
    lib = get_library()
    assert len(lib) >= 30, len(lib)
    assert {"superpowers", "impeccable", "hyperframes", "ffmpeg"} <= set(lib.packs())
    s = lib.get("seo-audit")
    assert s is not None and s.pack == "claude-seo" and "audit" in s.description.lower()
    assert s.read().startswith("---") or "# " in s.read()[:200]
    assert lib.get("stitch::generate-design").name == "stitch-generate-design"
    assert lib.get("nope-nothing") is None


def test_skill_tools():
    listing = list_skills()
    assert "Installed skills" in listing and "impeccable" in listing
    loaded = load_skill("ffmpeg-skill")
    assert "Skill `ffmpeg-skill`" in loaded and "Reference files" in loaded or "ffmpeg" in loaded.lower()
    assert "ERROR" in load_skill("does-not-exist")
    # reference file of a skill that has one
    lib = get_library()
    s = lib.get("impeccable")
    refs = s.references()
    if refs:
        assert "ERROR" not in load_skill("impeccable", refs[0]) or "not found" in load_skill("impeccable", refs[0])
    assert "ERROR" in load_skill("impeccable", "../../etc/passwd")


def test_prompt_includes_skills_only_when_tool_enabled():
    summary = get_library().summary_for_prompt()
    assert "`impeccable`" in summary
    p = build_system_prompt("base", ["load_skill", "calculator"], "Africa/Algiers", "Tizi Ouzou", skills_summary=summary)
    assert "Agent Skills" in p and "`seo-audit`" in p
    p2 = build_system_prompt("base", ["calculator"], "Africa/Algiers", "Tizi Ouzou", skills_summary=summary)
    assert "Agent Skills" not in p2
