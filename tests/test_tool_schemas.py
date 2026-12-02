"""Every tool's JSON schema must agree with its function signature (the registry calls func(**args))."""
import inspect

from agent_studio.tools import build_default_registry


def test_schema_properties_are_valid_function_parameters():
    registry = build_default_registry()
    for tool in registry.tools:
        params = inspect.signature(tool.func).parameters
        accepts_kwargs = any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values())
        for prop in tool.parameters.get("properties", {}):
            assert accepts_kwargs or prop in params, (
                f"tool '{tool.name}': schema property '{prop}' is not a parameter of {tool.func.__name__}{inspect.signature(tool.func)}"
            )
        for required in tool.parameters.get("required", []):
            assert required in tool.parameters["properties"], f"tool '{tool.name}': required '{required}' missing from properties"


def test_every_tool_runs_with_schema_shaped_arguments(workspace):
    registry = build_default_registry(timeout=10)
    sample = {
        "calculator": {"expression": "2 + 2"},
        "current_datetime": {"timezone": "Africa/Algiers"},
        "get_weather": {"city": "Algiers", "days": 1},
        "wikipedia_search": {"query": "Algeria", "lang": "en"},
        "web_search": {"query": "Algeria", "max_results": 2},
        "list_files": {},
        "read_file": {"filename": "x.txt"},
        "write_file": {"filename": "x.txt", "content": "hi"},
        "save_memory": {"content": "hello", "key": "k"},
        "recall_memory": {"key": "k"},
        "forget_memory": {"key": "k"},
        "read_url": {"url": "https://example.invalid"},
        "firecrawl_scrape": {"url": "https://example.invalid"},
        "firecrawl_search": {"query": "x"},
        "list_skills": {},
        "load_skill": {"name": "nope"},
        "generate_image": {"prompt": "a cat"},
        "generate_video": {"prompt": "a cat"},
        "comfyui_run": {"workflow": "{}", "prompt": "a cat"},
        "delegate": {"agent": "ffmpeg", "task": "-version"},
        "phone_lookup": {"phone": "+213555123456", "web": False},
        "username_search": {"username": "nobody-xyz-404", "scope": "fast", "web": False},
        "n8n_webhook": {"workflow": "test-flow"},        # not configured → ERROR text, no network
        "supabase_query": {"table": ""},                  # not configured → ERROR text, no network
        "supabase_insert": {"table": "t", "rows": [{"a": 1}]},  # writes disabled → ERROR text
    }
    for tool in registry.tools:
        args = {k: v for k, v in sample[tool.name].items() if k in tool.parameters.get("properties", {})}
        out = tool.run(**args)
        if isinstance(out, dict):  # media-style tools return {"text": ..., "files": [...]}
            out = out["text"]
        assert isinstance(out, str) and out, tool.name
        assert "unexpected keyword argument" not in out, f"{tool.name}: {out}"
