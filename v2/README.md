# AI 生图 / 生视频提示词 Skill 包（v2）

调研日期：2026-10-28。覆盖 **GPT Image 2 / 2.5（Flare、Sunburst）** 和 **Seedance 2.5（4–30 秒，重点 30 秒）**。v2 按你的创作方向定制：说日语的成年男性兽人角色、文戏和对白、性格语气神态、战斗、运镜和特写，并整合了你本地档案里的角色和踩坑记录。资料以火山方舟官方提示词指南、官方 sd25-pe skill 和 OpenAI 官方指南为准，社区经验为辅；没有被官方证实的说法，在各文件里标成〔单一来源〕或〔推论〕。

## 包含什么

| 路径 | 作用 |
|---|---|
| `seedance-video-prompt/` | 把想法、脚本、分镜或素材写成 Seedance 2.5 视频提示词，附素材清单、平台设置和台词草稿 |
| `references/creator-profile.md`（未公开） | 个人创作档案（系列默认值、角色速查、写法习惯、踩坑规则）。为保护隐私没有放进公开仓库；本地使用时放进两个技能各自的 `references/` |
| `seedance-video-prompt/references/edit-extend-troubleshoot.md` | 编辑、延长、首尾帧和关键帧、平台参数、翻车排查（12-07 精简时从 SKILL.md 挪出，未经对照测试） |
| `gpt-image-prompt/` | 把想法或参考图需求写成 GPT Image 提示词，附参数建议和下一轮修改指令 |
| `gpt-image-prompt/references/kemono-character-sheets.md` | 兽人设定图（正面全身 + 背面全身 + 头部特写）、表情表、给 Seedance 用的单视图参考和空镜、日文排版 |
| `gpt-image-prompt/references/image-aesthetics.md` | 兽人角色图的口味和写法，从 688 张打分归纳；逐轮记录在 `docs/aesthetics-test-log.md`，技能不读 |
| `kemono-short-film-craft/` | 帮用户把兽人短片的点子想出来、做出来：接点子和给点子、故事、选角、场景、导演、出样片和改片、发布。《一枚铜币》等成片只作参考案例 |
| `资源与社区推荐.md` | GitHub 仓库、社区、书和工具的推荐清单，以及要避开的来源 |

`creator-profile.md` 在本地两个技能里各放一份，内容相同，更新时两份一起改。

## 安装

- **Claude 网页版 / 桌面版**：把 `v2/seedance-video-prompt/`、`v2/gpt-image-prompt/` 和 `v2/kemono-short-film-craft/` 分别压缩成 zip（或 .skill）后，在技能（Skills）设置里上传。
- **Claude Code**：把这两个文件夹复制到 `~/.claude/skills/`（所有项目都能用），或某个项目的 `.claude/skills/`。
- **其他支持 Agent Skills 的工具**：放进该工具的 skills 目录。

装好后直接说需求，例如“给凯尔和杰拉德写一条 30 秒的夜谈”“出一张瓦胡德的设定图”。

---

## 检查脚本

机械规则（时间轴、界面参数、段落标签、否定词、镜头数和时长、节拍密度、镜头内切镜、结尾停留、无台词处的说话动作、多人站位和轴线、台词格式和拍数、素材编号和上限、参考图宽高比、GPT Image 默认参数）写在脚本里，不在技能文字里重复：

- `seedance-video-prompt/scripts/validate_prompt.py`：视频提示词
- `seedance-video-prompt/scripts/check_refs.py`：参考图
- `gpt-image-prompt/scripts/image_defaults.py`：GPT Image API 请求

测试在仓库根目录：`python -m pytest`。

## 主要来源

官方：
- 火山方舟 Seedance 2.5 提示词指南：https://ark.volcengine.com/region:cn-beijing/docs/seedance-2-5-prompt-guide
- 火山方舟 Seedance 2.5 教程（API）：https://ark.volcengine.com/region:cn-beijing/docs/seedance-2-5
- 官方 sd25-pe skill 0.1.1：https://arkdocs.tos-cn-beijing.volces.com/skills/artifacts/video-generation/sd25-pe/0.1.1/sd25-pe-0.1.1.zip
- 小云雀 Seedance 2.5 官方手册：https://www.xiaoyunque.com/tutorials/seedance-2-5
- OpenAI 图像提示词指南（含 GPT Image 2.5）：https://developers.openai.com/api/docs/guides/image-prompting

社区和其他资料：见 `资源与社区推荐.md`，以及 `gpt-image-prompt/references/sources.md`。
