"""Lexical masking of inert strings, regexes and comments in patch lines."""

from __future__ import annotations

import re
from pathlib import PurePosixPath

from .models import DiffLine


def _mask_javascript_regex_literals(code: str) -> str:
    """Mask JavaScript regex literals without confusing division operators."""
    chars = list(code)
    index = 0
    while index < len(code):
        if code[index] != "/" or code.startswith(("//", "/*"), index):
            index += 1
            continue
        previous = index - 1
        while previous >= 0 and code[previous].isspace():
            previous -= 1
        previous_char = code[previous] if previous >= 0 else ""
        previous_word_match = re.search(r"([A-Za-z_$][A-Za-z0-9_$]*)\s*$", code[:index])
        previous_word = previous_word_match.group(1) if previous_word_match else ""
        control_statement_close = False
        if previous_char == ")":
            depth = 1
            cursor = previous - 1
            while cursor >= 0 and depth:
                if code[cursor] == ")":
                    depth += 1
                elif code[cursor] == "(":
                    depth -= 1
                cursor -= 1
            if depth == 0:
                prefix = code[: cursor + 1]
                control_statement_close = bool(
                    re.search(r"\b(?:if|while|for|with|switch|catch)\s*$", prefix)
                )
        can_start_regex = (
            previous < 0
            or previous_char in "([{,:;=!?&|+-*%^~<>"
            or control_statement_close
            or previous_word in {
                "return", "throw", "case", "delete", "void", "typeof",
                "instanceof", "in", "of", "yield", "await", "else", "do", "finally",
            }
        )
        if not can_start_regex:
            index += 1
            continue
        cursor = index + 1
        escaped = False
        in_character_class = False
        while cursor < len(code) and code[cursor] not in "\r\n":
            char = code[cursor]
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == "[":
                in_character_class = True
            elif char == "]":
                in_character_class = False
            elif char == "/" and not in_character_class:
                cursor += 1
                while cursor < len(code) and code[cursor].isalpha():
                    cursor += 1
                for position in range(index, cursor):
                    chars[position] = " "
                index = cursor
                break
            cursor += 1
        else:
            index += 1
            continue
    return "".join(chars)


def _mask_python_fstring_literals(content: str) -> str:
    """Mask f-string literal text while retaining executable replacement fields."""
    output = list(content)
    index = 0
    prefix_pattern = re.compile(r"(?i)(?<![A-Za-z0-9_])(?:fr|rf|f)(?=['\"])")
    while index < len(content):
        prefix = prefix_pattern.match(content, index)
        if prefix is None:
            index += 1
            continue
        quote_index = prefix.end()
        quote = content[quote_index]
        delimiter = quote * (3 if content.startswith(quote * 3, quote_index) else 1)
        cursor = quote_index + len(delimiter)
        for position in range(index, cursor):
            output[position] = " "
        while cursor < len(content):
            if content[cursor] == "\\":
                output[cursor] = " "
                if cursor + 1 < len(content):
                    output[cursor + 1] = " "
                cursor += 2
                continue
            if content.startswith(delimiter, cursor):
                for position in range(cursor, cursor + len(delimiter)):
                    output[position] = " "
                cursor += len(delimiter)
                break
            if content.startswith("{{", cursor) or content.startswith("}}", cursor):
                output[cursor] = output[cursor + 1] = " "
                cursor += 2
                continue
            if content[cursor] != "{":
                output[cursor] = " "
                cursor += 1
                continue
            depth = 1
            cursor += 1
            expression_quote: str | None = None
            escaped = False
            while cursor < len(content) and depth:
                char = content[cursor]
                if expression_quote is not None:
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == expression_quote:
                        expression_quote = None
                elif char in {"'", '"'}:
                    expression_quote = char
                elif char == "{":
                    depth += 1
                elif char == "}":
                    depth -= 1
                cursor += 1
        index = max(cursor, index + 1)
    return "".join(output)


