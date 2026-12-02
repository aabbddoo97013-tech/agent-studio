from agent_studio.providers.demo_provider import DemoProvider, extract_city, extract_expression, extract_query

PROVIDER = DemoProvider(default_city="Tizi Ouzou", default_timezone="Africa/Algiers")


def plan(text):
    resp = PROVIDER.chat([{"role": "user", "content": text}])
    return [(c.name, c.arguments) for c in resp.tool_calls], resp.content or ""


def test_calculator_intent_arabic():
    calls, thought = plan("كم يساوي 12 * 8 ؟")
    assert calls == [("calculator", {"expression": "12 * 8"})]
    assert "calculator" in thought


def test_calculator_intent_english():
    calls, _ = plan("please calculate 18% of 2450 + 37")
    assert calls[0][0] == "calculator"
    assert "2450" in calls[0][1]["expression"]


def test_weather_intent_arabic_extracts_city():
    calls, _ = plan("ما هو الطقس في تيزي وزو اليوم؟")
    assert calls[0][0] == "get_weather"
    assert calls[0][1]["city"] == "تيزي وزو"


def test_weather_intent_english():
    calls, _ = plan("what's the weather in Paris tomorrow?")
    assert calls[0][0] == "get_weather"
    assert calls[0][1]["city"].lower() == "paris"
    assert calls[0][1]["days"] == 3


def test_weather_without_city_asks_or_uses_default():
    calls, text = plan("what's the weather?")
    assert calls and calls[0][1]["city"] == "Tizi Ouzou"
    provider = DemoProvider()
    calls, text = provider.chat([{"role": "user", "content": "ما هو الطقس؟"}]).tool_calls, ""
    assert not calls


def test_time_intent():
    calls, _ = plan("ما هو الوقت والتاريخ الآن؟")
    assert calls == [("current_datetime", {"timezone": "Africa/Algiers"})]


def test_memory_intents():
    calls, _ = plan("تذكر أن لوني المفضل هو الأزرق")
    assert calls == [("save_memory", {"content": "لوني المفضل هو الأزرق"})]
    calls, _ = plan("what do you remember?")
    assert calls == [("recall_memory", {})]


def test_file_intents():
    calls, _ = plan("أنشئ ملفاً باسم ideas.md يحوي ثلاث أفكار")
    assert calls[0][0] == "write_file" and calls[0][1]["filename"] == "ideas.md"
    calls, _ = plan("اقرأ الملف ideas.md")
    assert calls == [("read_file", {"filename": "ideas.md"})]
    calls, _ = plan("show me the files")
    assert calls == [("list_files", {})]


def test_wikipedia_intents():
    calls, _ = plan("من هو عبد الحميد بن باديس؟")
    assert calls[0][0] == "wikipedia_search"
    assert "بن باديس" in calls[0][1]["query"] and calls[0][1]["lang"] == "ar"
    calls, _ = plan("who is Albert Einstein?")
    assert calls[0][0] == "wikipedia_search" and calls[0][1]["lang"] == "en"
    assert "einstein" in calls[0][1]["query"].lower()


def test_web_search_intent():
    calls, _ = plan("ابحث في الإنترنت عن أخبار اليوم")
    assert calls[0][0] == "web_search"


def test_help_and_greeting_do_not_call_tools():
    assert plan("مساعدة")[0] == []
    assert plan("what can you do?")[0] == []
    calls, text = plan("مرحبا")
    assert calls == [] and "Agent Studio" in text


def test_fallback_explains_demo_mode():
    calls, text = plan("اشرح لي نظرية الألوان في التصميم")
    assert calls == [] and "الوضع التجريبي" in text


def test_tool_results_are_formatted_as_final_answer():
    messages = [
        {"role": "user", "content": "كم يساوي 12 * 8 ؟"},
        {"role": "assistant", "content": ""},
        {"role": "tool", "tool_call_id": "x", "name": "calculator", "content": "12 * 8 = 96"},
    ]
    resp = PROVIDER.chat(messages)
    assert not resp.tool_calls
    assert "96" in resp.content and "النتيجة" in resp.content


def test_extract_query_strips_trigger():
    assert extract_query("who is Albert Einstein?") == "albert einstein"
    assert extract_query("ما هي عاصمة فرنسا؟") == "عاصمة فرنسا"


def test_extract_city_patterns():
    assert extract_city("weather in London today") == "london"
    assert extract_city("ما هو الطقس في وهران غداً؟") == "وهران"
    assert extract_city("how is the weather?") is None
