# 通用视频剪辑参考（General Edit）

本文件保留自原版通用多机位／口播剪辑流程，仅在用户要求**非 B站宣传片**的常规剪辑（talking head、访谈、教程、旅行、混剪等）时按需读取。B站商品、漫展、一番赏／魔力赏宣传视频请直接使用主入口 [SKILL.md](../SKILL.md)。

所有工程路径契约、临时目录（`<edit>/tmp`）、硬规则（字幕最后烧录、逐段提取再拼接、30ms 淡入淡出、词级时间戳缓存等）及 B站投稿闸门仍以主入口 [SKILL.md](../SKILL.md) 为准。

## 核心流程

1. **清点素材**：`ffprobe` 检查每个源视频；运行 `transcribe_batch.py` 批量转录；运行 `pack_transcripts.py` 生成 `<edit>/takes_packed.md`；在关键点抽看 1–2 张 `timeline_view.py` 胶片图。
2. **预扫问题**：通读 `takes_packed.md`，列出明显的口误、重复或需规避的表述。
3. **对话确认需求**：结合素材特征向用户确认内容类型、目标时长／画幅、视觉风格、节奏、必留／必删片段、调色、字幕、配音与动画需求。
4. **提出策略并等待确认**：用 4–8 句话概括结构、素材取舍、剪辑方向、动画、调色、字幕、配音及预计时长；**未获确认前不执行剪辑**。
5. **执行**：生成 `<edit>/edl.json`；在模糊处用 `timeline_view.py` 复查；按需制作动画叠加层与 `tts.py` 配音；逐段调色后用 `render.py` 合成。
6. **预览与自检**：`render.py --preview`；在每个剪辑边界（±1.5s）用 `timeline_view.py` 检查跳变、爆音、字幕遮挡与叠加对齐；抽查首尾 2s 及中段；用 `ffmpeg -i out.mp4 -af ebur128=peak=true -f null -` 测量整体响度与真峰值（最多 3 轮自检）。
7. **迭代与持久化**：根据反馈调整 EDL 重渲染（不重跑未变动源的转写），确认后导出正式版并追加记录到 `<edit>/project.md`。

## 剪辑手艺（Cut Craft）

- **音频优先**：候选剪辑点来自词边界与静音间隙。
- **保留高潮**：笑声、梗点、强调句后留出反应时间。
- **说话人切换留气口**：常见 400–600ms，快节奏更紧，叙事更松。
- **静音阈值**：≥400ms 最干净；150–400ms 需配合画面复查；<150ms 易切在短语中间。
- **剪辑边距（Padding）**：工作窗口 30–200ms（常用起前 50ms、止后 80ms）。
- **音画联动**：不得脱离画面单独决定音频切点。

## `takes_packed.md` 格式

```markdown
## C0103  (duration: 43.0s, 8 phrases)
  [002.52-005.36] S0 Ninety percent of what a web agent does is completely wasted.
  [006.08-006.74] S0 We fixed this.
```

按 ≥0.5s 静音或说话人切换分行，用约 1/10 的 token 保留词边界精度。

## 多机位选材 Brief（Editor Brief）

- 常见结构模板：
  - 产品发布／演示：HOOK → PROBLEM → SOLUTION → BENEFIT → EXAMPLE → CTA
  - 教程：INTRO → SETUP → STEPS → GOTCHAS → RECAP
  - 访谈：(QUESTION → ANSWER → FOLLOWUP) 循环
  - 旅行／活动：ARRIVAL → HIGHLIGHTS → QUIET MOMENTS → DEPARTURE
  - 纪录片：THESIS → EVIDENCE → COUNTERPOINT → CONCLUSION
- 输出 JSON 数组：`[{"source": "C0103", "start": 2.42, "end": 6.85, "beat": "HOOK", "quote": "...", "reason": "..."}]`，起止时间必须落在词边界并留 30–200ms 边距。

## 调色（Color Grade）

使用 `<skill_root>/helpers/grade.py`，逐段在提取阶段应用（避免二次重编码）。内置预设示例：
- `warm_cinematic`：柔和青橙分离、轻度去饱和。
- `neutral_punch`：轻微对比度与 S 曲线校正。
- `none`：原样拷贝（默认）。
支持 `--filter '<raw ffmpeg>'` 自定义滤镜链。

## 通用字幕（Subtitles）

- **`bold-overlay`**（快节奏短视频，默认 `render.py` 样式）：约 2 词分块、全大写、Helvetica 18 Bold、白色描边、`MarginV=35`。
- **`natural-sentence`**（叙事／纪录／教学）：4–7 词分块、正常大小写、`MarginV=60–80`。
- 硬规则：字幕始终在滤镜链**最后**烧录，时间戳必须使用输出时间轴偏移量。

## 动画叠加层（Animations）

按槽位隔离在 `<edit>/animations/slot_<id>/`（支持同步子代理环境可并行，否则当前代理串行）。可选工具：
- **HyperFrames**（HTML/CSS/GSAP，Node.js 22+）
- **Remotion**（React/CSS）
- **Manim**（见 [Manim 子 skill](../skills/manim-video/SKILL.md)）
- **PIL + PNG 序列 + ffmpeg**（轻量卡片／计数器／打字机）

经验原则：解释性卡片 5–7s、复杂图表 8–14s、节奏点缀 0.5–2s、尾帧至少停留 1s；动画揭示使用 `ease_out_cubic` / `ease_in_out_cubic`（不影响静图匀速滚动规则）；Web 字体必须显式断言加载成功。

## 通用音乐与音效

- 音效克制且绑定可见动作，测量 attack 并提前对齐接触帧。
- 人声段对背景音乐压低约 12–15 dB；结尾前淡出。
- 最终母带两遍 loudnorm 至 `-14 LUFS`、真峰值 ≤ `-1 dBTP`（注意：B站宣传片不使用此规范，而使用 `-13 / -27 LUFS` 分轨固定混音）。

## EDL 格式与转场

```json
{
  "version": 1,
  "sources": {"C0103": "/abs/path/C0103.MP4"},
  "ranges": [
    {
      "source": "C0103",
      "start": 2.42,
      "end": 6.85,
      "beat": "HOOK",
      "quote": "...",
      "reason": "...",
      "transition": {"type": "fade", "duration": 0.4}
    }
  ],
  "grade": "warm_cinematic",
  "overlays": [
    {"file": "<edit>/animations/slot_1/render.mp4", "start_in_output": 0.0, "duration": 5.0}
  ],
  "subtitles": "<edit>/master.srt",
  "total_duration_s": 87.4
}
```

- 同机位口播默认硬切；不同来源类型（如 B-roll 或静图与动态视频之间）使用 `fade` 等转场。
- 随片段移动音轨的普通剪辑，`build_master_srt` 的 `transition_handles` 必须与拼接器的 `--keep-duration` / `--no-keep-duration` 保持一致。

## 会话记忆 `project.md`

每次会话追加到 `<edit>/project.md`，包含：`Strategy`、`Decisions`、`Reasoning log`、`Outstanding`。

## 常见反模式

- 预先计算复杂的分层编码标签，而不是在决策时直接读转录。
- 使用 SRT 短语级转录或本地 CPU Whisper 替代词级 JSON。
- 先烧字幕再叠动画、单 pass 大滤镜图二次编码。
- 未经策略确认就开剪，或对未改动的源重复转写。
- 未验证 Web 字体加载、硬切不同来源素材、给每个转场乱加音效。
