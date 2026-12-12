"""`ramen ir --json`, laid out to be read."""

import json


def operand(value) -> str:
    if isinstance(value, dict):
        if "local" in value:
            return str(value["local"])
        if "const" in value:
            return json.dumps(value["const"], ensure_ascii=False)
        return " ".join(f"{key}={operand(v)}" for key, v in value.items())
    if isinstance(value, list):
        return ", ".join(map(operand, value))
    return str(value)


def instruction(instr: dict) -> str:
    """`dst = op args`, then whatever else it says, then its source line."""
    words = [str(instr.get("op", "?"))]
    if args := instr.get("args"):
        words.append(operand(args))
    for key, value in instr.items():
        if key in ("op", "dst", "args", "line", "column"):
            continue
        plain = key in ("cond", "value", "target")
        words.append(operand(value) if plain else f"{key}={operand(value)}")
    text = " ".join(words)
    if "dst" in instr and instr["dst"] is not None:
        text = f"{instr['dst']} = {text}"
    if instr.get("line") is None:
        return f"    {text}"
    return f"    {text:<44}  # line {instr['line']}"


def named(entry: dict) -> str:
    return f"{entry.get('name', '?')}: {entry.get('type', '?')}"


def function_text(function: dict) -> str:
    params = ", ".join(map(named, function.get("params", [])))
    lines = [f"fn {function.get('name', '?')}({params}) -> {function.get('returns', '?')}"]
    lines += [f"  local {named(local)}" for local in function.get("locals", [])]
    for block in function.get("blocks", []):
        lines += ["", f"  {block.get('label', '?')}:"]
        lines += map(instruction, block.get("instrs", []))
        if end := block.get("terminator"):
            lines.append(instruction(end))
    return "\n".join(lines)


def ir_text(data: dict, notes: str = "") -> str:
    """`notes` is what ramen said besides, e.g. which functions it left out."""
    parts = [notes.strip()] if notes.strip() else []
    for key, value in data.items():
        if key != "functions" and value:
            parts.append(f"{key}: {json.dumps(value, ensure_ascii=False, indent=2)}")
    parts += map(function_text, data.get("functions", []))
    if not data.get("functions"):
        parts.append("# No function could be turned into IR: only fully typed functions can.")
    return "\n\n".join(parts) + "\n"
