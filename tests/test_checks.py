"""新加的机械检查：每条规则一组正反例。"""

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "v2" / "seedance-video-prompt" / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "v2" / "gpt-image-prompt" / "scripts"))

import check_refs  # noqa: E402
import image_defaults  # noqa: E402
from validate_prompt import validate_prompt  # noqa: E402


def codes(text: str, **kwargs) -> list[str]:
    kwargs.setdefault("duration", 30)
    return [issue.code for issue in validate_prompt(text, **kwargs)]


def shot(number: int, start: int, end: int, body: str) -> str:
    return f"镜头{number}（{start}–{end}秒）：{body}\n"


GOOD_BODY = "中景，镜头固定。他推开门走进来。结束时：他停在门口。"


def multi_shot(bodies: list[tuple[int, int, str]]) -> str:
    return "".join(shot(i + 1, a, b, body) for i, (a, b, body) in enumerate(bodies))


GOOD_SIX = multi_shot([(0, 5, GOOD_BODY), (5, 10, GOOD_BODY), (10, 15, GOOD_BODY), (15, 20, GOOD_BODY), (20, 25, GOOD_BODY), (25, 30, GOOD_BODY)])


class StructureTests(unittest.TestCase):
    def test_good_multi_shot_passes(self) -> None:
        self.assertEqual([], codes(GOOD_SIX))

    def test_section_label_brackets(self) -> None:
        self.assertIn("section-label", codes("【画风】三渲二。\n0—30秒：他走近。"))
        self.assertNotIn("section-label", codes("画风：三渲二。\n0—30秒：他走近。"))

    def test_shot_count(self) -> None:
        three = multi_shot([(0, 10, GOOD_BODY), (10, 20, GOOD_BODY), (20, 30, GOOD_BODY)])
        self.assertIn("shot-count", codes(three))
        self.assertNotIn("shot-count", codes(GOOD_SIX))

    def test_shot_length(self) -> None:
        prompt = multi_shot([(0, 1, GOOD_BODY), (1, 9, GOOD_BODY), (9, 14, GOOD_BODY), (14, 19, GOOD_BODY), (19, 24, GOOD_BODY), (24, 30, GOOD_BODY)])
        self.assertEqual(2, codes(prompt).count("shot-length"))

    def test_long_take_allows_up_to_twelve_seconds(self) -> None:
        body = "镜头环绕他半圈。他抬手。结束时：他站定。"
        prompt = multi_shot([(0, 10, body), (10, 15, GOOD_BODY), (15, 20, GOOD_BODY), (20, 25, GOOD_BODY), (25, 30, GOOD_BODY)])
        self.assertNotIn("shot-length", codes(prompt))

    def test_camera_first(self) -> None:
        late = "他推开门走进来。镜头固定在门口。结束时：他站着。"
        prompt = multi_shot([(0, 5, late)] + [(a, a + 5, GOOD_BODY) for a in range(5, 30, 5)])
        self.assertEqual(["camera-first"], codes(prompt))

    def test_camera_first_skips_scene_reference_sentence(self) -> None:
        body = "硬切，场景照@图片2。侧面全景，机位固定。他走进来。"
        prompt = "@图片1：只照他。@图片2：只照场景。\n" + multi_shot([(0, 5, body)] + [(a, a + 5, GOOD_BODY) for a in range(5, 30, 5)])
        self.assertNotIn("camera-first", codes(prompt))

    def test_beat_density(self) -> None:
        dense = "中景，镜头固定。他坐下。他拿起杯子。他喝水。他放下杯子。他擦嘴。他起身。"
        prompt = multi_shot([(0, 2, dense), (2, 6, GOOD_BODY), (6, 12, GOOD_BODY), (12, 18, GOOD_BODY), (18, 24, GOOD_BODY), (24, 30, GOOD_BODY)])
        self.assertEqual(["beat-density"], codes(prompt))

    def test_one_take_needs_continue_phrase(self) -> None:
        bad = "一镜到底。\n0—10秒：他走近。\n10—20秒：他转身。\n20—30秒：他离开。"
        good = "一镜到底。\n0—10秒：他走近。\n10—20秒：镜头不停，继续跟着他转身。\n20—30秒：镜头不停，继续跟着他离开。"
        self.assertEqual(2, codes(bad).count("one-take-continue"))
        self.assertNotIn("one-take-continue", codes(good))


