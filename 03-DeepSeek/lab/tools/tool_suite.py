#!/usr/bin/env python3
"""Tool-calling suite for the model shoot-out (data/tool_cases.jsonl, 40 cases).

Every case offers the SAME 10 tools (weather, calculator, docs search, pod status, scaling,
tickets, email, unit conversion, meetings, device show-commands) and checks the reply:

  single     one call with the right tool and the right arguments
  parallel   several calls in one turn, any order
  none       no call: the answer needs no tool, or a required detail is missing (ask instead)
  followup   a tool result is already in the conversation: answer from it, no new call
  choose     a distractor tool is close; the right one must be picked

Argument checks per expected argument: {"eq": v} (strings case-insensitive, numbers exact),
{"any": [...]}, {"contains": [...]} (all substrings, case-insensitive), {"set": [...]} (same items,
any order), {"calc": n} (calculator expression must evaluate to n). Arguments the tool does not
define, wrong types, or missing required ones fail the case.

  python3 tools/tool_suite.py --url http://localhost:18100/t/tools --model qwen4-35b-a3b \
      --out results/shootout/qwen4-think/tools.json
Stdlib only.
"""
import argparse
import ast
import concurrent.futures as cf
import json
import operator
import pathlib
import time
import urllib.request

DATA = pathlib.Path(__file__).resolve().parent.parent / "data" / "tool_cases.jsonl"
SYSTEM = ("You are a lab and operations assistant. Today is Monday 2026-12-21; the user is in "
          "Ashburn, Virginia (America/New_York). Use a tool only when it is needed. If a required "
          "detail is missing, ask the user instead of guessing. You may call several tools at once.")


def fn(name, desc, props, required):
    return {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": required, "additionalProperties": False}}}


S, I, N = {"type": "string"}, {"type": "integer"}, {"type": "number"}
TOOLS = [
    fn("get_weather", "Current weather for a city.",
       {"city": S, "unit": {"type": "string", "enum": ["celsius", "fahrenheit"]}}, ["city"]),
    fn("calculator", "Evaluate an arithmetic expression (+ - * / ** % and parentheses).",
       {"expression": S}, ["expression"]),
    fn("search_docs", "Search the lab documentation and return the k best passages.",
       {"query": S, "k": I}, ["query"]),
    fn("get_pod_status", "Status of one Kubernetes pod.", {"namespace": S, "name": S}, ["namespace", "name"]),
    fn("scale_deployment", "Set the replica count of a Kubernetes deployment.",
       {"namespace": S, "name": S, "replicas": I}, ["namespace", "name", "replicas"]),
    fn("create_ticket", "Open a ticket in the issue tracker.",
       {"title": S, "priority": {"type": "string", "enum": ["low", "medium", "high", "critical"]},
        "component": S}, ["title", "priority"]),
    fn("send_email", "Send an email.", {"to": S, "subject": S, "body": S}, ["to", "subject", "body"]),
    fn("convert_units", "Convert a value between units (e.g. GiB to GB, miles to km, F to C).",
       {"value": N, "from_unit": S, "to_unit": S}, ["value", "from_unit", "to_unit"]),
    fn("schedule_meeting", "Put a meeting on the calendar.",
       {"title": S, "date": {"type": "string", "description": "YYYY-MM-DD"},
        "time": {"type": "string", "description": "HH:MM, 24-hour, local time"},
        "attendees": {"type": "array", "items": S}}, ["title", "date", "time"]),
    fn("run_show_command", "Run a read-only show command on a network device (Cisco IOS-XE, NX-OS).",
       {"device": S, "command": S}, ["device", "command"]),
]
SCHEMA = {t["function"]["name"]: t["function"]["parameters"] for t in TOOLS}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv,
       ast.Pow: operator.pow, ast.Mod: operator.mod, ast.USub: operator.neg, ast.UAdd: operator.pos}


def safe_eval(expr):
    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.operand))
        raise ValueError("unsupported expression")
    return ev(ast.parse(expr.replace("^", "**").replace("×", "*").replace(",", ""), mode="eval"))


def norm(v):
    return v.strip().lower() if isinstance(v, str) else v


def check_arg(rule, val):
    if "eq" in rule:
        e = rule["eq"]
        if isinstance(e, (int, float)) and not isinstance(e, bool):
            return isinstance(val, (int, float)) and abs(val - e) < 1e-6
        return norm(val) == norm(e)
    if "any" in rule:
        return any(check_arg({"eq": x}, val) for x in rule["any"])
    if "contains" in rule:
        return isinstance(val, str) and all(s.lower() in val.lower() for s in rule["contains"])
    if "set" in rule:
        return isinstance(val, list) and sorted(map(norm, val)) == sorted(map(norm, rule["set"]))
    if "calc" in rule:
        try:
            return abs(safe_eval(val) - rule["calc"]) < 1e-6 * max(1, abs(rule["calc"]))
        except Exception:  # noqa: BLE001
            return False
    return False


