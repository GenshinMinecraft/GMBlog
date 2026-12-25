#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_image_links.py —— 给 Markdown 中的相对图片地址补上统一前缀。

    ![alt](image-13.png)
        -> ![alt](https://img.genmin.icu/p/2026zongjie/image-13.png)

用法：
    python fix_image_links.py content/post/2026zongjie/index.md https://img.genmin.icu/p/2026zongjie/
    python fix_image_links.py content/post/2026zongjie/index.md https://img.genmin.icu/p/2026zongjie/ --dry-run
    python fix_image_links.py content/post/2026zongjie/index.md https://img.genmin.icu/p/2026zongjie/ --skip-code

说明：
  * 只处理单个文件中的行内 Markdown 图片语法 ![alt](destination)。
  * 以下目的地保持原样：带 URI scheme（http:、https:、data: 等）、
    以 // 或 / 开头、以 # 开头、空地址。
  * 其余相对路径（包括 ./、../）直接拼接在规范化后的前缀后面；
    原有的尖括号、转义、标题、查询串和 # 片段都保留。
  * 支持文件名中的成对括号（如 12月5日(2).gif）。
  * 以 UTF-8 + surrogateescape 读写，保留 BOM、换行符和非 UTF-8 字节；
    只有内容真的变化时才原子写回。
  * 默认不跳过代码块中的示例；需要保护示例时加 --skip-code。
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

SCHEME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")

# 围栏代码块 ``` ... ``` / ~~~ ... ~~~ 与行内代码 `...`
FENCE_RE = re.compile(r"(?ms)^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1[^\n]*$")
INLINE_CODE_RE = re.compile(r"(?<!`)(`+)(?!`)([^`\r\n]*?)(?<!`)\1(?!`)")

WHITESPACE = " \t\r\n"
TITLE_OPENERS = "\"'("


def normalize_prefix(prefix: str) -> str:
    """去掉尾部斜杠后统一补一个斜杠，返回可直接拼接的前缀。"""
    prefix = prefix.strip()
    if not prefix:
        raise ValueError("前缀不能为空")
    if any(ch.isspace() or ord(ch) < 32 for ch in prefix):
        raise ValueError("前缀不能包含空白或控制字符")
    if "<" in prefix or ">" in prefix:
        raise ValueError("前缀不能包含 < 或 >")

    depth = 0
    for ch in prefix:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("前缀中的括号不配对")
    if depth:
        raise ValueError("前缀中的括号不配对")

    base = prefix.rstrip("/")
    if not base or base.endswith(":"):
        raise ValueError("前缀不是有效地址")
    return base + "/"


def is_relative_destination(dest: str) -> bool:
    """判断图片目的地是否是需要补前缀的相对路径。"""
    if not dest or dest.startswith(("#", "/")):
        return False
    return SCHEME_RE.match(dest) is None


def parse_image(text: str, start: int) -> tuple[int, int, int] | None:
    """
    从 start（指向 "!["）解析一个行内图片。

    返回 (dest_start, dest_end, end)：
      * dest_start..dest_end 是 text 中目的地本身的范围（不含尖括号）；
      * end 是整张图片语法结束后的位置（右括号之后）。
    解析失败返回 None。
    """
    n = len(text)
    i = start + 2  # 跳过 "!["

    # 跳过 alt，支持反斜杠转义与嵌套方括号
    depth = 0
    while i < n:
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "[":
            depth += 1
        elif ch == "]":
            if depth == 0:
                break
            depth -= 1
        i += 1
    if i >= n or text[i] != "]":
        return None

    i += 1
    if i >= n or text[i] != "(":
        return None
    i += 1

    # "(" 与目的地之间允许空白/换行
    while i < n and text[i] in WHITESPACE:
        i += 1

    if i < n and text[i] == "<":
        # 尖括号形式：<image name.png>
        dest_start = i + 1
        i = dest_start
        while i < n:
            ch = text[i]
            if ch == "\\":
                i += 2
                continue
            if ch == ">":
                break
            if ch in "<\r\n":
                return None
            i += 1
        if i >= n or text[i] != ">":
            return None
        dest_end = i
        i += 1
    else:
        # 裸目的地：允许成对括号（如 12月5日(2).gif）和反斜杠转义
        dest_start = i
        depth = 0
        while i < n:
            ch = text[i]
            if ch == "\\":
                i += 2
                continue
            if ch == "(":
                depth += 1
            elif ch == ")":
                if depth == 0:
                    break
                depth -= 1
            elif ch in WHITESPACE:
                break
            i += 1
        dest_end = i

    # 目的地之后：空白 + 可选标题 + 右括号
    had_whitespace = False
    while i < n and text[i] in WHITESPACE:
        had_whitespace = True
        i += 1

    if i < n and text[i] != ")":
        if not had_whitespace or text[i] not in TITLE_OPENERS:
            return None
        opener = text[i]
        closer = ")" if opener == "(" else opener
        i += 1
        while i < n:
            ch = text[i]
            if ch == "\\":
                i += 2
                continue
            if ch == closer:
                i += 1
                break
            if opener == "(" and ch == "(":
                return None
            i += 1
        else:
            return None
        while i < n and text[i] in WHITESPACE:
            i += 1

    if i >= n or text[i] != ")":
        return None
    return dest_start, dest_end, i + 1


def prefix_image_links(text: str, prefix: str) -> tuple[str, int]:
    """把 text 中所有相对的行内图片地址加上 prefix，返回 (新文本, 替换数)。"""
    parts: list[str] = []
    pos = 0
    count = 0
    i = 0
    n = len(text)

    while i < n:
        start = text.find("![", i)
        if start < 0:
            break
        # 转义后的 \![ 不是图片
        backslashes = 0
        j = start - 1
        while j >= 0 and text[j] == "\\":
            backslashes += 1
            j -= 1
        if backslashes % 2:
            i = start + 2
            continue

        parsed = parse_image(text, start)
        if parsed is None:
            i = start + 2
            continue

        dest_start, dest_end, end = parsed
        dest = text[dest_start:dest_end]
        if is_relative_destination(dest):
            parts.append(text[pos:dest_start])
            parts.append(prefix + dest)
            pos = dest_end
            count += 1
        i = end

    if count == 0:
        return text, 0
    parts.append(text[pos:])
    return "".join(parts), count


def _prefix_ignoring_inline_code(text: str, prefix: str) -> tuple[str, int]:
    """在非行内代码片段里补前缀。"""
    parts: list[str] = []
    pos = 0
    count = 0
    for match in INLINE_CODE_RE.finditer(text):
        segment, n = prefix_image_links(text[pos:match.start()], prefix)
        parts.append(segment)
        parts.append(match.group(0))
        count += n
        pos = match.end()
    tail, n = prefix_image_links(text[pos:], prefix)
    parts.append(tail)
    count += n
    return "".join(parts), count


def prefix_image_links_skipping_code(text: str, prefix: str) -> tuple[str, int]:
    """同 prefix_image_links，但跳过围栏代码块和行内代码中的示例。"""
    parts: list[str] = []
    pos = 0
    count = 0
    for match in FENCE_RE.finditer(text):
        segment, n = _prefix_ignoring_inline_code(text[pos:match.start()], prefix)
        parts.append(segment)
        parts.append(match.group(0))
        count += n
        pos = match.end()
    tail, n = _prefix_ignoring_inline_code(text[pos:], prefix)
    parts.append(tail)
    count += n
    return "".join(parts), count


def process_file(path: Path, prefix: str, dry_run: bool,
                 skip_code: bool = False) -> tuple[int, bool]:
    """处理单个文件，返回 (替换次数, 是否发生了改动)。"""
    raw = path.read_bytes()
    if b"\x00" in raw[:8192]:
        raise OSError("看起来是二进制文件，已跳过")

    # surrogateescape: 非 UTF-8 字节原样保留，写回时一一还原
    text = raw.decode("utf-8", "surrogateescape")

    if skip_code:
        new_text, count = prefix_image_links_skipping_code(text, prefix)
    else:
        new_text, count = prefix_image_links(text, prefix)

    if count == 0 or new_text == text:
        return 0, False

    if not dry_run:
        tmp = path.with_name(path.name + ".fiximg.tmp")
        try:
            tmp.write_bytes(new_text.encode("utf-8", "surrogateescape"))
            os.replace(tmp, path)  # 原子替换，中断也不会留下半个文件
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass
            raise

    return count, True


def main(argv: list[str] | None = None) -> int:
    # Windows 控制台/管道下避免 UnicodeEncodeError
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    ap = argparse.ArgumentParser(
        description="给 Markdown 图片的相对地址补上前缀。只处理行内图片语法 ![alt](链接)。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例:\n"
            "  python fix_image_links.py content/post/2026zongjie/index.md "
            "https://img.genmin.icu/p/2026zongjie/ --dry-run\n"
            "  python fix_image_links.py content/post/2026zongjie/index.md "
            "https://img.genmin.icu/p/2026zongjie/"
        ),
    )
    ap.add_argument("file", help="要处理的 Markdown 文件路径")
    ap.add_argument("prefix", help="要补上的链接前缀，例如 https://img.genmin.icu/p/2026zongjie/")
    ap.add_argument("-n", "--dry-run", action="store_true", help="只统计不写入")
    ap.add_argument("--skip-code", action="store_true",
                    help="跳过围栏代码块与行内代码中的内容（避免改坏示例）")
    args = ap.parse_args(argv)

    try:
        prefix = normalize_prefix(args.prefix)
    except ValueError as exc:
        ap.error(str(exc))

    path = Path(args.file).expanduser()
    if not path.is_file():
        print(f"错误: 文件不存在 -> {path}", file=sys.stderr)
        return 2

    try:
        count, changed = process_file(path, prefix, args.dry_run, args.skip_code)
    except OSError as exc:
        print(f"错误: 无法处理 {path}: {exc}", file=sys.stderr)
        return 1

    if not changed:
        print(f"无需修改: {path}")
        return 0

    tag = "将修改" if args.dry_run else "已修改"
    verb = "预计替换" if args.dry_run else "已替换"
    print(f"[{tag}] {path}  ({count} 处)")
    print(f"{verb}: {count} 处")
    if args.dry_run:
        print("(这是 dry-run，未写入任何文件；去掉 --dry-run 即真正修改)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
