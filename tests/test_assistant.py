import json

import pytest

from alumni_connect import assistant


@pytest.fixture
def llm(app, monkeypatch):
    """Fake OpenAI: replays scripted replies and records what the app sent."""
    app.config["OPENAI_API_KEY"] = "test-key"
    assistant._hits.clear()
    calls = []
    script = []

    def fake_call(messages, tools):
        calls.append({"messages": [dict(m) for m in messages], "tools": [t["function"]["name"] for t in tools]})
        return script.pop(0) if script else {"content": "Woof!"}

    monkeypatch.setattr(assistant, "call_llm", fake_call)
    return {"calls": calls, "script": script}


def tool_call(name, **arguments):
    return {"content": None, "tool_calls": [{"id": "call_1", "type": "function",
                                             "function": {"name": name, "arguments": json.dumps(arguments)}}]}


def chat(client, text):
    return client.post("/assistant/chat", json={"messages": [{"role": "user", "content": text}]})


def tool_result(call):
    return json.loads(call["messages"][-1]["content"])


def test_widget_is_on_every_page(client):
    html = client.get("/").get_data(as_text=True)
    assert 'class="buddy"' in html and 'name="csrf-token"' in html and "js/assistant.js" in html


def test_without_a_key_buddy_answers_from_built_in_help(client, app):
    assistant._hits.clear()
    response = chat(client, "How do I join as a student?")
    assert response.status_code == 200
    data = response.get_json()
    assert data["mode"] == "basic" and "/student/register" in data["reply"]


@pytest.mark.parametrize("role, question, expected", [
    ("student", "I forgot my password", "admin"),
    ("student", "How do I connect with alumni?", "Send connection request"),
    ("student", "what does the match % mean", "70%"),
    ("student", "my request was declined, can I send again?", "can't be re-sent"),
    ("alumni", "how do i show my linkedin to students", "Let students"),
    ("alumni", "how do I accept requests", "Accept"),
    ("admin", "How do I approve new accounts?", "/admin/"),
    ("admin", "reset password for a user", "reset-password"),
    ("student", "I got an error saying the form expired", "reload"),
])
def test_offline_help_answers_common_questions(client, make_user, login, role, question, expected):
    assistant._hits.clear()
    login(make_user(role))
    assert expected in chat(client, question).get_json()["reply"]


def test_offline_profile_review_and_alumni_search(client, make_user, login):
    assistant._hits.clear()
    make_user("alumni", full_name="Asha Rao", skills="Python, SQL", job_title="Data Engineer")
    login(make_user("student", skills=""))
    assert "skills" in chat(client, "How can I improve my profile?").get_json()["reply"]
    assert "Asha Rao" in chat(client, "who knows Python").get_json()["reply"]


def test_offline_admin_pending_list(client, make_user, login):
    assistant._hits.clear()
    make_user("student", approved=False, full_name="New Student")
    login(make_user("admin"))
    assert "New Student" in chat(client, "Who is waiting for approval?").get_json()["reply"]


def test_offline_unknown_question_falls_back_to_guide(client):
    assistant._hits.clear()
    reply = chat(client, "zebra quantum pancakes").get_json()["reply"]
    assert "/student/register" in reply and "admin" in reply


def test_help_topics_target_known_audiences():
    known = {"visitor", "pending", "student", "alumni", "admin"}
    for topic in assistant.help_topics.TOPICS:
        assert topic["who"] is None or set(topic["who"]) <= known, topic["id"]


def test_llm_can_search_help(client, llm):
    llm["script"] += [tool_call("search_help", question="forgot password"), {"content": "Ask the admin."}]
    chat(client, "I forgot my password")
    assert "search_help" in llm["calls"][0]["tools"]
    assert "admin" in tool_result(llm["calls"][1])["topics"][0]["answer"]


def test_empty_message_is_rejected(client, llm):
    response = client.post("/assistant/chat", json={"messages": []})
    assert response.status_code == 400


def test_general_questions_go_to_the_model_and_markdown_is_cleaned(client, llm):
    llm["script"] += [{"content": "<think>hmm</think>A **data scientist** builds models."}]
    response = chat(client, "What is the difference between a data analyst and a data scientist?")
    assert response.get_json() == {"reply": "A data scientist builds models.", "mode": "ai"}


def test_live_lookups_stay_instant_even_with_a_model(client, llm, make_user, login):
    make_user("alumni", full_name="Asha Rao", skills="Python")
    login(make_user("student", skills="Python"))
    reply = chat(client, "match me with similar alumni").get_json()
    assert "Asha Rao" in reply["reply"] and reply["mode"] == "basic" and llm["calls"] == []


def test_local_model_used_when_no_key(app, monkeypatch):
    app.config.update(OLLAMA_URL="http://127.0.0.1:11434", OLLAMA_MODEL="qwen3:8b")
    monkeypatch.setattr(assistant, "ollama_available", lambda base: True)
    with app.test_request_context():
        url, headers, model, provider = assistant.llm_endpoint()
    assert url.endswith("/v1/chat/completions") and model == "qwen3:8b" and provider == "local" and headers == {}
    monkeypatch.setattr(assistant, "ollama_available", lambda base: False)
    with app.test_request_context():
        assert assistant.llm_endpoint() is None