class DialogueTests(unittest.TestCase):
    def test_corner_quotes_for_dialogue(self) -> None:
        self.assertIn("dialogue-braces", codes("0—30秒：他（低沉男声）：「走吧。」"))

    def test_repeated_line(self) -> None:
        prompt = "0—15秒：他（低沉男声）：{走吧。}\n15—30秒：他（低沉男声）：{走吧。}"
        self.assertIn("dialogue-repeated", codes(prompt))

    def test_digits_in_line(self) -> None:
        self.assertIn("dialogue-digits", codes("0—30秒：他（低沉男声）：{あと3分だ。}"))

    def test_long_japanese_line(self) -> None:
        line = "いつまでもここでまっているわけにはいかないんだよおまえ"
        self.assertIn("dialogue-line-long", codes(f"0—30秒：他（低沉男声）：{{{line}}}"))

    def test_japanese_line_too_long_for_shot(self) -> None:
        body = "近景，镜头固定。凯尔（日语，低沉男声）：{もう遅い。中にはいれ。}"
        prompt = multi_shot([(0, 2, body)] + [(a, a + 4, GOOD_BODY) for a in range(2, 30, 4)])
        self.assertIn("dialogue-too-long-for-shot", codes(prompt))


class AudioTests(unittest.TestCase):
    def test_ambient_must_reach_the_end(self) -> None:
        self.assertIn("ambient-to-end", codes("0—30秒：他走近。\n环境声：\n0—20秒：<风声>。"))
        self.assertNotIn("ambient-to-end", codes("0—30秒：他走近。\n环境声：\n0—30秒：<风声>一直持续到最后一秒。"))

    def test_music_sentence_once_and_first(self) -> None:
        sentence = "全片不要背景音乐、配乐、旋律、乐器声和电子铺底音。"
        self.assertEqual([], codes(sentence + "\n0—30秒：他走近。"))
        self.assertIn("music-sentence-position", codes("0—30秒：他走近。\n" + sentence))
        self.assertIn("music-sentence-repeat", codes(sentence + "\n0—30秒：他走近。" + sentence))


class ReferenceTests(unittest.TestCase):
    def test_limits_follow_the_platform_not_ten(self) -> None:
        refs = "".join(f"@图片{i}：只照场景{i}。\n" for i in range(1, 13))
        self.assertEqual([], codes(refs + "0—30秒：他走近。"))
        many = "".join(f"@图片{i}：只照场景{i}。\n" for i in range(1, 32))
        self.assertIn("reference-limit", codes(many + "0—30秒：他走近。"))

    def test_numbering_gap(self) -> None:
        self.assertIn("reference-numbering", codes("@图片1：只照他。@图片3：只照场景。\n0—30秒：他走近。"))

    def test_undeclared_reference(self) -> None:
        prompt = "@图片1：只照他。\n0—30秒：他走到@图片2的门口。"
        self.assertIn("reference-undeclared", codes(prompt))
        self.assertNotIn("reference-undeclared", codes("以@图片1至@图片3的顺序作为关键帧。\n0—30秒：从@图片1到@图片3。"))

    def test_cli_needs_res_placeholders(self) -> None:
        self.assertIn("cli-plain-reference", codes("@图片1：只照他。\n0—30秒：他走近。", cli=True))
        self.assertNotIn("cli-plain-reference", codes("{{res:abc}}：只照他。\n0—30秒：他走近。", cli=True))

    def test_pippit_length(self) -> None:
        self.assertIn("prompt-length", codes("0—30秒：" + "他走近。" * 1300, platform="pippit"))


