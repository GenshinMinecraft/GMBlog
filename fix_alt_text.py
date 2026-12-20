#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
fix_alt_text.py —— 递归遍历当前目录，把 Markdown 图片语法里的 alt 文本去掉：

    ![任意 alt](path)   ->   ![](path)

默认匹配"任意 alt 文本"；加 --exact 则只匹配字面量 ![alt text](

特性：
  * 纯标准库，Windows / Linux / macOS 全平台通用（Python 3.8+）
  * 只处理 .md 文件（传 --ext 可追加其它扩展名）
  * 递归子目录，自动跳过 .git / node_modules / venv 等目录
  * 二进制文件自动跳过（前 8KB 出现 NUL 字节即视为二进制）
  * 编码安全：用 UTF-8 + surrogateescape 读写，BOM、换行符(CRLF/LF)、
    非 UTF-8 文件中的其它字节都原样保留，不会把文件搞坏
  * 只有内容真的变了才回写；--dry-run 只报告不修改

用法：
    python fix_alt_text.py                    # 直接修改当前目录下的 .md
    python fix_alt_text.py --dry-run          # 只看看会改哪些
    python fix_alt_text.py -d D:\\docs -v      # 指定目录 + 逐文件输出
    python fix_alt_text.py --exact            # 只替换字面量 ![alt text](
    python fix_alt_text.py --skip-code        # 不动代码块/行内代码里的示例
    python fix_alt_text.py --ext .mdx         # 改为只处理 .mdx（替换默认的 .md）
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

# 只处理 Markdown 的 .md 文件；需要别的格式请显式传 --ext
DEFAULT_EXTS = [".md"]

# 默认跳过的目录名
SKIP_DIRS = {
    ".git", ".hg", ".svn", ".idea", ".vscode", ".vs",
    "node_modules", "__pycache__", ".mypy_cache", ".pytest_cache",
    ".venv", "venv", "env", "dist", "build", "target", ".next", ".cache",
}

# 任意 alt：不跨行、不含右方括号
PATTERN_ANY = re.compile(r"!\[[^\]\r\n]*\]\(")
# 字面量 alt text
PATTERN_EXACT = re.compile(re.escape("![alt text]("))

REPLACEMENT = "![]("

# 围栏代码块 ``` ... ``` 与行内代码 `...`
FENCE_RE = re.compile(r"(?ms)^[ \t]*(```|~~~).*?^[ \t]*\1[^\n]*$")
INLINE_CODE_RE = re.compile(r"`[^`\r\n]*`")


def sub_inline_aware(text: str, pattern: re.Pattern[str]) -> tuple[str, int]:
    """在上一层的片段里再避开行内代码 `...`。"""
    parts: list[str] = []
    count = 0
    pos = 0
    for m in INLINE_CODE_RE.finditer(text):
        seg, c = pattern.subn(REPLACEMENT, text[pos:m.start()])
        parts.append(seg)
        parts.append(m.group(0))
        count += c
        pos = m.end()
    tail, c = pattern.subn(REPLACEMENT, text[pos:])
    count += c
    parts.append(tail)
    return "".join(parts), count


def is_binary(data: bytes) -> bool:
    """前 8KB 里有 NUL 就当二进制跳过。"""
    return b"\x00" in data[:8192]


def iter_files(root: Path, exts: set[str]):
    """递归产出需要处理的文件路径。"""
    for dirpath, dirnames, filenames in os.walk(root):
        # 就地裁剪，避免进入跳过目录（也不跟随符号链接目录）
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS and not os.path.islink(os.path.join(dirpath, d))
        )
        for name in sorted(filenames):
            p = Path(dirpath) / name
            if exts and p.suffix.lower() not in exts:
                continue
            if p.is_symlink() or not p.is_file():
                continue
            yield p


