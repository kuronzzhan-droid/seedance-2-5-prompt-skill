#!/usr/bin/env python3
"""GPT Image API 出图默认值和尺寸规则（项目说明 2026-11-05），技能文字以这里为准。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DEFAULT_MODEL = "gpt-image-2.6-sunburst"
DEFAULT_QUALITY = "max"
DEFAULT_COMPLEXITY = "high"
ALLOWED_ENDPOINTS = ("images.generate", "images.edit")

MAX_LONG_EDGE = 3840
MAX_ASPECT = 3.0
MIN_PIXELS = 655_360
MAX_PIXELS = 8_294_400


def size_issues(size: str) -> list[str]:
    if size == "auto":
        return []
    try:
        width, height = (int(part) for part in size.lower().split("x"))
    except ValueError:
        return [f"size 写成 宽x高：{size}"]
    issues = []
    if width % 16 or height % 16:
        issues.append(f"宽高都要是 16 的倍数：{size}")
    if max(width, height) > MAX_LONG_EDGE:
        issues.append(f"长边不超过 {MAX_LONG_EDGE}：{size}")
    if max(width, height) / min(width, height) > MAX_ASPECT:
        issues.append(f"长短边比不超过 3:1：{size}")
    if not MIN_PIXELS <= width * height <= MAX_PIXELS:
        issues.append(f"总像素要在 {MIN_PIXELS:,} 到 {MAX_PIXELS:,} 之间：{size}")
    return issues


def request_issues(request: dict) -> list[str]:
    """检查一条 API 出图请求是否用了项目默认值。"""
    issues = []
    if request.get("endpoint", "images.edit") not in ALLOWED_ENDPOINTS:
        issues.append(f"只走 Images API（{' / '.join(ALLOWED_ENDPOINTS)}）")
    if request.get("model") != DEFAULT_MODEL:
        issues.append(f"model 用 {DEFAULT_MODEL}")
    if request.get("quality") != DEFAULT_QUALITY:
        issues.append(f"quality 用 {DEFAULT_QUALITY}")
    if request.get("complexity") != DEFAULT_COMPLEXITY:
        issues.append(f"complexity 用 {DEFAULT_COMPLEXITY}")
    if "size" in request:
        issues.extend(size_issues(str(request["size"])))
    return issues


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="检查 GPT Image API 出图请求的参数")
    parser.add_argument("request", help="请求参数的 JSON 文件")
    args = parser.parse_args(argv)
    issues = request_issues(json.loads(Path(args.request).read_text(encoding="utf-8-sig")))
    for issue in issues:
        print(f"[ERROR] {issue}")
    if not issues:
        print("PASS")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