class RefImageTests(unittest.TestCase):
    def _png(self, directory: str, width: int, height: int) -> Path:
        import struct
        import zlib

        raw = b"".join(b"\x00" + b"\x00" * width for _ in range(height))
        def chunk(kind: bytes, data: bytes) -> bytes:
            return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
        path = Path(directory) / f"{width}x{height}.png"
        path.write_bytes(data)
        return path

    def test_aspect_ratio(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            self.assertEqual([], check_refs.check(self._png(directory, 160, 90)))
            self.assertEqual(1, len(check_refs.check(self._png(directory, 300, 100))))


class ImageDefaultsTests(unittest.TestCase):
    GOOD = {"endpoint": "images.edit", "model": "gpt-image-2.6-sunburst", "quality": "max", "complexity": "high", "size": "2352x3520"}

    def test_defaults_pass(self) -> None:
        self.assertEqual([], image_defaults.request_issues(self.GOOD))

    def test_wrong_params(self) -> None:
        bad = dict(self.GOOD, model="gpt-image-2", quality="high", complexity="medium", endpoint="responses")
        self.assertEqual(4, len(image_defaults.request_issues(bad)))

    def test_sizes(self) -> None:
        self.assertEqual([], image_defaults.size_issues("2688x1152"))
        self.assertTrue(image_defaults.size_issues("2560x3840"))
        self.assertTrue(image_defaults.size_issues("1000x1000"))

    def test_skill_text_matches_defaults(self) -> None:
        text = (REPO_ROOT / "v2" / "gpt-image-prompt" / "SKILL.md").read_text(encoding="utf-8")
        for value in (image_defaults.DEFAULT_MODEL, f"quality: {image_defaults.DEFAULT_QUALITY}", f"complexity: {image_defaults.DEFAULT_COMPLEXITY}"):
            self.assertIn(value, text)


def with_last(body: str, length: int = 5) -> str:
    start = 30 - length
    first = [(a, a + 5, GOOD_BODY) for a in range(0, start - start % 5, 5)]
    if first and first[-1][1] != start:
        first[-1] = (first[-1][0], start, GOOD_BODY)
    return multi_shot(first + [(start, 30, body)])


class CraftTests(unittest.TestCase):
    """12-07 盲评里最少规则组丢分的地方。"""

    def test_ending_hold(self) -> None:
        self.assertIn("ending-hold", codes(with_last("近景，镜头固定。他转身走开。结束时：他走出画面。")))
        self.assertIn("ending-hold", codes(with_last("近景，镜头固定。他转身，画面停住。", length=2)))
        self.assertNotIn("ending-hold", codes(with_last("近景，镜头缓慢拉远。他转身，画面停留在他的背影上。")))

    def test_cut_inside_shot(self) -> None:
        self.assertIn("cut-inside-shot", codes(with_last("中景，镜头固定。他抬头，切到他的手。结束时：画面停住。")))
        self.assertIn("cut-inside-shot", codes(with_last("中景，镜头固定。他开口，反打对方。结束时：画面停住。")))
        self.assertNotIn("cut-inside-shot", codes(with_last("硬切，中景，镜头固定。他抬头。结束时：画面停住。")))

    def test_unscripted_speech(self) -> None:
        self.assertIn("unscripted-speech", codes(with_last("中景，镜头固定。他比划着说个不停。结束时：画面停住。")))
        self.assertIn("unscripted-speech", codes(with_last("中景，镜头固定。他低头嘀咕。结束时：画面停住。")))
        spoken = "中景，镜头固定。他开口说，嘴一张一合。凯尔（日语，低沉，对杰拉德）：{行くぞ。}结束时：画面停住。"
        self.assertNotIn("unscripted-speech", codes(with_last(spoken)))

    def test_staging_sides(self) -> None:
        two = "角色：全片只有凯尔和杰拉德两人。\n" + GOOD_SIX
        self.assertIn("staging-sides", codes(two))
        staged = "角色：全片只有凯尔和杰拉德两人。\n场景布局：凯尔在桌子左侧，杰拉德在右侧；镜头始终在两人连线靠窗的一侧。\n" + GOOD_SIX
        self.assertNotIn("staging-sides", codes(staged))
        self.assertNotIn("staging-sides", codes(GOOD_SIX))
