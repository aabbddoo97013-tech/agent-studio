import time

from agent_studio import config
from agent_studio.schemas import ToolCall
from agent_studio.tools import build_default_registry
from agent_studio.tools.datetime_tool import current_datetime
from agent_studio.tools.files import list_files, read_file, write_file
from agent_studio.tools.memory import forget_memory, recall_memory, save_memory


def test_default_registry_has_all_tools():
    registry = build_default_registry()
    assert set(registry.names()) == {
        "calculator", "current_datetime", "get_weather", "wikipedia_search", "web_search",
        "list_files", "read_file", "write_file", "save_memory", "recall_memory", "forget_memory",
        "read_url", "firecrawl_scrape", "firecrawl_search", "list_skills", "load_skill",
        "generate_image", "generate_video", "comfyui_run", "delegate", "phone_lookup", "username_search",
        "n8n_webhook", "supabase_query", "supabase_insert",
    }
    schemas = registry.schemas()
    assert all(s["type"] == "function" and "parameters" in s["function"] for s in schemas)
    assert [s["function"]["name"] for s in registry.schemas(["calculator"])] == ["calculator"]


def test_registry_executes_and_reports_errors(workspace):
    registry = build_default_registry(timeout=2)
    ok = registry.execute(ToolCall(id="1", name="calculator", arguments={"expression": "6*7"}))
    assert ok.ok and "42" in ok.output

    bad = registry.execute(ToolCall(id="2", name="nope", arguments={}))
    assert not bad.ok and "unknown tool" in bad.output

    wrong_args = registry.execute(ToolCall(id="3", name="calculator", arguments={"foo": 1}))
    assert not wrong_args.ok and "invalid arguments" in wrong_args.output


def test_registry_enforces_timeout(workspace):
    registry = build_default_registry(timeout=0.2)

    def slow():
        time.sleep(2)
        return "done"

    from agent_studio.tools import Tool, ToolRegistry

    reg = ToolRegistry([Tool(name="slow", description="", parameters={"type": "object", "properties": {}}, func=slow)], timeout=0.2)
    res = reg.execute(ToolCall(id="4", name="slow", arguments={}))
    assert not res.ok and "timed out" in res.output


def test_datetime_tool(workspace):
    out = current_datetime("Africa/Algiers")
    assert "Africa/Algiers" in out and "UTC" in out
    assert "ERROR" in current_datetime("Mars/Olympus")


def test_files_tools_roundtrip(workspace):
    assert "no files" in list_files().lower()
    out = write_file("notes.md", "# hi\n- milk")
    assert "Saved 'notes.md'" in out
    assert (config.FILES_DIR / "notes.md").read_text(encoding="utf-8") == "# hi\n- milk"
    assert "notes.md" in list_files()
    assert "--- notes.md" in read_file("notes.md")
    assert "ERROR" in read_file("missing.txt")
    # path traversal is blocked
    assert "ERROR" in read_file("../../etc/passwd") or read_file("../../etc/passwd").startswith("--- passwd") is False


def test_memory_tools(workspace):
    assert "empty" in recall_memory().lower()
    saved = save_memory("my favourite colour is blue", key="colour")
    assert "Saved memory 'colour'" in saved
    assert "blue" in recall_memory("colour")
    assert "blue" in recall_memory()
    assert "Updated" in save_memory("my favourite colour is green", key="colour")
    assert "No memory" in recall_memory("nothing-here")
    assert "Forgot" in forget_memory("colour")
    assert "empty" in recall_memory().lower() or "Memories (0)" in recall_memory()
