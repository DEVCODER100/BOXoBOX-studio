"""Which type to show for a place in the code.

`ramen types` gives each expression as a line and a text it wrote again, without
columns: spaces and quotes can differ from the file. So both are compared
without spaces and with one kind of quote.
"""


def scan(text: str) -> tuple[list[bool], int]:
    """(for each character: is it text inside a string, where the comment starts)."""
    inside = [False] * len(text)
    quote, formatted, braces = "", False, 0
    index = 0
    while index < len(text):
        char = text[index]
        if not quote:
            if char == "#":
                return inside, index
            if char in "\"'":
                quote, braces = char, 0
                formatted = text[index - 1 : index] == "f"
        elif char == "\\" and not braces:
            inside[index : index + 2] = [True] * len(inside[index : index + 2])
            index += 1
        elif formatted and char == "{" and text[index + 1 : index + 2] != "{":
            braces += 1
        elif braces:  # code in an f-string
            braces -= char == "}"
        elif char == quote:
            quote = ""
        else:
            inside[index] = True
        index += 1
    return inside, len(text)


def squeeze(text: str) -> tuple[str, list[int]]:
    """The text without spaces between words, and where each character was."""
    inside, end = scan(text)
    kept = [i for i in range(end) if inside[i] or not text[i].isspace()]
    return "".join('"' if text[i] == "'" else text[i] for i in kept), kept


def is_word(char: str) -> bool:
    return char.isalnum() or char == "_"


def expression_at(expressions, text: str, line: int, index: int) -> tuple[str, str] | None:
    """(source, type) of the smallest expression of this line around `index`."""
    inside, _ = scan(text)
    squeezed, where = squeeze(text)
    best = None
    for found_line, source, type_ in expressions:
        wanted = squeeze(source)[0] if found_line == line else ""
        at = squeezed.find(wanted) if wanted else -1
        while at >= 0:
            start, end = where[at], where[at + len(wanted) - 1] + 1
            part = text[start:end]
            cut_word = (
                is_word(part[0]) and (is_word(text[start - 1 : start]) or text[start - 1 : start] == ".")
            ) or (is_word(part[-1]) and is_word(text[end : end + 1]))
            if start <= index < end and not inside[start] and not cut_word:
                if best is None or end - start < len(best[0]):
                    best = part, type_
            at = squeezed.find(wanted, at + 1)
    return best


def word_at(text: str, index: int) -> str:
    """The name at `index`; "" for a string, a comment, or a name after a dot."""
    inside, comment = scan(text)
    if index >= comment or inside[index] or not is_word(text[index]):
        return ""
    start, end = index, index + 1
    while start and is_word(text[start - 1]):
        start -= 1
    while end < len(text) and is_word(text[end]):
        end += 1
    if text[start].isdigit() or text[start - 1 : start] == ".":
        return ""
    return text[start:end]


def function_line(lines: list[str], line: int) -> int | None:
    """The line of the `fn` that this line is in."""
    indent = None
    for number in range(line, 0, -1):
        code = lines[number - 1].lstrip()
        if not code or code.startswith("#"):
            continue
        depth = len(lines[number - 1]) - len(code)
        if indent is None or depth < indent:
            if code.startswith("fn "):
                return number
            indent = depth
        if not indent:
            break
    return None


def variable_type(typed, lines: list[str], line: int, name: str) -> str | None:
    """The type of a variable of the function around this line, declared up to here."""
    start = function_line(lines, line)
    for function in typed:
        if function.line == start:
            found = [(at, type_) for other, type_, at in function.variables
                     if other == name and at <= line]
            if found:
                return max(found, key=lambda one: one[0])[1]
    return None


def type_text(typed, lines: list[str], line: int, index: int) -> str | None:
    """"name: type" for the character `index` of line `line` (from 1), or None."""
    text = lines[line - 1]
    if not 0 <= index < len(text) or index >= scan(text)[1]:
        return None
    expressions = [e for function in typed for e in function.expressions]
    found = expression_at(expressions, text, line, index)
    name = word_at(text, index)
    # A name that is declared here, not used, has no expression of its own.
    if name and (found is None or found[0] != name):
        if type_ := variable_type(typed, lines, line, name):
            return f"{name}: {type_}"
    return f"{found[0]}: {found[1]}" if found else None
