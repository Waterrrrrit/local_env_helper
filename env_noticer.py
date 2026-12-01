"""Minimal, local-only Python environment report."""

import argparse
import json
import os
import sys

OS_FAMILIES = {
    "aix": "AIX",
    "darwin": "macOS",
    "freebsd": "FreeBSD",
    "linux": "Linux",
    "win32": "Windows",
}
IMPLEMENTATIONS = {
    "cpython": "CPython",
    "pypy": "PyPy",
    "graalpy": "GraalPy",
}


def build_report():
    return {
        "os_family": OS_FAMILIES.get(sys.platform, "Other"),
        "python_version": ".".join(str(part) for part in sys.version_info[:3]),
        "python_implementation": IMPLEMENTATIONS.get(sys.implementation.name, "Other"),
    }


def require_local_path(path):
    # Reject UNC paths and Windows device namespaces before opening anything.
    if path.replace("\\", "/").startswith("//"):
        raise ValueError("Network and device paths are not supported.")


def save_new_report(path, report):
    require_local_path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(report)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="Optionally write a new report to a local file.")
    args = parser.parse_args(argv)
    report = json.dumps(build_report(), indent=2) + "\n"
    if args.output is None:
        print(report, end="")
    else:
        try:
            save_new_report(args.output, report)
        except (OSError, ValueError):
            print("Could not create a new local report. Existing files are not overwritten.", file=sys.stderr)
            return 1
        print("Local report saved.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
