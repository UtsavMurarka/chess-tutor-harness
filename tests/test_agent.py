import httpx2
import openai
import pytest
from openai.types.chat import ChatCompletion

from backend import agent, tools

SYS = {"role": "system", "content": "You are a tutor."}
USER = {"role": "user", "content": "Why?"}


class FakeClient:
    """Stands in for OpenAI(): records each request and returns scripted replies."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []
        self.chat = self
        self.completions = self

    def create(self, **kw):
        self.calls.append({**kw, "messages": list(kw["messages"])})  # copy: run_agent keeps appending
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def completion(content=None, tool_calls=None, finish_reason="stop"):
    message = {"role": "assistant", "content": content, "tool_calls": tool_calls}
    return ChatCompletion.model_validate({
        "id": "x", "object": "chat.completion", "created": 0, "model": "m",
        "choices": [{"index": 0, "finish_reason": finish_reason, "message": message}],
    })


def call(id, name, args):
    return {"id": id, "type": "function", "function": {"name": name, "arguments": args}}


@pytest.fixture(autouse=True)
def fake_tools(monkeypatch):
    monkeypatch.setattr(tools, "run_tool", lambda name, args: {"ok": True})


def test_text_reply_uses_one_request():
    events, used = agent.run_agent(FakeClient([completion("hi")]), [SYS, USER], 4)
    assert used == 1 and events == [{"type": "text", "text": "hi"}]


def test_tool_round_then_text():
    msgs = [SYS, USER]
    fake = FakeClient([completion(tool_calls=[call("c1", "save_note", '{"text":"x"}')]), completion("done")])
    events, used = agent.run_agent(fake, msgs, 4)
    assert used == 2 and [e["type"] for e in events] == ["tool", "text"]
    assert msgs[3] == {"role": "tool", "tool_call_id": "c1", "content": '{"ok": true}'}
    assert len(fake.calls[1]["messages"]) == 4  # the second request carries the tool result


def test_last_request_forbids_tools():
    fake = FakeClient([completion("hi")])
    agent.run_agent(fake, [SYS, USER], 1)
    assert fake.calls[0]["tool_choice"] == "none"


def test_last_request_tells_the_model_to_answer_now():
    msgs = [SYS, USER]
    fake = FakeClient([completion("hi")])
    agent.run_agent(fake, msgs, 1)
    assert fake.calls[0]["messages"][-1] == agent.ANSWER_NOW
    assert agent.ANSWER_NOW not in msgs  # sent with that request only, not kept in the history


def test_stops_at_budget():
    loop = [completion(tool_calls=[call(f"c{i}", "save_note", "{}")]) for i in range(3)]
    events, used = agent.run_agent(FakeClient(loop), [SYS, USER], 3)
    assert used == 3 and events[-1] == agent.notice("Stopped: request limit reached.")


def test_api_error_charges_nothing_and_appends_nothing():
    msgs = [SYS, USER]
    err = openai.APIConnectionError(request=httpx2.Request("POST", "http://x"))
    events, used = agent.run_agent(FakeClient([err]), msgs, 4)
    assert used == 0 and msgs == [SYS, USER] and events[0]["type"] == "notice"


def test_cut_off_reply_adds_notice():
    events, _ = agent.run_agent(FakeClient([completion("hal", finish_reason="length")]), [SYS, USER], 4)
    assert events[-1] == agent.notice("The reply was cut off.")
