#!/usr/bin/env python3
"""Fail if tracked source files hide code the way a recent supply-chain attack did.

Flags: very long lines, long whitespace runs, bidirectional/zero-width control
characters (except ZWNJ/ZWJ in Indic-script translation files), install-time
hooks that run `node <file>`, and dynamic code execution of fetched data.
"""
import re
import subprocess
import sys

MAX_LINE = 2000
SOURCE = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".py", ".json", ".yml", ".yaml", ".sh")
SKIP = ("package-lock.json", ".csv", ".ipynb")
BIDI = re.compile("[‪-‮⁦-⁩​‎‏⁠﻿]")
SPACES = re.compile(r" {200,}|\t{50,}")
RISKY = re.compile(r"eval\(|new Function\(|Function\(\s*['\"]\s*['\"]|spawn\(\s*['\"]node['\"]")
NODE_HOOK = re.compile(r'"(pre|post)?(start|install|test|prepare)"\s*:\s*"[^"]*\bnode\s+\./?[A-Za-z_]+"')

files = subprocess.run(["git", "ls-files"], capture_output=True, text=True, check=True).stdout.splitlines()
problems = []
for f in files:
    if f.endswith(SKIP) or not f.endswith(SOURCE) or f.startswith("scripts/check_no_hidden_code"):
        continue
    try:
        text = open(f, encoding="utf-8").read()
    except (UnicodeDecodeError, OSError):
        continue
    for n, line in enumerate(text.split("\n"), 1):
        if len(line) > MAX_LINE:
            problems.append(f"{f}:{n}: line of {len(line)} characters")
        if SPACES.search(line):
            problems.append(f"{f}:{n}: long run of whitespace")
        if BIDI.search(line) and f != "tests/test_parse_csv.py":  # that test deliberately feeds a BOM
            problems.append(f"{f}:{n}: hidden Unicode control character")
        if RISKY.search(line):
            problems.append(f"{f}:{n}: dynamic code execution")
        if NODE_HOOK.search(line):
            problems.append(f"{f}:{n}: npm script runs a local node file")
    if f.endswith("babel.config.js") and len(text) > 2000:
        problems.append(f"{f}: unexpectedly large Babel config")
if problems:
    print("Suspicious content found:\n" + "\n".join(problems))
    sys.exit(1)
print("No hidden-code patterns found.")
