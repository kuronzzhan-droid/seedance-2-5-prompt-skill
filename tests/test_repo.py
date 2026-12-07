"""仓库自检：示例过检、引用的文件存在、技能 frontmatter 和大小。"""

import re
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
V2 = REPO_ROOT / "v2"
sys.path.insert(0, str(V2 / "seedance-video-prompt" / "scripts"))

from validate_prompt import validate_prompt  # noqa: E402

# 示例必须通过的检查；镜头数、节拍密度这类启发式只提醒，不让示例挂掉。
STRICT_CODES = {
    "ui-parameter", "time-title", "timestamp-start", "timestamp-gap", "timestamp-overlap", "timestamp-end",
    "section-label", "negative-phrasing", "risky-word", "dialogue-braces", "dialogue-voice-binding",
    "dialogue-repeated", "reference-limit", "reference-undeclared", "music-sentence-repeat",
    "music-sentence-position", "white-model-reference", "white-model-mapping",
}
VIDEO_DIRS = [V2 / "seedance-video-prompt", V2 / "kemono-short-film-craft"]
ACCOUNT_SKILL_LIMIT = 48 * 1024


def video_examples():
    for directory in VIDEO_DIRS:
        for path in sorted(directory.rglob("*.md")):
            text = path.read_text(encoding="utf-8")
            for match in re.finditer(r"(<!-- example-fragment -->\s*)?```text\n(.*?)```", text, re.S):
                if len(match.group(2)) >= 300:
                    yield path, text[: match.start()].count("\n") + 1, match.group(2), bool(match.group(1))


class RepoTests(unittest.TestCase):
    def test_video_examples_pass_strict_checks(self) -> None:
        count = 0
        for path, line, example, fragment in video_examples():
            count += 1
            bad = [i for i in validate_prompt(example) if i.code in STRICT_CODES]
            if fragment:
                bad = [i for i in bad if not i.code.startswith("timestamp")]
            with self.subTest(path=f"{path.relative_to(REPO_ROOT)}:{line}"):
                self.assertEqual([], [f"{i.code}: {i.message}" for i in bad])
        self.assertGreater(count, 20)

    def test_referenced_files_exist(self) -> None:
        for skill in V2.glob("*/SKILL.md"):
            text = skill.read_text(encoding="utf-8")
            for ref in set(re.findall(r"`((?:references|scripts)/[\w./-]+)`", text)):
                if ref.endswith("creator-profile.md"):
                    continue  # 个人档案不进公开仓库
                with self.subTest(skill=skill.parent.name, ref=ref):
                    self.assertTrue((skill.parent / ref).exists())

    def test_frontmatter(self) -> None:
        for skill in V2.glob("*/SKILL.md"):
            head = skill.read_text(encoding="utf-8").split("---")[1]
            with self.subTest(skill=skill.parent.name):
                self.assertRegex(head, r"(?m)^name: [a-z0-9-]+$")
                self.assertRegex(head, r"(?m)^description: .{20,}")

    # 仓库版现在约 52 KB，账号里的副本是手工精简过的。第二个 PR 按对照结果缩减后去掉这个标记。
    @unittest.expectedFailure
    def test_skill_fits_account_limit(self) -> None:
        size = (V2 / "seedance-video-prompt" / "SKILL.md").stat().st_size
        self.assertLessEqual(size, ACCOUNT_SKILL_LIMIT, f"SKILL.md 有 {size} 字节，账号技能上限 48 KB")