def _without_quoted_strings(content: str, path: str = "") -> str:
    """Mask single-line quoted strings before applying signal regexes.

    This is deliberately line-local and lightweight; it is not a language lexer.
    """
    masked: list[str] = []
    quote: str | None = None
    escaped = False
    for char in content:
        if quote is not None:
            masked.append(" ")
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in {"'", '"', "`"}:
            quote = char
            masked.append(" ")
        else:
            masked.append(char)
    code = "".join(masked)
    suffix = PurePosixPath(path.lower()).suffix
    if suffix in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}:
        code = _mask_javascript_regex_literals(code)
    if suffix in {".py", ".rb", ".sh", ".yml", ".yaml"}:
        markers = ("#",)
    elif suffix == ".php":
        markers = ("//", "/*", "#")
    elif suffix in {
        ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts",
        ".go", ".rs", ".java", ".kt", ".cs",
    }:
        markers = ("//", "/*")
    else:
        markers = ()
    positions = [position for marker in markers if (position := code.find(marker)) >= 0]
    return code[:min(positions)] if positions else code




def _mask_multiline_literals(
    lines: list[DiffLine],
) -> dict[tuple[DiffLine, str], str]:
    """Mask multiline Python strings and JavaScript template literals per diff side."""
    groups: dict[tuple[str, int | None, str], list[DiffLine]] = {}
    for item in lines:
        if item.kind == "delete":
            groups.setdefault((item.old_path or item.path, item.hunk_id, "delete"), []).append(item)
        elif item.kind == "add":
            groups.setdefault((item.path, item.hunk_id, "add"), []).append(item)
        else:
            groups.setdefault((item.old_path or item.path, item.hunk_id, "delete"), []).append(item)
            groups.setdefault((item.path, item.hunk_id, "add"), []).append(item)

    masked: dict[tuple[DiffLine, str], str] = {}
    for (path, _, side), group in groups.items():
        suffix = PurePosixPath(path.lower()).suffix
        is_python = suffix == ".py"
        is_ruby = suffix == ".rb"
        is_javascript = suffix in {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}
        supports_block_comments = suffix in {
            ".php", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts",
            ".go", ".rs", ".java", ".kt", ".cs",
        }
        if not (is_python or is_ruby or is_javascript or supports_block_comments):
            continue
        if is_python or suffix in {".java", ".kt", ".cs"}:
            delimiters = ("'''", '"""')
        elif is_javascript or suffix == ".go":
            delimiters = (chr(96),)
        else:
            delimiters = ()

        for side in (side,):
            active: str | None = None
            active_verbatim = False
            php_heredoc_label: str | None = None
            ruby_heredoc_label: tuple[str, bool] | None = None
            rust_raw_string_terminator: str | None = None
            csharp_raw_string_terminator: str | None = None
            block_comment_depth = 0
            ruby_block_comment = False
            template_expression_depths: list[int] = []
            for item in group:
                if item.kind not in {"context", side}:
                    continue
                content = _mask_python_fstring_literals(item.content) if is_python else item.content
                output: list[str] = []
                index = 0
                if is_ruby and ruby_block_comment:
                    masked[(item, side)] = " " * len(content)
                    if re.match(r"^=end(?:\s|$)", content):
                        ruby_block_comment = False
                    continue
                if (
                    is_ruby
                    and active is None
                    and ruby_heredoc_label is None
                    and re.match(r"^=begin(?:\s|$)", content)
                ):
                    masked[(item, side)] = " " * len(content)
                    ruby_block_comment = True
                    continue
                if suffix == ".cs" and csharp_raw_string_terminator is not None:
                    terminator_index = content.find(csharp_raw_string_terminator)
                    if terminator_index < 0:
                        masked[(item, side)] = " " * len(content)
                        continue
                    terminator_end = terminator_index + len(csharp_raw_string_terminator)
                    output.extend(" " for _ in content[:terminator_end])
                    csharp_raw_string_terminator = None
                    index = terminator_end
                if suffix == ".rs" and rust_raw_string_terminator is not None:
                    terminator_index = content.find(rust_raw_string_terminator)
                    if terminator_index < 0:
                        masked[(item, side)] = " " * len(content)
                        continue
                    terminator_end = terminator_index + len(rust_raw_string_terminator)
                    output.extend(" " for _ in content[:terminator_end])
                    rust_raw_string_terminator = None
                    index = terminator_end
                if suffix == ".rb" and ruby_heredoc_label is not None:
                    label, allow_indent = ruby_heredoc_label
                    prefix_pattern = r"^\s*" if allow_indent else r"^"
                    terminator = re.match(
                        prefix_pattern
                        + rf"{re.escape(label)}(?=\s*(?:;|,|\)|\]|\}}|$))",
                        content,
                    )
                    if terminator is None:
                        masked[(item, side)] = " " * len(content)
                        continue
                    output.extend(" " for _ in content[:terminator.end()])
                    ruby_heredoc_label = None
                    index = terminator.end()
                if suffix == ".php" and php_heredoc_label is not None:
                    terminator = re.match(
                        rf"^\s*{re.escape(php_heredoc_label)}(?=\s*(?:;|,|\)|\]|\}}|$))",
                        content,
                    )
                    if terminator is None:
                        masked[(item, side)] = " " * len(content)
                        continue
                    output.extend(" " for _ in content[:terminator.end()])
                    php_heredoc_label = None
                    index = terminator.end()
                short_quote: str | None = None
                escaped = False
                while index < len(content):
                    if active is not None:
                        escaped_backslashes = 0
                        cursor = index - 1
                        while cursor >= 0 and content[cursor] == chr(92):
                            escaped_backslashes += 1
                            cursor -= 1
                        if (
                            active == "`"
                            and content.startswith("${", index)
                            and escaped_backslashes % 2 == 0
                        ):
                            output.extend("  ")
                            index += 2
                            active = None
                            template_expression_depths.append(1)
                        elif active_verbatim:
                            if content.startswith('""', index):
                                output.extend("  ")
                                index += 2
                            elif content[index] == '"':
                                output.append(" ")
                                index += 1
                                active = None
                                active_verbatim = False
                            else:
                                output.append(" ")
                                index += 1
                        elif content.startswith(active, index):
                            output.extend(" " for _ in active)
                            index += len(active)
                            active = None
                        else:
                            output.append(" ")
                            index += 1
                        continue

                    if block_comment_depth:
                        if suffix == ".rs" and content.startswith("/*", index):
                            output.extend("  ")
                            index += 2
                            block_comment_depth += 1
                        elif content.startswith("*/", index):
                            output.extend("  ")
                            index += 2
                            block_comment_depth -= 1
                        else:
                            output.append(" ")
                            index += 1
                        continue

                    if short_quote is not None:
                        output.append(" ")
                        if escaped:
                            escaped = False
                        elif content[index] == chr(92):
                            escaped = True
                        elif content[index] == short_quote:
                            short_quote = None
                        index += 1
                        continue

                    if (is_python or is_ruby) and content[index] == "#":
                        output.extend(content[index:])
                        break
                    if is_javascript and content.startswith("//", index):
                        output.extend(content[index:])
                        break
                    if supports_block_comments and content.startswith("/*", index):
                        output.extend("  ")
                        index += 2
                        block_comment_depth = 1
                        continue

                    if is_javascript and template_expression_depths:
                        if content[index] == "{":
                            template_expression_depths[-1] += 1
                            output.append("{")
                            index += 1
                            continue
                        if content[index] == "}":
                            template_expression_depths[-1] -= 1
                            output.append(" ")
                            index += 1
                            if template_expression_depths[-1] == 0:
                                template_expression_depths.pop()
                                active = "`"
                            continue

                    if suffix == ".cs" and content[index] == '"':
                        quote_count = len(content[index:]) - len(content[index:].lstrip('"'))
                        if quote_count >= 3:
                            terminator = '"' * quote_count
                            start = index + quote_count
                            terminator_index = content.find(terminator, start)
                            if terminator_index < 0:
                                output.extend(" " for _ in content[index:])
                                csharp_raw_string_terminator = terminator
                                index = len(content)
                            else:
                                end = terminator_index + quote_count
                                output.extend(" " for _ in content[index:end])
                                index = end
                            continue

                    if suffix == ".rs" and content.startswith(("r", "br"), index):
                        raw_string = re.match(r"(?:br|r)(#+)?\"", content[index:])
                        previous = content[index - 1] if index else ""
                        if raw_string and (not previous or not (previous.isalnum() or previous == "_")):
                            hashes = raw_string.group(1) or ""
                            terminator = '"' + hashes
                            start = index + raw_string.end()
                            terminator_index = content.find(terminator, start)
                            if terminator_index < 0:
                                output.extend(" " for _ in content[index:])
                                rust_raw_string_terminator = terminator
                                index = len(content)
                            else:
                                end = terminator_index + len(terminator)
                                output.extend(" " for _ in content[index:end])
                                index = end
                            continue

                    if is_ruby and content.startswith("<<", index):
                        heredoc = re.match(
                            r"<<(?P<indent>[-~]?)(?P<quote>')(?P<label>[A-Za-z_][A-Za-z0-9_]*)'",
                            content[index:],
                        )
                        if heredoc and re.match(
                            r"\s*(?:[,;)]|\]|\}|$)", content[index + heredoc.end():]
                        ):
                            ruby_heredoc_label = (
                                heredoc.group("label"),
                                bool(heredoc.group("indent")),
                            )
                            output.extend(" " for _ in content[index:index + heredoc.end()])
                            index += heredoc.end()
                            continue

                    if suffix == ".php" and content.startswith("<<<", index):
                        heredoc = re.match(
                            r"""<<<\s*(?:(['"])([A-Za-z_][A-Za-z0-9_]*)\1|([A-Za-z_][A-Za-z0-9_]*))""",
                            content[index:],
                        )
                        if heredoc:
                            php_heredoc_label = heredoc.group(2) or heredoc.group(3)
                            output.extend(" " for _ in content[index:])
                            index = len(content)
                            continue

                    if suffix == ".cs" and content.startswith('@"', index):
                        output.extend("  ")
                        index += 2
                        active = '"'
                        active_verbatim = True
                        continue

                    delimiter = next(
                        (
                            candidate for candidate in delimiters
                            if content.startswith(candidate, index)
                            and (index == 0 or content[index - 1] != chr(92))
                        ),
                        None,
                    )
                    if delimiter is not None:
                        active = delimiter
                        output.extend(" " for _ in delimiter)
                        index += len(delimiter)
                    elif content[index] in {"'", '"'} and not is_ruby:
                        short_quote = content[index]
                        output.append(" ")
                        index += 1
                    else:
                        output.append(content[index])
                        index += 1

                masked[(item, side)] = "".join(output)
    return masked


def _is_comment_line(path: str, content: str) -> bool:
    """Return whether a changed source line is a full-line comment."""
    suffix = PurePosixPath(path.lower()).suffix
    stripped = content.lstrip()
    if not stripped:
        return False

    if suffix in {".py", ".rb", ".sh", ".yml", ".yaml"}:
        return stripped.startswith("#")
    if suffix == ".php":
        return stripped.startswith(("//", "/*", "*")) or (
            stripped.startswith("#") and not stripped.startswith("#[")
        )
    if suffix in {
        ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts",
        ".go", ".rs", ".java", ".kt", ".cs",
    }:
        return stripped.startswith(("//", "/*", "<!--"))
    return False
