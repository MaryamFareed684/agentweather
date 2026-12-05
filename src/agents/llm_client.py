"""One wrapper for every LLM call (Groq). Used by the Alert and Report agents.

call_llm() measures latency, retries once, logs the call to agent_call_log,
and NEVER raises: on failure it returns status='failed' so the caller can use its fallback.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import os
import time

from dotenv import load_dotenv
from groq import Groq

from logging_utils import log_agent_call

load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-120b"
SYSTEM_PROMPT = (
    "You write short weather and air quality messages for the city of Peshawar. "
    "Use ONLY the numbers and facts given in the user message. Never invent numbers, "
    "times or places. Keep the language simple and calm."
)


def call_llm(prompt: str, agent: str, system: str = SYSTEM_PROMPT, json_mode: bool = False,
             api_key: str | None = None, model: str | None = None, tries: int = 2,
             log: bool = True, validator=None) -> dict:
    """Ask the LLM. Out: dict with 'text', 'status' ('ok' or 'failed'), 'error', 'latency_s'."""
    model = model or os.getenv("GROQ_MODEL") or DEFAULT_MODEL
    text, error, status = "", "", "failed"
    start = time.time()

    for attempt in range(1, tries + 1):
        try:
            client = Groq(api_key=api_key or os.environ["GROQ_API_KEY"], timeout=30, max_retries=0)
            kwargs = dict(
                model=model,
                messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=2000,
            )
            if json_mode:
                kwargs["response_format"] = {"type": "json_object"}
            reply = client.chat.completions.create(**kwargs)
            text = (reply.choices[0].message.content or "").strip()
            if not text:
                raise ValueError("empty answer from the LLM")
            if validator is not None:
                validator(text)      # raises ValueError if the answer is not acceptable
            status, error = "ok", ""
            break
        except Exception as e:      # wrong key, timeout, rate limit, network, empty answer ...
            error = f"{type(e).__name__}: {str(e)[:300]}"
            if attempt < tries:
                time.sleep(2)

    latency = round(time.time() - start, 2)
    if log:
        try:
            log_agent_call(agent, prompt, text, latency, status, error)
        except Exception as e:      # logging must never break the agent
            print(f"  WARNING: could not write the call log: {e}")
    return {"text": text, "status": status, "error": error, "latency_s": latency, "model": model}


if __name__ == "__main__":
    print("TEST 1: normal call")
    r = call_llm("Write one short friendly sentence about winter mornings in Peshawar.", agent="llm_test")
    print("  status :", r["status"], "| latency:", r["latency_s"], "s | model:", r["model"])
    print("  text   :", r["text"] or r["error"])

    print("\nTEST 2: wrong API key (the call must fail, be logged, and not crash)")
    r = call_llm("Say hello.", agent="llm_test", api_key="wrong_key_on_purpose", tries=2)
    print("  status :", r["status"], "| latency:", r["latency_s"], "s")
    print("  error  :", r["error"])