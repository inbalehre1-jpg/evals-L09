"""Helper for run_loop.py: one fresh `claude -p` call + judge JSON parsing."""
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLAUDE = shutil.which("claude")


def call_claude(system_prompt: str, user_text: str, model: str, retries: int = 3) -> dict:
    """One fresh `claude -p` call. Returns {text, in, out, cost}."""
    # a pure model call: no tools, no MCP servers, no saved session
    cmd = [CLAUDE, "-p", "--model", model, "--system-prompt", system_prompt,
           "--output-format", "json", "--tools", "", "--strict-mcp-config",
           "--no-session-persistence"]
    for attempt in range(retries):
        r = subprocess.run(cmd, input=user_text, capture_output=True, text=True,
                           encoding="utf-8", cwd=ROOT)
        try:
            data = json.loads(r.stdout)
            if data.get("is_error"):
                raise ValueError(data.get("result"))
            u = data.get("usage", {})
            tin = (u.get("input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                   + u.get("cache_read_input_tokens", 0))
            return {"text": data.get("result", "").strip(), "in": tin,
                    "out": u.get("output_tokens", 0), "cost": data.get("total_cost_usd", 0.0)}
        except (json.JSONDecodeError, ValueError) as e:
            err = r.stderr.strip() or str(e)
            if attempt == retries - 1:
                raise RuntimeError(f"claude call failed: {err[:300]}")
            time.sleep(5 * (attempt + 1))  # back off (rate limit 429)


def parse_judge(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw, re.S)
    try:
        return json.loads(m.group()) if m else {}
    except json.JSONDecodeError:
        return {}
