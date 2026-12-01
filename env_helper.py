"""Check Python imports locally without executing or sending the source."""

import argparse
import ast
from importlib.metadata import packages_distributions
import os
from pathlib import Path
import stat
import sys

from env_noticer import require_local_path

MAX_SOURCE_BYTES = 1_048_576


def read_python_source(path):
    require_local_path(str(path))
    if path.suffix.lower() != ".py" or not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError("Expected a regular .py file.")
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    flags |= getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(path, flags), "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError("Expected a regular .py file.")
        source = handle.read(MAX_SOURCE_BYTES + 1)
    if len(source) > MAX_SOURCE_BYTES:
        raise ValueError("Source file is too large.")
    return source


def get_absolute_imports(tree):
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(name.name.partition(".")[0] for name in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            names.add(node.module.partition(".")[0])
    return names


def detect_unresolved(names, directory, installed):
    known = sys.stdlib_module_names | installed
    return sorted(
        name for name in names - known
        if not (directory / (name + ".py")).is_file()
        and not (directory / name).is_dir()
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="One local Python source file (up to 1 MiB).")
    parser.add_argument("--show-imports", action="store_true",
                        help="Also print unresolved module names to this terminal.")
    args = parser.parse_args(argv)
    try:
        tree = ast.parse(read_python_source(args.source))
    except (SyntaxError, UnicodeError, RecursionError):
        print("Could not parse the Python source; its contents were not displayed.", file=sys.stderr)
        return 1
    except (OSError, ValueError):
        print("Select a readable, regular local .py file of at most 1 MiB.", file=sys.stderr)
        return 1

    names = get_absolute_imports(tree)
    try:
        unresolved = detect_unresolved(names, args.source.parent, set(packages_distributions()))
    except (OSError, ValueError):
        print("Could not inspect local package metadata.", file=sys.stderr)
        return 1
    print(f"Local static check: {len(names)} top-level import(s); {len(unresolved)} not detected.")
    if args.show_imports and unresolved:
        print("Not detected:", ", ".join(unresolved))
    print("Dynamic and relative imports are not checked.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
