import asyncio, sys, os, json, ollama
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

MODEL = "qwen2.5:3b"
SERVER = str(Path(__file__).with_name("mcp_server.py"))
LLM_OPTS = {"temperature": 0, "num_predict": 120, "num_ctx": 2048}


# Not in the guide: repairs malformed arguments the 3B model sometimes sends,
# e.g. {"k": {"type": "string"}} for a number or {"districts": {"South": true}} for a list.
def _clean_args(args: dict, schema: dict) -> dict:
    clean = {}
    for key, value in args.items():
        if isinstance(value, dict):
            value = [k for k, v in value.items() if v is True]
            if not value or '"array"' not in json.dumps(schema.get("properties", {}).get(key, {})):
                continue
        clean[key] = value
    return clean


async def _agent_async(
    question: str, csv_path: str = "police_calls.csv", max_steps: int = 4,
    allowed_tools: list[str] | None = None, role_prompt: str | None = None,
):
    params = StdioServerParameters(command=sys.executable, args=[SERVER], env={**os.environ, "AGENT_CSV": csv_path})
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        listed = await session.list_tools()
        active = [t for t in listed.tools if (allowed_tools is None or t.name in allowed_tools)]
        spec = [{"type": "function", "function": {"name": t.name, "description": t.description, "parameters": t.inputSchema}} for t in active]
        names = [t.name for t in active]
        trace, ui_actions = [], []
        sys_msg = role_prompt or "Use police tools accurately. Never invent numbers or rules."
        msgs = [{"role": "system", "content": sys_msg}, {"role": "user", "content": question}]

        for step_idx in range(max_steps):
            msg = ollama.chat(model=MODEL, messages=msgs, tools=spec, options=LLM_OPTS).message
            msgs.append(msg)
            if not msg.tool_calls and step_idx == 0 and max_steps > 1:  # not in the guide: ask once more for a tool call
                msgs.append({"role": "user", "content": f"Do not explain. Call one of your tools now: {', '.join(names)}."})
                continue
            if not msg.tool_calls:
                return msg.content or "", trace, names, ui_actions
            for tc in msg.tool_calls:
                fn, args = tc.function.name, dict(tc.function.arguments or {})
                args = _clean_args(args, next((t.inputSchema for t in active if t.name == fn), {}))
                res = await session.call_tool(fn, args)
                out = res.content[0].text if res.content else "{}"
                trace.append({"step": step_idx + 1, "name": fn, "args": args, "result": out})
                msgs.append({"role": "tool", "content": out})
                if "\"ui_action\"" in out:
                    ui_actions.append(json.loads(out))

        final = ollama.chat(model=MODEL, messages=msgs, options=LLM_OPTS).message.content
        return final or "", trace, names, ui_actions


def run_mcp_agent(question: str, csv_path: str = "police_calls.csv", max_steps: int = 4,
                  allowed_tools: list[str] | None = None, role_prompt: str | None = None):
    return asyncio.run(_agent_async(question, csv_path, max_steps, allowed_tools, role_prompt))