def type_ok(spec, val):
    t = spec.get("type")
    ok = {"string": isinstance(val, str), "integer": isinstance(val, int) and not isinstance(val, bool),
          "number": isinstance(val, (int, float)) and not isinstance(val, bool),
          "array": isinstance(val, list)}.get(t, True)
    if ok and "enum" in spec:
        ok = val in spec["enum"]
    return ok


def call_matches(exp, call):
    """exp = {"name": ..., "args": {arg: rule}} ; call = {"name": ..., "arguments": dict}"""
    if call["name"] != exp["name"]:
        return False, f"tool {call['name']} instead of {exp['name']}"
    sch, args = SCHEMA[exp["name"]], call["arguments"]
    for k, v in args.items():
        if k not in sch["properties"]:
            return False, f"unknown argument {k}"
        if not type_ok(sch["properties"][k], v):
            return False, f"bad type/value for {k}: {v!r}"
    for k in sch["required"]:
        if k not in args:
            return False, f"missing required {k}"
    for k, rule in exp.get("args", {}).items():
        if k not in args or not check_arg(rule, args[k]):
            return False, f"{k}={args.get(k)!r} does not match {rule}"
    return True, ""


def grade(case, msg):
    calls = []
    for tc in msg.get("tool_calls") or []:
        try:
            calls.append({"name": tc["function"]["name"], "arguments": json.loads(tc["function"]["arguments"] or "{}")})
        except (ValueError, KeyError):
            return False, "tool call arguments are not valid JSON"
    kind, exp = case["kind"], case.get("expect", [])
    if kind == "none":
        return (not calls), ("" if not calls else f"called {[c['name'] for c in calls]} but should not")
    if kind == "followup":
        if calls:
            return False, f"called {[c['name'] for c in calls]} instead of answering"
        text = (msg.get("content") or "").lower()
        miss = [s for s in case["answer_contains"] if s.lower() not in text]
        return (not miss), ("" if not miss else f"answer lacks {miss}")
    if len(calls) != len(exp):
        return False, f"{len(calls)} call(s), expected {len(exp)}: {[c['name'] for c in calls]}"
    left = list(calls)
    for e in exp:                                   # every expected call matched by a distinct actual call
        hit = None
        why = "no matching call"
        for c in left:
            ok, w = call_matches(e, c)
            if ok:
                hit = c
                break
            why = w
        if hit is None:
            return False, why
        left.remove(hit)
    return True, ""


def chat(url, model, messages, key):
    body = {"model": model, "messages": messages, "tools": TOOLS, "tool_choice": "auto"}
    req = urllib.request.Request(url.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=3600) as r:
        d = json.load(r)
    return d["choices"][0]["message"], d.get("usage", {}), time.perf_counter() - t0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:18100/t/tools")
    ap.add_argument("--model", required=True)
    ap.add_argument("--api-key", default="none")
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--out")
    a = ap.parse_args()
    cases = [json.loads(l) for l in open(DATA) if l.strip()]

    def one(c):
        msgs = [{"role": "system", "content": SYSTEM}] + c["messages"]
        try:
            m, u, dt = chat(a.url, a.model, msgs, a.api_key)
            ok, why = grade(c, m)
        except Exception as e:  # noqa: BLE001
            ok, why, u, dt, m = False, f"error: {str(e)[:150]}", {}, 0, {}
        return {"id": c["id"], "kind": c["kind"], "ok": ok, "why": why, "seconds": round(dt, 2),
                "completion_tokens": u.get("completion_tokens", 0),
                "got": [{"name": t["function"]["name"], "arguments": t["function"]["arguments"]}
                        for t in (m.get("tool_calls") or [])] or (m.get("content") or "")[:200]}

    with cf.ThreadPoolExecutor(a.concurrency) as ex:
        rows = list(ex.map(one, cases))
    by = {}
    for r in rows:
        by.setdefault(r["kind"], [0, 0])
        by[r["kind"]][0] += r["ok"]
        by[r["kind"]][1] += 1
    ok = sum(r["ok"] for r in rows)
    for k, (h, n) in sorted(by.items()):
        print(f"  {k:9} {h:2d}/{n}")
    for r in rows:
        if not r["ok"]:
            print(f"  ✗ {r['id']:10} {r['why']}")
    print(f"tools  {ok}/{len(rows)}  acc={ok/len(rows):.2f}")
    if a.out:
        pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        json.dump({"suite": "tools", "model": a.model, "n": len(rows), "correct": ok,
                   "by_kind": by, "rows": rows}, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
