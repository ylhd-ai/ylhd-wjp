"""Reject files that are not allowed in a project commit."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import PurePosixPath


FORBIDDEN_PATH_PATTERNS = (
    re.compile(r"(^|/)(backend/tests|frontend/src/__tests__)(/|$)"),
    re.compile(r"(^|/)(test|tests)[^/]*\.(py|js|jsx|ts|tsx)$", re.IGNORECASE),
    re.compile(r"\.(test|spec)\.[^/]+$", re.IGNORECASE),
    re.compile(r"(^|/)\.env(?:\.[^/]*)?$", re.IGNORECASE),
    re.compile(r"(^|/)(node_modules|\.venv|venv|__pycache__|dist|logs)(/|$)", re.IGNORECASE),
    re.compile(r"(^|/)\.superpowers/brainstorm(/|$)", re.IGNORECASE),
    re.compile(r"(^|/)docs/superpowers/(plans|specs)(/|$)", re.IGNORECASE),
    re.compile(r"(^|/).+\.(db|sqlite|log|err)$", re.IGNORECASE),
    re.compile(r"(^|/)(server-stopped|\.last-port|\.last-token)$", re.IGNORECASE),
)


def staged_paths() -> list[str]:
    result = subprocess.run(
        [
            "git",
            "diff",
            "--cached",
            "--name-only",
            "--diff-filter=ACMRTUXB",
            "-z",
        ],
        check=True,
        capture_output=True,
    )
    return [path for path in result.stdout.decode("utf-8").split("\0") if path]


def forbidden_paths(paths: list[str]) -> list[str]:
    blocked: list[str] = []
    for path in paths:
        normalized = PurePosixPath(path.replace("\\", "/")).as_posix()
        if any(pattern.search(normalized) for pattern in FORBIDDEN_PATH_PATTERNS):
            blocked.append(path)
    return blocked


def main(argv: list[str] | None = None) -> int:
    paths = list(argv if argv is not None else sys.argv[1:])
    if not paths:
        paths = staged_paths()

    blocked = forbidden_paths(paths)
    if not blocked:
        return 0

    print("提交被阻止，以下暂存文件属于禁止提交内容：", file=sys.stderr)
    for path in blocked:
        print(f"- {path}", file=sys.stderr)
    print("请将这些文件移出暂存区；测试文件只执行验证，不提交。", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
