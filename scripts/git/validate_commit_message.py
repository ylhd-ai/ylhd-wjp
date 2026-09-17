"""Validate that a Git commit subject contains a Chinese summary."""

import re
import sys
from pathlib import Path


CHINESE_CHARACTERS = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")


def commit_subject(message: str) -> str:
    """Return the first non-comment line from a Git commit message."""
    for line in message.splitlines():
        subject = line.strip()
        if subject and not subject.startswith("#"):
            return subject
    return ""


def main(argv: list[str] | None = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    if len(args) != 1:
        print("用法：validate_commit_message.py <提交消息文件>", file=sys.stderr)
        return 2

    try:
        message = Path(args[0]).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"无法读取提交消息：{exc}", file=sys.stderr)
        return 2

    subject = commit_subject(message)
    if not CHINESE_CHARACTERS.search(subject):
        print("提交摘要必须包含中文描述。", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
