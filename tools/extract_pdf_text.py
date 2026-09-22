#!/usr/bin/env python3
import re
import sys
import zlib
from pathlib import Path


def read_pdf(path):
    data = Path(path).read_bytes()
    objects = {}
    for match in re.finditer(rb"(\d+)\s+0\s+obj(.*?)endobj", data, re.S):
        objects[int(match.group(1))] = match.group(2)
    return objects


def stream_bytes(obj):
    match = re.search(rb"stream\r?\n(.*?)\r?\nendstream", obj, re.S)
    if not match:
        return None
    raw = match.group(1)
    if b"/FlateDecode" in obj:
        try:
            return zlib.decompress(raw)
        except zlib.error:
            return None
    return raw


def parse_cmap(stream):
    text = stream.decode("latin1", errors="ignore")
    mapping = {}
    for src, dst in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", text):
        if len(src) <= 4:
            try:
                mapping[int(src, 16)] = chr(int(dst, 16))
            except ValueError:
                pass
    return mapping


def collect_font_maps(objects):
    maps = {}
    for obj_no, obj in objects.items():
        if b"/Type /Font" not in obj or b"/ToUnicode" not in obj:
            continue
        base = re.search(rb"/BaseFont\s+/([^\s/]+)", obj)
        unicode_ref = re.search(rb"/ToUnicode\s+(\d+)\s+0\s+R", obj)
        if not base or not unicode_ref:
            continue
        cmap_stream = stream_bytes(objects.get(int(unicode_ref.group(1)), b""))
        if not cmap_stream:
            continue
        maps[obj_no] = {
            "base": base.group(1).decode("latin1", errors="ignore"),
            "map": parse_cmap(cmap_stream),
        }
    return maps


def decode_pdf_string(value):
    out = bytearray()
    i = 0
    while i < len(value):
        c = value[i]
        if c == 92 and i + 1 < len(value):
            i += 1
            esc = value[i]
            repl = {
                ord("n"): 10,
                ord("r"): 13,
                ord("t"): 9,
                ord("b"): 8,
                ord("f"): 12,
                ord("("): 40,
                ord(")"): 41,
                ord("\\"): 92,
            }.get(esc)
            if repl is not None:
                out.append(repl)
            elif 48 <= esc <= 55:
                octal = bytes([esc])
                for _ in range(2):
                    if i + 1 < len(value) and 48 <= value[i + 1] <= 55:
                        i += 1
                        octal += bytes([value[i]])
                out.append(int(octal, 8))
            else:
                out.append(esc)
        else:
            out.append(c)
        i += 1
    return bytes(out)


def tokens(stream):
    token_re = re.compile(
        rb"/[A-Za-z0-9_.+-]+|\[[^\]]*\]|<[^<>\s]+>|\((?:\\.|[^\\)])*\)|-?\d+(?:\.\d+)?|[A-Za-z*'\"]+",
        re.S,
    )
    return token_re.findall(stream)


def text_from_token(token, cmap):
    if token.startswith(b"<") and token.endswith(b">"):
        hex_value = re.sub(rb"\s+", b"", token[1:-1])
        try:
            data = bytes.fromhex(hex_value.decode("ascii"))
        except ValueError:
            return ""
    elif token.startswith(b"(") and token.endswith(b")"):
        data = decode_pdf_string(token[1:-1])
    else:
        return ""

    chars = []
    for byte in data:
        chars.append(cmap.get(byte, chr(byte) if 32 <= byte <= 126 else ""))
    return "".join(chars)


def page_resources(obj):
    resource_ref = re.search(rb"/Resources\s+(\d+)\s+0\s+R", obj)
    return int(resource_ref.group(1)) if resource_ref else None


def page_content_refs(obj):
    content_ref = re.search(rb"/Contents\s+(\d+)\s+0\s+R", obj)
    return [int(content_ref.group(1))] if content_ref else []


def font_aliases(resource_obj, font_maps):
    aliases = {}
    for alias, obj_no in re.findall(rb"/(TT\d+)\s+(\d+)\s+0\s+R", resource_obj):
        obj_no = int(obj_no)
        if obj_no in font_maps:
            aliases[alias.decode("latin1")] = font_maps[obj_no]["map"]
    return aliases


def extract_text(path):
    objects = read_pdf(path)
    font_maps = collect_font_maps(objects)
    pages = [
        (obj_no, obj)
        for obj_no, obj in objects.items()
        if b"/Type /Page" in obj and b"/Contents" in obj
    ]
    pages.sort(key=lambda item: item[0])
    result = []
    for page_index, (_, page) in enumerate(pages, 1):
        aliases = {}
        resources = page_resources(page)
        if resources in objects:
            aliases = font_aliases(objects[resources], font_maps)
        current_map = {}
        lines = []
        for ref in page_content_refs(page):
            stream = stream_bytes(objects.get(ref, b""))
            if not stream:
                continue
            seq = tokens(stream)
            stack = []
            for token in seq:
                if token == b"Tf" and len(stack) >= 2:
                    font = stack[-2].decode("latin1").lstrip("/")
                    current_map = aliases.get(font, current_map)
                    stack.clear()
                elif token in (b"Tj", b"'", b'"'):
                    if stack:
                        piece = text_from_token(stack[-1], current_map)
                        if piece:
                            lines.append(piece)
                    stack.clear()
                elif token == b"TJ":
                    if stack:
                        parts = re.findall(rb"<[^>]+>|\((?:\\.|[^\\)])*\)", stack[-1], re.S)
                        piece = "".join(text_from_token(part, current_map) for part in parts)
                        if piece:
                            lines.append(piece)
                    stack.clear()
                elif token in (b"Td", b"TD", b"T*", b"ET"):
                    if lines and lines[-1] != "\n":
                        lines.append("\n")
                    stack.clear()
                else:
                    stack.append(token)
                    if len(stack) > 8:
                        stack = stack[-8:]
        page_text = "".join(lines)
        page_text = re.sub(r"[ \t]+\n", "\n", page_text)
        page_text = re.sub(r"\n{3,}", "\n\n", page_text)
        if page_text.strip():
            result.append(f"\n\n--- page {page_index} ---\n{page_text.strip()}")
    return "\n".join(result).strip()


if __name__ == "__main__":
    for pdf in sys.argv[1:]:
        print(extract_text(pdf))
