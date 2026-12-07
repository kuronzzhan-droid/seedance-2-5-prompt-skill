#!/usr/bin/env python3
"""Validate common Seedance 2.5 prompt contracts."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


EPSILON = 1e-6

SECOND_RANGE_RE = re.compile(
    r"(?P<start>\d+(?:\.\d+)?)\s*(?:—|–|-|~|至)\s*"
    r"(?P<end>\d+(?:\.\d+)?)\s*(?:秒|s)",
    re.IGNORECASE,
)
CLOCK_RANGE_RE = re.compile(
    r"\[?\s*(?P<start_min>\d{1,2}):(?P<start_sec>\d{2}(?:\.\d+)?)\s*"
    r"(?:—|–|-)\s*(?P<end_min>\d{1,2}):(?P<end_sec>\d{2}(?:\.\d+)?)\s*"
    r"(?:s)?\s*\]?",
    re.IGNORECASE,
)
TIME_TITLE_RE = re.compile(
    r"(?:\d+(?:\.\d+)?\s*(?:—|–|-|~|至)\s*\d+(?:\.\d+)?\s*(?:秒|s)"
    r"|\[\s*\d{1,2}:\d{2}(?:\.\d+)?\s*(?:—|–|-)\s*"
    r"\d{1,2}:\d{2}(?:\.\d+)?\s*(?:s)?\s*\])\s*【[^】\r\n]+】",
    re.IGNORECASE,
)
UI_PARAMETER_PATTERNS = (
    re.compile(r"(?:全片|总时长|视频时长)\s*[:：]?\s*\d+(?:\.\d+)?\s*秒", re.IGNORECASE),
    re.compile(r"(?<!\d)(?:16\s*[:：]\s*9|9\s*[:：]\s*16|21\s*[:：]\s*9)(?!\d)"),
    re.compile(r"(?<!\d)(?:480|720|1080)\s*p\+?(?!\w)", re.IGNORECASE),
)
NEGATIVE_PHRASE_RE = re.compile(
    r"不要|没有|不是|禁止|避免|不参考|不出现|不切换|不融合|不互换"
    r"|无(?!缝|论|数|限|人机|线|比)"
)
AUDIO_REFERENCE_RE = re.compile(r"@音频\s*(\d+)")
DIALOGUE_RE = re.compile(r"「[^」]+」|\{[^{}\n]+\}")
VOICE_BINDING_RE = re.compile(r"声音参考|音色|声线|嗓音|[男女]孩?声|童声|[男女][低中高]音|@音频\s*\d+|\bvoice\b|@Audio\s*\d+", re.IGNORECASE)
# 实测后保留的唯一一句否定：音乐排除句（正面写法压不住配乐）。
MUSIC_EXCLUSION_RE = re.compile(r"(?:全片|全程|全段)?不要背景音乐[^。\n]*。?")
SHOT_HEADER_RE = re.compile(r"镜头\s*\d+\s*[（(]\s*$")
LINE_START_RE = re.compile(r"(?:^|\n)[ \t]*(?:[-*•]\s*)?\[?\s*$")
RISKY_WORDS = {
    "逆光": "“逆光”会在角色头顶生成光晕，改写光源在画外哪一侧。",
    "大声": "“大声”会把音高抬离声音参考，语气写平常的（“压低声音但有力”）。",
    "半蹲": "“半蹲”常被画成四肢着地，写具体姿势（“单膝跪地，上身挺直”）。",
    "正常人眼": "“正常人眼”会在兽脸上画出人眼，写“@图片N里的琥珀色动物眼，带柔和的眼神光”。",
    "脸红": "兽人脸红看不见，改用耳朵、尾巴、视线或吻部的动作。",
    "眼睛一亮": "“眼睛一亮”可能让眼睛发光，改写视线和耳朵的动作。",
    "高级感": "空词，换成具体的镜头、光线和材质。",
    "电影感": "空词，换成具体的镜头、光线和材质。",
    "丝滑": "空词，写运镜的起点、走法和时长。",
    "嗜血": "容易被审核误伤，改写成看得见的动作和力道（火星、尘土、划痕）。",
    "撕咬": "容易被审核误伤，改写成看得见的动作和力道（火星、尘土、划痕）。",
    "性感": "容易被审核误伤，换成具体的剪裁和材质。",
}
SHOT_RE = re.compile(
    r"镜头\s*(?P<num>\d+)\s*[（(]\s*(?P<start>\d+(?:\.\d+)?)\s*(?:—|–|-|~|至)\s*"
    r"(?P<end>\d+(?:\.\d+)?)\s*(?:秒|s)\s*[)）]\s*[:：]?",
    re.IGNORECASE,
)
SECTION_LABEL_RE = re.compile(r"^[ \t]*【[^】\r\n]{1,8}】", re.MULTILINE)
CORNER_DIALOGUE_RE = re.compile(r"[:：]\s*「[^」\n]+」")
CAMERA_WORDS_RE = re.compile(
    r"镜头|机位|运镜|推近|推到|推向|拉远|拉开|拉回|摇|平移|横移|跟拍|跟随|跟着|环绕|升起|上升|下降|降到|"
    r"手持|固定|俯拍|仰拍|俯视|航拍|FPV|一镜到底|特写|近景|中景|全景|远景|景别|甩镜|变焦|希区柯克"
)
REF_RE = re.compile(r"@(?P<kind>图片|图|视频|音频)\s*(?P<num>\d+)")
REF_DECL_RE = re.compile(
    r"@(?P<kind>图片|图|视频|音频)\s*(?P<num>\d+)\s*(?:[（(「][^）)」\n]{0,20}[）)」])?\s*"
    r"(?:[:：]|只照|只参考|只管|只提供|只取|参考|是|作为|提供|定义|对应|管)"
)
REF_USE_RE = re.compile(r"(?:使用|用)\s*@(?P<kind>图片|图|视频|音频)\s*(?P<num>\d+)")
REF_RANGE_RE = re.compile(r"@(?P<kind>图片|图|视频|音频)\s*(?P<start>\d+)\s*(?:至|到|—|–|-|~)\s*@?(?:图片|图|视频|音频)?\s*(?P<end>\d+)")
REF_LIMITS = {"图": 30, "视频": 10, "音频": 10}
REF_TOTAL_LIMIT = 50
PLATFORM_CHAR_LIMITS = {"pippit": 5000}
KANA_RE = re.compile(r"[\u3040-\u30ff]")
SMALL_KANA = set("ゃゅょぁぃぅぇぉャュョァィゥェォ")
KANJI_RE = re.compile(r"[\u4e00-\u9fff]")
MORA_PER_SECOND = 5.5
LINE_PAUSE_SECONDS = 1.0
MAX_LINE_MORA = 20
SECONDS_PER_BEAT = 1.5
ONE_TAKE_RE = re.compile(r"一镜到底|连续长镜头|同一个连续镜头")
AMBIENT_HEADER_RE = re.compile(r"^[ \t]*环境声[:：]", re.MULTILINE)
AMBIENT_TO_END_RE = re.compile(r"最后一秒|结尾|全片|全程|一直持续|持续到")
WHITE_MODEL_DIMENSION_RE = re.compile(
    r"(?:参考|保留|保持)[^。；\n]{0,100}"
    r"(?:运镜|动作|动线|运动轨迹|角色站位|站位|光影变化|镜头切接|构图|画面节奏)"
)
WHITE_MODEL_MAPPING_RE = re.compile(
    r"(?:模型|人物|角色|主体)[^。；\n]{0,80}(?:对应|替换为|映射为|代表)"
    r"|(?:对应|替换为|映射为|代表)[^。；\n]{0,80}(?:@?图(?:片)?\s*\d+|角色|人物|主体)"
)


@dataclass(frozen=True)
class Issue:
    level: str
    code: str
    message: str


@dataclass(frozen=True)
class TimeRange:
    start: float
    end: float
    offset: int


def _all_ranges(text: str) -> list[TimeRange]:
    ranges: list[TimeRange] = []
    for match in SECOND_RANGE_RE.finditer(text):
        ranges.append(TimeRange(float(match.group("start")), float(match.group("end")), match.start()))
    for match in CLOCK_RANGE_RE.finditer(text):
        start = int(match.group("start_min")) * 60 + float(match.group("start_sec"))
        end = int(match.group("end_min")) * 60 + float(match.group("end_sec"))
        ranges.append(TimeRange(start, end, match.start()))
    return sorted(ranges, key=lambda item: item.offset)


def _time_ranges(text: str) -> list[TimeRange]:
    """Return only the ranges that head a timeline entry.

    正文里顺口提到的时间（“0–13秒是夜里”）和环境声清单里的时间段不算时间轴：
    - 有“镜头N（a–b秒）”时，只认这些镜头标题里的时间段；
    - 否则只认写在行首的时间段，并且时间回到 0 就视为另一份清单（比如环境声），到此为止。
    """
    ranges = _all_ranges(text)
    shot_ranges = [item for item in ranges if SHOT_HEADER_RE.search(text[: item.offset])]
    if len(shot_ranges) >= 2:
        return shot_ranges

    timeline: list[TimeRange] = []
    for item in ranges:
        if not LINE_START_RE.search(text[: item.offset]):
            continue
        if timeline and abs(item.start) <= EPSILON and timeline[-1].end > EPSILON:
            break
        timeline.append(item)
    return timeline


def _segments(text: str) -> list[str]:
    ranges = _time_ranges(text)
    bounds = [item.offset for item in ranges] + [len(text)]
    return [text[start:end] for start, end in zip(bounds, bounds[1:])]


@dataclass(frozen=True)
class Shot:
    number: int
    start: float
    end: float
    body: str

    @property
    def length(self) -> float:
        return self.end - self.start


def _shots(text: str) -> list[Shot]:
    matches = list(SHOT_RE.finditer(text))
    shots: list[Shot] = []
    for index, match in enumerate(matches):
        body_end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[match.end():body_end]
        ambient = AMBIENT_HEADER_RE.search(body)
        if ambient:
            body = body[: ambient.start()]
        shots.append(
            Shot(int(match.group("num")), float(match.group("start")), float(match.group("end")), body)
        )
    return shots


def _estimate_mora(line: str) -> int:
    """粗算日语拍数：假名一拍（小写假名不算），汉字按两拍。"""
    kana = [char for char in KANA_RE.findall(line) if char not in SMALL_KANA]
    return len(kana) + 2 * len(KANJI_RE.findall(line))


def _is_japanese(line: str) -> bool:
    return bool(KANA_RE.search(line))


def _strip_speech(text: str) -> str:
    text = re.sub(r"\{[^{}\n]*\}", "", text)
    text = re.sub(r"「[^」\n]*」", "", text)
    return text


SENTENCE_SPLIT_RE = re.compile(r"[。；;！!？?\n]")
SETUP_SENTENCE_RE = re.compile(
    r"^(?:硬切|切到|接上一镜|承接上一镜|镜头不停)[，,：:]?$"
    r"|^(?:硬切|切到|接上一镜|承接上一镜|镜头不停)?[，,：:]?\s*(?:场景|背景|地点)"
    r"|照@(?:图片|图)\s*\d"
)
NON_BEAT_RE = re.compile(r"照@|机位|镜头|景别|结束时|画面里|画面是|光|特写|近景|中景|全景|远景|声音|闭着嘴|^地点")


def _sentences(body: str) -> list[str]:
    return [item.strip() for item in SENTENCE_SPLIT_RE.split(_strip_speech(body)) if len(item.strip()) >= 2]


def _first_sentence(body: str) -> str:
    for sentence in _sentences(body):
        if not SETUP_SENTENCE_RE.search(sentence):
            return sentence
    return ""


def _structure_issues(shots: list[Shot], text: str) -> list[Issue]:
    """多镜头片的镜头数、镜头时长、运镜在先、节拍密度。少于三个镜头时不查。"""
    if len(shots) < 3:
        return []
    issues: list[Issue] = []
    total = shots[-1].end - shots[0].start
    if total >= 25 and not 5 <= len(shots) <= 9:
        issues.append(Issue("WARN", "shot-count", f"30 秒多镜头一般 5–9 个镜头，现在是 {len(shots)} 个。"))
    long_take = bool(ONE_TAKE_RE.search(text))
    for shot in shots:
        body = shot.body
        upper = 12 if (long_take or re.search(r"长镜头|环绕|跟拍", body)) else 6
        if shot.length < 2 - EPSILON or shot.length > upper + EPSILON:
            issues.append(
                Issue("WARN", "shot-length", f"镜头{shot.number}长 {shot.length:g} 秒，单镜一般 2–6 秒（连续跟随或环绕 7–12 秒）。")
            )
        first = _first_sentence(body)
        if first and not CAMERA_WORDS_RE.search(first):
            issues.append(Issue("WARN", "camera-first", f"镜头{shot.number}的第一句没有写运镜或机位，运镜埋在后面容易被丢。"))
        beats = [sentence for sentence in _sentences(body) if not NON_BEAT_RE.search(sentence)]
        budget = shot.length / SECONDS_PER_BEAT
        if len(beats) > max(3, 2 * budget):
            issues.append(
                Issue(
                    "WARN",
                    "beat-density",
                    f"镜头{shot.number}只有 {shot.length:g} 秒，却写了约 {len(beats)} 句动作；按一秒半一拍放得下约 {budget:.0f} 拍，挪一拍到下一镜或删掉一拍。",
                )
            )
    return issues


HOLD_RE = re.compile(r"停住|停留|定格|停稳|静止|画面停在|停在")
CUT_INSIDE_RE = re.compile(r"(?<!硬)切到|反打|切回|切成")
SPOKEN_ACTION_RE = re.compile(r"说个不停|嘀咕|念叨|喊着|喊道|说着|聊着|搭话|自言自语|小声说|大声说|开口说|回答")
MULTI_CHARACTER_RE = re.compile(r"两人|二人|两个角色|三人|三个角色|几个人|对视|并肩")
STAGING_RE = re.compile(r"轴线|连线|站位|场景布局")


def _craft_issues(shots: list[Shot], text: str) -> list[Issue]:
    """12-07 盲评里最少规则组丢分的地方：结尾停留、镜头内切镜、凭空加台词、左右站位。"""
    if len(shots) < 3:
        return []
    issues: list[Issue] = []
    last = shots[-1]
    if last.length < 3 - EPSILON or not HOLD_RE.search(last.body):
        issues.append(
            Issue("WARN", "ending-hold", f"最后一个镜头（{last.length:g} 秒）要至少 3 秒，并写清停在什么画面（“停住”“画面停留在……”）。")
        )
    for shot in shots:
        sentences = _sentences(shot.body)
        first = _first_sentence(shot.body)
        rest = [sentence for sentence in sentences if sentence != first and not SETUP_SENTENCE_RE.search(sentence)]
        if any(CUT_INSIDE_RE.search(sentence) for sentence in rest):
            issues.append(Issue("WARN", "cut-inside-shot", f"镜头{shot.number}里又写了切镜或反打；一个镜头一个机位，换机位就另起一个镜头。"))
        if not DIALOGUE_RE.search(shot.body):
            spoken = SPOKEN_ACTION_RE.search(_strip_speech(shot.body))
            if spoken:
                issues.append(
                    Issue("WARN", "unscripted-speech", f"镜头{shot.number}没有台词，却写了“{spoken.group(0)}”，模型会凭空编一句话；改成动作或视线。")
                )
    if MULTI_CHARACTER_RE.search(text) and not STAGING_RE.search(text):
        issues.append(Issue("WARN", "staging-sides", "多人的片子没写站位和轴线；加一行“场景布局：”写死谁在左、谁在右，镜头在两人连线的哪一侧。"))
    return issues


def _one_take_issues(text: str, ranges: list[TimeRange], shots: list[Shot]) -> list[Issue]:
    if shots or not ONE_TAKE_RE.search(text) or len(ranges) < 2:
        return []
    issues: list[Issue] = []
    for item in ranges[1:]:
        head = text[item.offset : item.offset + 40]
        if "镜头不停" not in head:
            issues.append(Issue("WARN", "one-take-continue", f"一镜到底的第 {item.start:g} 秒这一段开头没写“镜头不停，继续……”，段落交界容易被切开。"))
    return issues


def _dialogue_issues(text: str, shots: list[Shot]) -> list[Issue]:
    issues: list[Issue] = []
    if CORNER_DIALOGUE_RE.search(text):
        issues.append(Issue("WARN", "dialogue-braces", "台词放在 {} 里，「」容易被当成字幕。"))
    lines = re.findall(r"\{([^{}\n]+)\}", text)
    seen: set[str] = set()
    for line in lines:
        key = line.strip()
        if key in seen:
            issues.append(Issue("WARN", "dialogue-repeated", f"同一句台词写了不止一次：{key[:16]}"))
        seen.add(key)
        if re.search(r"[0-9０-９]", line):
            issues.append(Issue("WARN", "dialogue-digits", f"台词里有数字，读法容易出错，改写成假名或汉字：{key[:16]}"))
        if _is_japanese(line) and _estimate_mora(line) > MAX_LINE_MORA:
            issues.append(Issue("WARN", "dialogue-line-long", f"这句约 {_estimate_mora(line)} 拍，超过 {MAX_LINE_MORA} 拍的句子拆进两个镜头：{key[:16]}"))
    for shot in shots:
        spoken = [line for line in re.findall(r"\{([^{}\n]+)\}", shot.body) if _is_japanese(line)]
        if not spoken:
            continue
        need = sum(_estimate_mora(line) / MORA_PER_SECOND + LINE_PAUSE_SECONDS for line in spoken)
        if need > shot.length + EPSILON:
            issues.append(
                Issue("WARN", "dialogue-too-long-for-shot", f"镜头{shot.number}的台词约需 {need:.1f} 秒，镜头只有 {shot.length:g} 秒。")
            )
    return issues


def _ambient_issues(text: str, duration: float | None) -> list[Issue]:
    header = AMBIENT_HEADER_RE.search(text)
    if not header or duration is None:
        return []
    section = text[header.end():]
    if AMBIENT_TO_END_RE.search(section):
        return []
    ends = [float(m.group("end")) for m in SECOND_RANGE_RE.finditer(section)]
    if ends and max(ends) < duration - EPSILON:
        return [Issue("WARN", "ambient-to-end", f"环境声只写到第 {max(ends):g} 秒，写到最后一秒，否则后半段可能没声音。")]
    return []


def _reference_issues(text: str, cli: bool) -> list[Issue]:
    issues: list[Issue] = []
    used: dict[str, set[int]] = {"图": set(), "视频": set(), "音频": set()}
    for match in REF_RE.finditer(text):
        kind = "图" if match.group("kind") in ("图", "图片") else match.group("kind")
        used[kind].add(int(match.group("num")))
    if cli and any(used.values()):
        issues.append(Issue("ERROR", "cli-plain-reference", "走 CLI 提交时纯文字的 @图片N 不绑定素材，换成 {{res:素材id}}。"))
    total = 0
    for kind, numbers in used.items():
        if not numbers:
            continue
        top = max(numbers)
        total += top
        if top > REF_LIMITS[kind]:
            issues.append(Issue("ERROR", "reference-limit", f"@{kind}最多 {REF_LIMITS[kind]} 份，这里用到了 {top}。"))
        missing = sorted(set(range(1, top + 1)) - numbers)
        if missing:
            issues.append(Issue("WARN", "reference-numbering", f"@{kind}编号不连续，缺 {'、'.join(map(str, missing))}；编号要和上传顺序一致。"))
    if total > REF_TOTAL_LIMIT:
        issues.append(Issue("ERROR", "reference-limit", f"素材一共最多 {REF_TOTAL_LIMIT} 份，这里是 {total}。"))
    declared: dict[str, set[int]] = {"图": set(), "视频": set(), "音频": set()}
    for match in list(REF_DECL_RE.finditer(text)) + list(REF_USE_RE.finditer(text)):
        kind = "图" if match.group("kind") in ("图", "图片") else match.group("kind")
        declared[kind].add(int(match.group("num")))
    for match in REF_RANGE_RE.finditer(text):
        kind = "图" if match.group("kind") in ("图", "图片") else match.group("kind")
        declared[kind].update(range(int(match.group("start")), int(match.group("end")) + 1))
    if any(declared.values()):
        for kind, numbers in used.items():
            undeclared = sorted(numbers - declared[kind])
            if undeclared:
                issues.append(Issue("WARN", "reference-undeclared", f"@{kind}{'、'.join(map(str, undeclared))} 没有说明它管哪一部分（写“@图片N：只照……”）。"))
    return issues


def _music_sentence_issues(text: str) -> list[Issue]:
    matches = list(MUSIC_EXCLUSION_RE.finditer(text))
    if not matches:
        return []
    issues: list[Issue] = []
    if len(matches) > 1:
        issues.append(Issue("WARN", "music-sentence-repeat", "音乐排除句只写一次，写三遍没有比一遍好。"))
    first_line = next((line for line in text.splitlines() if line.strip()), "")
    if not MUSIC_EXCLUSION_RE.search(first_line):
        issues.append(Issue("WARN", "music-sentence-position", "音乐排除句放在第一行。"))
    return issues


def _timestamp_issues(ranges: list[TimeRange], duration: float | None) -> list[Issue]:
    if not ranges:
        return []

    issues: list[Issue] = []
    if abs(ranges[0].start) > EPSILON:
        issues.append(Issue("ERROR", "timestamp-start", "时间轴必须从 0 秒开始。"))

    for previous, current in zip(ranges, ranges[1:]):
        if current.start > previous.end + EPSILON:
            issues.append(Issue("ERROR", "timestamp-gap", "相邻时间段之间存在空隙。"))
        elif current.start < previous.end - EPSILON:
            issues.append(Issue("ERROR", "timestamp-overlap", "相邻时间段发生重叠。"))

    if duration is not None and abs(ranges[-1].end - duration) > EPSILON:
        issues.append(
            Issue("ERROR", "timestamp-end", f"最后时间戳应在 {duration:g} 秒结束。")
        )
    return issues


def validate_prompt(
    text: str,
    duration: float | None = None,
    mode: str = "auto",
    cli: bool = False,
    platform: str | None = None,
) -> list[Issue]:
    """Return deterministic prompt issues in document order."""
    issues: list[Issue] = []

    if any(pattern.search(text) for pattern in UI_PARAMETER_PATTERNS):
        issues.append(
            Issue("ERROR", "ui-parameter", "时长、画幅比例和分辨率应在即梦界面设置。")
        )
    if TIME_TITLE_RE.search(text):
        issues.append(Issue("ERROR", "time-title", "时间后只写冒号，不添加【小标题】。"))

    ranges = _time_ranges(text)
    shots = _shots(text)
    issues.extend(_timestamp_issues(ranges, duration))

    limit = PLATFORM_CHAR_LIMITS.get((platform or "").lower())
    if limit is not None and len(text) > limit:
        issues.append(Issue("ERROR", "prompt-length", f"{platform} 的提示词上限 {limit} 字，现在 {len(text)} 字。"))
    if SECTION_LABEL_RE.search(text):
        issues.append(Issue("WARN", "section-label", "段落标签写成纯文字“画风：”，【】在官方符号里表示字幕，可能被画成字。"))
    issues.extend(_reference_issues(text, cli))
    issues.extend(_structure_issues(shots, text))
    issues.extend(_craft_issues(shots, text))
    issues.extend(_one_take_issues(text, ranges, shots))
    issues.extend(_dialogue_issues(text, shots))
    issues.extend(_ambient_issues(text, duration))
    issues.extend(_music_sentence_issues(text))

    audio_refs = set(AUDIO_REFERENCE_RE.findall(text))
    if len(audio_refs) > 2:
        issues.append(
            Issue(
                "WARN",
                "voice-reference-count",
                f"一条绑了 {len(audio_refs)} 条声音参考，超过两条时音色容易串到别的角色身上；每个说话的角色一条，说话的镜头一人一镜，逐句点名声音。",
            )
        )

    for segment in _segments(text):
        if DIALOGUE_RE.search(segment) and not VOICE_BINDING_RE.search(segment):
            issues.append(
                Issue(
                    "WARN",
                    "dialogue-voice-binding",
                    f"这一段的台词没有点名声音参考：{segment[:24]}……",
                )
            )

    for word, message in RISKY_WORDS.items():
        if word in text:
            issues.append(Issue("WARN", "risky-word", message))

    negative_phrases = sorted(set(NEGATIVE_PHRASE_RE.findall(MUSIC_EXCLUSION_RE.sub("", text))))
    if negative_phrases:
        issues.append(
            Issue(
                "WARN",
                "negative-phrasing",
                f"改写成正面描述，写画面里有什么：{'、'.join(negative_phrases)}。",
            )
        )

    is_white_model = mode == "white-model" or "白模" in text
    if is_white_model and not WHITE_MODEL_DIMENSION_RE.search(text):
        issues.append(
            Issue(
                "ERROR",
                "white-model-reference",
                "白模提示词必须明确要参考的运镜、动作、动线、站位或其他动态维度。",
            )
        )

    has_character_replacement = bool(re.search(r"白模[^。；\n]{0,80}(?:人物|角色|主体)", text))
    if is_white_model and has_character_replacement and not WHITE_MODEL_MAPPING_RE.search(text):
        issues.append(
            Issue(
                "ERROR",
                "white-model-mapping",
                "替换白模人物时必须写明模型与角色或参考图的对应关系。",
            )
        )

    return issues


def _read_prompt(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8-sig")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="校验 Seedance 2.5 视频提示词")
    parser.add_argument("prompt", help="UTF-8 提示词文件；使用 - 从标准输入读取")
    parser.add_argument("--duration", type=float, help="即梦界面设置的目标时长（秒）")
    parser.add_argument(
        "--mode",
        choices=("auto", "standard", "white-model", "edit", "extend", "long"),
        default="auto",
    )
    parser.add_argument("--cli", action="store_true", help="提示词要走即梦/Dreamina CLI 提交")
    parser.add_argument("--platform", help="提交平台，例如 pippit（检查字数上限）")
    parser.add_argument("--json", action="store_true", help="以 JSON 输出检查结果")
    args = parser.parse_args(argv)

    issues = validate_prompt(
        _read_prompt(args.prompt),
        duration=args.duration,
        mode=args.mode,
        cli=args.cli,
        platform=args.platform,
    )
    if args.json:
        print(json.dumps([asdict(issue) for issue in issues], ensure_ascii=False, indent=2))
    elif issues:
        for issue in issues:
            print(f"[{issue.level}] {issue.code}: {issue.message}")
    else:
        print("PASS")

    return 1 if any(issue.level == "ERROR" for issue in issues) else 0


if __name__ == "__main__":
    raise SystemExit(main())