def process_file(path: Path, pattern: re.Pattern[str], dry_run: bool,
                 skip_code: bool = False) -> tuple[int, bool]:
    """返回 (替换次数, 是否写入)。"""
    try:
        raw = path.read_bytes()
    except OSError as e:
        print(f"[跳过] 无法读取 {path}: {e}", file=sys.stderr)
        return 0, False

    if is_binary(raw):
        return 0, False

    # surrogateescape: 非 UTF-8 字节原样保留，写回时一一还原
    try:
        text = raw.decode("utf-8", "surrogateescape")
    except Exception as e:  # 理论上不会发生
        print(f"[跳过] 解码失败 {path}: {e}", file=sys.stderr)
        return 0, False

    if skip_code:
        # 先按代码块切分，再在非代码块片段里避开行内代码
        parts: list[str] = []
        count = 0
        pos = 0
        for m in FENCE_RE.finditer(text):
            seg, c = sub_inline_aware(text[pos:m.start()], pattern)
            parts.append(seg)
            parts.append(m.group(0))
            count += c
            pos = m.end()
        tail, c = sub_inline_aware(text[pos:], pattern)
        parts.append(tail)
        count += c
        new_text = "".join(parts)
    else:
        new_text, count = pattern.subn(REPLACEMENT, text)

    if count == 0 or new_text == text:
        return 0, False

    if not dry_run:
        tmp = path.with_name(path.name + ".fixalt.tmp")
        try:
            tmp.write_bytes(new_text.encode("utf-8", "surrogateescape"))
            os.replace(tmp, path)  # 原子替换，中断也不会留下半个文件
        except OSError as e:
            print(f"[失败] 无法写入 {path}: {e}", file=sys.stderr)
            try:
                tmp.unlink()
            except OSError:
                pass
            return 0, False

    return count, True


def main(argv: list[str] | None = None) -> int:
    # Windows 控制台/管道下避免 UnicodeEncodeError
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    ap = argparse.ArgumentParser(
        description="把 Markdown 图片语法 ![...]( 批量替换为 ![]( 。"
                    "默认只扫描 .md 文件。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例:\n  python fix_alt_text.py --dry-run -v\n  python fix_alt_text.py --exact",
    )
    ap.add_argument("-d", "--dir", default=".", help="要遍历的根目录，默认当前目录")
    ap.add_argument("-n", "--dry-run", action="store_true", help="只统计不写入")
    ap.add_argument("-v", "--verbose", action="store_true", help="逐文件打印修改明细")
    ap.add_argument("--exact", action="store_true", help="只替换字面量 '![alt text]('")
    ap.add_argument("--skip-code", action="store_true",
                    help="跳过围栏代码块与行内代码中的内容（避免改坏示例）")
    ap.add_argument("--ext", action="append", metavar="EXT",
                    help="替换默认的扩展名过滤，可重复；默认只有: "
                         + " ".join(DEFAULT_EXTS))
    ap.add_argument("--all-ext", action="store_true",
                    help="不按扩展名过滤，处理所有文本文件（慎用）")
    args = ap.parse_args(argv)

    root = Path(args.dir).expanduser().resolve()
    if not root.is_dir():
        print(f"错误: 目录不存在 -> {root}", file=sys.stderr)
        return 2

    if args.all_ext:
        exts: set[str] = set()
    elif args.ext:
        exts = {e.lower() if e.startswith(".") else "." + e.lower() for e in args.ext}
    else:
        exts = set(DEFAULT_EXTS)

    pattern = PATTERN_EXACT if args.exact else PATTERN_ANY

    scanned = changed = total = 0
    for path in iter_files(root, exts):
        scanned += 1
        count, written = process_file(path, pattern, args.dry_run, args.skip_code)
        if count:
            changed += 1
            total += count
            rel = path.relative_to(root)
            tag = "将修改" if args.dry_run else "已修改"
            if args.verbose or args.dry_run:
                print(f"[{tag}] {rel}  ({count} 处)")
            else:
                print(f"[{tag}] {rel}")

    verb = "预计替换" if args.dry_run else "已替换"
    print("-" * 56)
    print(f"扫描文件: {scanned}   改动文件: {changed}   {verb}: {total} 处")
    if args.dry_run and changed:
        print("(这是 dry-run，未写入任何文件；去掉 --dry-run 即真正修改)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
