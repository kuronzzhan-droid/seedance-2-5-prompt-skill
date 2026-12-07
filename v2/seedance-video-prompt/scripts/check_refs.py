#!/usr/bin/env python3
"""检查要上传给即梦 / Dreamina / Pippit 的参考图：宽高比和文件大小。"""

from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

MIN_ASPECT = 0.4
MAX_ASPECT = 2.5
SIZE_LIMITS_MB = {"pippit": 10}


def image_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", data[16:24])
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        chunk = data[12:16]
        if chunk == b"VP8X":
            return 1 + int.from_bytes(data[24:27], "little"), 1 + int.from_bytes(data[27:30], "little")
        if chunk == b"VP8 ":
            width, height = struct.unpack("<HH", data[26:30])
            return width & 0x3FFF, height & 0x3FFF
        if chunk == b"VP8L":
            bits = int.from_bytes(data[21:25], "little")
            return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    if data[:2] == b"\xff\xd8":
        index = 2
        while index < len(data):
            if data[index] != 0xFF:
                index += 1
                continue
            marker = data[index + 1]
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                index += 2
                continue
            length = struct.unpack(">H", data[index + 2 : index + 4])[0]
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                height, width = struct.unpack(">HH", data[index + 5 : index + 9])
                return width, height
            index += 2 + length
    raise ValueError("不认识的图片格式（支持 PNG、JPEG、WebP）")


def check(path: Path, platform: str | None = None) -> list[str]:
    issues = []
    try:
        width, height = image_size(path)
    except (ValueError, struct.error) as error:
        return [f"{path.name}：{error}"]
    ratio = width / height
    if not MIN_ASPECT <= ratio <= MAX_ASPECT:
        issues.append(f"{path.name}：宽高比 {ratio:.2f}（{width}×{height}），要在 {MIN_ASPECT}–{MAX_ASPECT} 之间，超出时提交直接失败")
    limit = SIZE_LIMITS_MB.get((platform or "").lower())
    if limit is not None and path.stat().st_size > limit * 1024 * 1024:
        issues.append(f"{path.name}：{path.stat().st_size / 1048576:.1f} MB，{platform} 单张上限 {limit} MB，转成最高质量 JPG")
    return issues


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="检查参考图的宽高比和大小")
    parser.add_argument("images", nargs="+")
    parser.add_argument("--platform", help="提交平台，例如 pippit")
    args = parser.parse_args(argv)
    issues = [issue for image in args.images for issue in check(Path(image), args.platform)]
    for issue in issues:
        print(f"[ERROR] {issue}")
    if not issues:
        print("PASS")
    return 1 if issues else 0


if __name__ == "__main__":
    raise SystemExit(main())
