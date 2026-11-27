"""The harness: a hand-written tool loop over an OpenAI-format chat API (OpenRouter)."""
import json
import os

import openai
from openai import OpenAI

from backend import tools

MODEL = os.environ.get("LLM_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free")
CLIENT = OpenAI(
    base_url=os.environ.get("LLM_BASE_URL", "https://openrouter.ai/api/v1"),
    api_key=os.environ.get("OPENROUTER_API_KEY", "missing"),  # a missing key shows up as a 401 in the chat
    max_retries=2,  # the SDK retries 429s and 5xx with backoff
)


# Sent with the last request only. tool_choice "none" alone isn't enough: the model may still
# write a fake tool call as text instead of answering.
ANSWER_NOW = {"role": "user", "content": "(No tool calls are left. Answer the player now, in plain text.)"}


def notice(text):
    return {"type": "notice", "text": text}


def run_agent(client, messages, budget):
    """Run the tool loop until the model answers in text or the budget runs out.
    Appends to `messages` in place. Returns (events, requests_used)."""
    events, used = [], 0
    while used < budget:
        last = used == budget - 1
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=(messages + [ANSWER_NOW]) if last else messages,
                tools=tools.SCHEMAS,
                tool_choice="none" if last else "auto",  # the last request must be text
                extra_body={"reasoning": {"enabled": True}},  # OpenRouter-specific field
            )
        except openai.RateLimitError:
            events.append(notice("Rate limited, try again shortly."))
            return events, used
        except openai.APIError as e:
            events.append(notice(f"Model error: {e}"))
            return events, used
        if not resp.choices:  # OpenRouter can send an error body instead
            events.append(notice("The model sent no answer. Try again."))
            return events, used

        used += 1
        choice = resp.choices[0]
        msg = choice.message
        messages.append(msg.model_dump(exclude_none=True))  # as returned, incl. reasoning_details

        if not msg.tool_calls:
            events.append({"type": "text", "text": msg.content or ""})
            if choice.finish_reason == "length":
                events.append(notice("The reply was cut off."))
            return events, used

        for call in msg.tool_calls:
            result = tools.run_tool(call.function.name, call.function.arguments)
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})
            events.append({"type": "tool", "name": call.function.name,
                           "args": call.function.arguments, "result": result})

    events.append(notice("Stopped: request limit reached."))
    return events, used