def test_local_model_gets_site_facts_in_one_call_and_bad_links_removed(client, app, monkeypatch, make_user, login):
    app.config.update(OLLAMA_URL="http://127.0.0.1:11434", OLLAMA_MODEL="qwen3:8b")
    monkeypatch.setattr(assistant, "ollama_available", lambda base: True)
    assistant._hits.clear()
    login(make_user("student"))
    seen = []

    def fake_call(messages, tools):
        seen.append((messages, tools))
        return {"content": "Wait a little, then try another mentor. See /site-guide/ or /connections/."}

    monkeypatch.setattr(assistant, "call_llm", fake_call)
    reply = chat(client, "my connection request has had no reply for a week, what should i do?").get_json()
    messages, tools = seen[0]
    assert tools is None and len(seen) == 1
    assert "can't be re-sent" in messages[0]["content"]
    assert "/site-guide/" not in reply["reply"] and "/connections/" in reply["reply"] and reply["mode"] == "ai"


def test_visitor_only_gets_site_help(client, llm):
    llm["script"] += [tool_call("my_profile"), {"content": "Join at /student/register"}]
    response = chat(client, "show my profile")
    assert response.get_json()["reply"] == "Join at /student/register"
    assert llm["calls"][0]["tools"] == ["search_help", "site_guide"]
    assert "not available" in tool_result(llm["calls"][1])["error"]


def test_student_tools_and_search_hide_private_data(client, llm, make_user, login):
    student = make_user("student", skills="Python")
    make_user("alumni", full_name="Asha Rao", skills="Python, SQL", job_title="Data Engineer")
    make_user("alumni", approved=False, full_name="Hidden Person", skills="Python")
    login(student)
    llm["script"] += [tool_call("search_alumni", query="Python"), {"content": "Found Asha."}]
    assert chat(client, "tell me about python people here").get_json()["reply"] == "Found Asha."
    assert set(llm["calls"][0]["tools"]) == {"search_help", "site_guide", "my_profile", "search_alumni",
                                             "match_profiles", "career_path", "find_mentors", "find_jobs",
                                             "upcoming_events"}
    result = tool_result(llm["calls"][1])
    assert [person["name"] for person in result["alumni"]] == ["Asha Rao"]
    assert "@" not in json.dumps(result)


def test_my_profile_lists_empty_fields(client, llm, make_user, login):
    login(make_user("student", skills=""))
    llm["script"] += [tool_call("my_profile"), {"content": "Add skills."}]
    chat(client, "can you look at my details and tell me what to add")
    assert "skills" in tool_result(llm["calls"][1])["empty_fields"]


def test_admin_sees_pending_approvals(client, llm, make_user, login):
    make_user("student", approved=False, full_name="New Student")
    login(make_user("admin"))
    llm["script"] += [tool_call("pending_approvals"), {"content": "One waiting."}]
    chat(client, "anyone in the queue for me?")
    result = tool_result(llm["calls"][1])
    assert result["total"] == 1 and result["accounts"][0]["name"] == "New Student"


def test_llm_failure_falls_back_to_built_in_help(client, app, monkeypatch):
    app.config["OPENAI_API_KEY"] = "test-key"
    assistant._hits.clear()
    monkeypatch.setattr(assistant, "call_llm", lambda messages, tools: None)
    response = chat(client, "How do I join as a student?")
    assert response.status_code == 200 and response.get_json()["mode"] == "basic"


def test_rate_limit(client, llm, app):
    app.config["ASSISTANT_RATE_LIMIT"] = (2, 600)
    assert chat(client, "1").status_code == 200
    assert chat(client, "2").status_code == 200
    assert chat(client, "3").status_code == 429


def test_expired_token_can_be_refreshed():
    from alumni_connect import create_app
    from alumni_connect.extensions import db
    app = create_app({"TESTING": True, "SECRET_KEY": "test-only", "SQLALCHEMY_DATABASE_URI": "sqlite://"})
    with app.app_context():
        db.create_all()
        client = app.test_client()
        assistant._hits.clear()
        body = {"messages": [{"role": "user", "content": "How do I join as a student?"}]}
        stale = client.post("/assistant/chat", json=body, headers={"X-CSRFToken": "expired"})
        assert stale.status_code == 400
        token = client.get("/assistant/token").get_json()["token"]
        fresh = client.post("/assistant/chat", json=body, headers={"X-CSRFToken": token})
        assert fresh.status_code == 200 and "/student/register" in fresh.get_json()["reply"]


def test_gemini_key_selects_gemini_with_minimal_thinking(client, app, monkeypatch, make_user, login):
    app.config.update(GEMINI_API_KEY="g-key", GEMINI_MODEL="gemini-flash-latest")
    with app.test_request_context():
        url, headers, model, provider = assistant.llm_endpoint()
    assert url.startswith("https://generativelanguage.googleapis.com/") and provider == "gemini"
    assert headers == {"Authorization": "Bearer g-key"} and model == "gemini-flash-latest"
    sent = []

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b'{"choices": [{"message": {"content": "Hi there"}}]}'

    def fake_urlopen(request_, timeout):
        sent.append(json.loads(request_.data))
        return Reply()

    monkeypatch.setattr(assistant.urllib.request, "urlopen", fake_urlopen)
    assistant._hits.clear()
    login(make_user("student"))
    assert chat(client, "Explain what a good resume looks like").get_json()["mode"] == "ai"
    assert sent and sent[0]["reasoning_effort"] == "minimal"
    page = client.get("/feed/").get_data(as_text=True)
    assert "sent to Google Gemini" in page
