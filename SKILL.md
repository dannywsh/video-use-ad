---
name: video-use
description: >
  专注制作 B站 ACG 商品、漫展／活动与一番赏／魔力赏宣传视频（也兼容按需读取通用多机位剪辑参考）。
  流程涵盖：biliup 采集商品／票务详情与官方图片补抓、静图分拣与长图切窗、相关官方 OP/ED/Trailer 穿插、
  Fish Audio 声音克隆或 ElevenLabs 配音、Paraformer／Scribe 词级对齐、中文单行字幕、-13/-27 LUFS 固定混音、
  1 个 B站标题、16:9 与 4:3 封面，以及 B站唯一投稿闸门。
  商品文案检查实时 itemId 促销并在评论商品链接前放置已核实优惠；成片时长只从用户提示词读取，不设默认时长。
  触发词：宣传广告视频, 商品宣传, ACG 宣传, 产品宣传片, 漫展宣传, 魔力赏视频, 一番赏视频, B站视频, 活动标题, 剪辑。
---

# Video Use（B站视频版）

## 核心原则与模式选择

### 核心原则

1. **音频优先，画面跟随**：B站宣传视频以最终整段口播的词级时间为基准，镜头时长和字幕都对齐真实音频；普通剪辑同样从词边界与静音间隙找切点。
2. **先确认，再执行**：文案、分拣表与素材搭配未经用户确认，不动剪辑与渲染。
3. **不靠猜，用事实说话**：商品／活动事实以 `biliup goods search`（或赏类 `lottery_goods.py`）返回的 JSON 为准；静图必须打开原图与总览看图分拣；动态视频必须逐段抽帧验证。
4. **交付前必须自检**：不把未通过 `ffprobe`、完整解码、抽帧与挑刺审片的产物交给用户。
5. **按模式严格执行规则**：B站宣传视频全部规范均为生产标准（非口味偏好）；通用多机位剪辑仅遵守全局硬规则，其他品味参数可自由发挥。

### 模式选择

会话开始先选定一种模式，不得混用配方：

- **B站宣传视频（主力模式）**：触发词包括 宣传广告视频、广告视频、云逛视频、ACG 宣传、商品宣传视频、产品宣传片、漫展宣传、一番赏／魔力赏视频。执行本文全部规范，并**仅读取适用的一份题材参考**：
  - 普通商品／手办、数码及功能型商品：[product.md](references/product.md)
  - 漫展、游戏展、展览、音乐会：[convention.md](references/convention.md)（含票务详情、补图档位、活动标题与主视觉复用审核）
  - 一番赏／魔力赏（1080×1920 竖屏商品卡）：[lottery.md](references/lottery.md)
  > 普通商品附带抽奖促销不因此改为一番赏／魔力赏题材；不能仅凭 `mall` / `ticket` 判断题材，不明确且影响制作时先向用户确认。成片时长**只从用户提示词读取**，缺失时追问，不默认任何时长。
- **通用多机位／口播剪辑（按需）**：现有实拍素材（talking head、访谈、教程、旅行、混剪）请读取 [general-edit.md](references/general-edit.md)，并继续遵守本文全局硬规则、工程路径契约、临时目录与 B站唯一投稿闸门。

封面和 Manim 制作时才分别读取 [封面子 skill](skills/bili-cover/SKILL.md) 与 [Manim 子 skill](skills/manim-video/SKILL.md)；所有辅助脚本统一从 `<skill_root>` 解析，已读且未变化的内容在本会话复用。

---

## 全局硬规则

以下 21 条为生产正确性铁律，不可妥协：

1. **字幕最后烧录**：字幕必须位于滤镜链最末尾、所有画面与叠加层之上，否则会被静默遮挡。
2. **逐段提取再拼接**：硬切拼接用无损 `-c copy`；视觉转场用 `<skill_root>/helpers/transitions.py` 处理**已提取**的 1080p 片段，禁止把原始素材塞进单条大滤镜图里与叠加层一起二次编码。
3. **剪辑点 30ms 音频淡入淡出**：硬切边界加 `afade=t=in:st=0:d=0.03,afade=t=out:st={dur-0.03}:d=0.03` 防止爆音；`xfade` 转场使用等长 `acrossfade`。
4. **叠加层对齐窗口起点**：使用 `setpts=PTS-STARTPTS+T/TB` 把叠加层第 0 帧移到窗口起点，否则会播到动画中段。
5. **输出时间轴字幕**：随片段移动音轨的普通剪辑，`output_time = word.start - segment_start + segment_offset`，并与拼接器的转场策略（默认 `--keep-duration`）一致；固定整段 TTS 口播的字幕**锁定最终口播音频**，禁止因视觉转场重叠而提前时间戳。
6. **禁止切在字／词中间**：剪辑边界必须吸附到词级转写边界。
7. **剪辑点留边距**：普通剪辑在 30–200ms 窗口内留边，吸收 50–100ms 的 ASR 时间漂移。
8. **仅用词级逐字 ASR**：禁止 SRT／短语级模式（丢失亚秒级停顿信息），禁止抹掉语气词的归一化输出。
9. **按源缓存转写**：源文件未变化时不得重复转写。
10. **动画槽位隔离**：支持同步本地子代理时并行启动，否则在当前代理串行执行；每个槽位独立落在 `<edit>/animations/slot_<id>/`。
11. **先确认再执行**：策略／文案／分拣表未获用户确认前，不得触碰剪辑与渲染。
12. **全部生成物写入 `<edit>/`**：包括工程源码、配置、清单、锁文件、本地依赖、脚本、槽位目录、中间媒体、下载媒体、缓存、报告、预览与最终交付物；禁止写到技能安装目录、当前工作目录或素材目录根部。
13. **TTS 字幕逐字对齐最终音频**：必须在最终 TTS 音频生成后才制作字幕；每个 spoken word（含品牌名、限定词及用户预期的口语词）必须按原顺序出现在字幕中，只能在自然语义边界断行，禁止概括、改写或遗漏；时间戳只能来自该最终音频的词级转写或强制对齐，禁止手估。
14. **外部视频素材必须有实际画面价值**：每段穿插片段在可用时长内必须可见相关角色、世界观、玩法、商品使用或支撑文案的主体；禁止用平台 Logo、发行商卡、评级屏、预售／日期卡、纯字卡、黑帧或泛相关素材充数。剪辑前抽查入出点与中段，不相关必须剔除或裁剪。
15. **B站视频只能真实投稿一次**：一次任务只允许触发一次上传／投稿；超时、网络错误、返回不明确、投稿后抽查发现问题或任何其他原因，都不得再次上传同一视频或换方式补投。`show`、列表查询、`ffprobe`、抽帧、预览等只读核验不算投稿。
16. **所有投稿校验必须在投稿前完成**：最终视频、字幕、音频、画面、标题、简介、标签、分区、16:9 与 4:3 两张封面及（如有）商品身份／挂载参数，必须在真实投稿前一次性校验并锁定；任何失败、缺失或不确定都必须保持投稿未执行。
17. **投稿命令启动后不得因结果不确定而重试**：只用 `biliup list` / `biliup show <BV/AV>` 等只读命令核实；无法确认时按唯一投稿机会已消耗处理，停止上传并上报用户。投稿后抽查仅用于记录结果或决定允许的后置动作，不能触发第二次投稿。
18. **长时渲染不得使用一次性阻塞调用**：预计超过单次工具等待上限的 `ffmpeg`、`stable_motion.py`、`transitions.py`、字幕烧录或混音任务，必须在可持续 PTY／后台会话中启动，保存会话 ID 并分段轮询直到自然结束；不得因单次等待到期就误判渲染失败。
19. **渲染产物必须原子完成**：长任务先写入唯一临时文件／目录，仅当退出码为 0、`ffprobe` 可读、完整解码到 EOF 且时长／分辨率符合预期时，才改名为正式产物；中断、超时、`moov atom not found`、解码错误或大小异常时丢弃临时产物并从同一输入重渲染。
20. **禁止因渲染耗时降级画面实现**：渲染慢、等待到期、单段失败或会话中断时，禁止改用会裁切主体的 `scale=increase+crop`、强制填充、静态截图、缩短镜头、跳过转场或其他改变已确认画面策略的替代方案。
21. **商品主体完整性是阻塞检查**：完整商品镜头必须保留全貌（头、脸、脚、底座及关键配件不得被裁掉）；仅明确的细节镜头允许中心放大横扫，且须确保目标细节在扫镜中清晰可见。每段商品镜头至少抽查首帧、中帧、尾帧，发现主体或目标细节丢失必须修复后才能继续。

---

## 环境、目录与运行约束

### 目录结构与工程文件路径契约

`<skill_root>` 为包含本 `SKILL.md` 与 `helpers/` 的主技能根目录绝对路径；`<videos_dir>` 为用户素材所在目录绝对路径；`<edit>` 永远等于 `<videos_dir>/edit`。会话开始先解析这两个绝对路径并创建 `<edit>`，后续所有新建路径都从 `<edit>` 派生。素材目录根部的原始视频、图片、音频和用户已有文件只读。

```text
<videos_dir>/
├── <原始素材，只读>
└── edit/
    ├── project.md               # 会话记忆（每轮追加）
    ├── product_info.json        # biliup_goods.py 获取的商品／票务事实 JSON
    ├── ticket_assets/           # biliup_ticket_images.py 补抓的官方票务图片与 ticket_images.json
    ├── stills_inventory.md      # 静图分拣表（上镜／只取信息／弃用）与活动主视觉复用审核
    ├── transcripts/<name>.json  # 缓存的词级转写 JSON
    ├── animations/slot_<id>/    # 动画槽位隔离工程、渲染与说明
    ├── clips_visual/            # 各镜头渲染视频与转场产物
    ├── voiceover/               # TTS 音频（tts.py 输出）
    ├── master.srt               # 输出时间轴字幕
    ├── subtitles_lines.txt      # LLM 语义断行稿（推荐）
    ├── downloads/               # yt-dlp / bilibili_src 下载素材
    ├── verify/                  # 总览图、裁图、水印抽帧、边界与自检截图
    ├── submission_preflight.md  # 投稿前检查清单、锁定参数和文件 SHA-256
    ├── cover.jpg                # 16:9 B站封面（skills/bili-cover）
    ├── cover-4x3.jpg            # 4:3 B站封面（从 cover.jpg 连续 crop_center_x 裁出）
    ├── tmp/                     # 临时目录
    ├── preview.mp4
    └── final.mp4                # 最终成片
```

- **工程文件红线**：「工程文件」包括 HyperFrames/Remotion/Manim/PIL 源代码、HTML/CSS/JS/TS/py 文件、`package.json`、锁文件、配置文件、虚拟环境、`node_modules`、临时文件、渲染脚本和调试日志。按动画槽位放在 `<edit>/animations/slot_<id>/`，其他中间产物放在 `<edit>/` 对应子目录。
- **绝对路径与工作目录**：所有命令使用绝对输入／输出路径；需要切换工作目录时只能切到 `<edit>` 或其子目录。禁止裸的 `-o out.mp4`、`--output result.json` 等相对输出路径。交付前确认 `<videos_dir>` 根部没有本次误写的工程文件；若有，先移回 `<edit>` 并修正引用后再继续渲染。

### 临时目录（双平台）

开始制作时在 `<edit>` 下创建 `tmp/`，并在每个制作进程（重开会话或派发动画子代理时继续传递）启动前设置 `TMPDIR`、`TMP`、`TEMP`，确保 Python 等工具的自动清理临时文件都落在该目录。

macOS / Linux（`<edit>` 替换为实际绝对路径）：

```bash
mkdir -p "<edit>/tmp"
export TMPDIR="<edit>/tmp"
export TMP="<edit>/tmp"
export TEMP="<edit>/tmp"
```

Windows PowerShell：

```powershell
New-Item -ItemType Directory -Force "<edit>/tmp" | Out-Null
$env:TMPDIR = "<edit>/tmp"
$env:TMP = "<edit>/tmp"
$env:TEMP = "<edit>/tmp"
```

### 环境与凭证检查

本文 `python` 表示已安装技能依赖的解释器；复用用户现有 Python／虚拟环境，不要求安装 `uv`；使用 `python3`、`py` 或解释器绝对路径时替换前缀即可（Windows PowerShell 中带引号的解释器路径须用 `&` 调用）。赏类示例用单行命令；其他示例中的 `\` 为 Bash 续行符，Windows 执行时合为单行。首次安装见 [install.md](install.md)，冷启动仅需核验：

- **凭证发现（询问用户前必查）**：密钥存放在技能安装目录之外（`npx skills update` 会删重建技能目录）。标准位置：`~/.config/video-use/.env`（Windows：`%USERPROFILE%\.config\video-use\.env`；支持 `$XDG_CONFIG_HOME/video-use/.env` 或 `$VIDEO_USE_ENV`）。用 `python "<skill_root>/helpers/env_file.py" --user-path` 打印本机路径；查找顺序与 `env_file.py` 一致：**用户配置 `.env` → 残留 `<skill_root>/.env` → `<cwd>/.env` → 进程环境变量**。不得根据工作区或素材目录臆测密钥路径。若存在残留技能目录 `.env`，先执行 `python "<skill_root>/helpers/env_file.py" --migrate`。
- **解析语义**：按 `env_file.py` 语义检查键名（去掉键名和值两侧空白，接受引号值，空值视作缺失），禁止使用严格 `^KEY=` 正则，**严禁在工具输出中打印任何密钥或前缀**。
- **所需密钥**：
  - `FISH_API_KEY`：默认 TTS / 私有声音克隆（Fish Audio）。仅当发现检查失败时向用户索取，并写入 `--user-path` 返回的用户配置 `.env`。
  - `ELEVENLABS_API_KEY`：ElevenLabs Scribe 转写或 ElevenLabs TTS。
  - `PARAFORMER_API_TOKEN` 与 `PARAFORMER_API_URL`：中文词级对齐（`--provider paraformer`）。
- **必需工具**：`ffmpeg` + `ffprobe` 在 `PATH`；`biliup` 在 `PATH`（票务补图需包含 `goods ticket-images`，用 `biliup goods --help` 确认，缺失时先升级 biliup）；Python 依赖已安装在选定解释器（`python -m pip install -e "<skill_root>"`）。`yt-dlp`、HyperFrames（Node 22+）、Remotion、Manim 仅在首次需要时安装；动画引擎的首次安装必须落在对应槽位目录内。

### 长时渲染执行协议

渲染工具的单次等待上限属于外层执行环境，不是视频任务的时长上限。可能超时的任务必须放在可持续 PTY／后台会话中启动、保留会话 ID 并轮询进度与退出码；不要把多个长镜头串进一个普通阻塞调用。每个输出严格按以下 5 步执行：

1. 写入唯一临时路径（如 `<edit>/clips_visual/slot_03.tmp.mp4`），不得直接覆盖正式产物。
2. 会话自然结束后检查退出码。
3. 运行 `ffprobe` 检查容器、音视频流、时长、分辨率和帧率。
4. 运行一次完整解码到 null 输出，确认无 `Invalid NAL`、`moov atom not found` 或其他解码错误。
5. 全部通过后才将临时文件原子改名为正式路径。

会话中断时必须从原始输入恢复渲染并重新校验；禁止以裁切、拉伸、静态截图、缩短时长或跳过工序掩盖耗时，禁止把未完成文件交给 `transitions.py`、`mix_ad_audio.py`、字幕烧录或投稿流程。

### 核心 Helper 速查

- **`biliup_goods.py`**：调用 `biliup goods search` 保存 `<edit>/product_info.json`（商品／票务事实 JSON，不复制接口逻辑）。
- **`biliup_ticket_images.py`**：调用 `biliup goods ticket-images` 免登录下载票务官方图至 `<edit>/ticket_assets` 并写 `ticket_images.json`（支持 `--list-only`、`--detail-only`）。
- **`lottery_goods.py` / `lottery_cards.py`**：一番赏／魔力赏接口采集与 1080×1920、30fps 竖屏商品卡渲染。
- **`inventory_stills.py`**：列出静图、为长图画 y 刻度总览（`--y-tick 100` 取更细刻度）、按人工选定窗口整宽裁切（默认 `--pad 16`，精确边界可传 `--pad 0`），并输出供 `stable_motion.py --region` 使用的 `region`。禁止自动 16:9 等分、颜色空隙或 OCR 切片。
- **`stable_motion.py`**：静图无抖动运动渲染（`static` / `focus` / `push` / `pull` / `pan-right` / `pan-left` / `scroll`），全部模式支持 `--probe` 预检。支持 `--encoder auto|libx264|h264_videotoolbox`（默认 `auto`）：启动前先对 `h264_videotoolbox` 跑 1 帧空测（`color=black:s=64x64:d=0.1`），可用时使用 1.5× 画布 + Lanczos + `h264_videotoolbox`，失败时自动回退 2× 画布 + `libx264`（`-preset fast -crf 18`），不依赖 `platform.system()` 判断，也无需手写编码器包装脚本。
- **`bilibili_src.py`**：B站素材检索（`search`）、水印抽帧探测（`probe-frames`，**使用 B站视频前必做多模态目检**）、音频／视频下载（`download`，视频流须加 `--cookies-from-browser <chrome|firefox|edge|safari|brave>`，匿名仅音频可用）。
- **`transitions.py`**：拼接已渲染片段，支持 `--type`、`--duration`、`--joins fade:0.4,cut,fadeblack:0.5`、`--an`（后续混音替换音轨）。默认 `--keep-duration` 在出点补足 handle 以对齐既有 TTS/SRT；仅重做口播与字幕时才用 `--no-keep-duration`。纯硬切保持无损 `-c copy`。
- **`tts.py`**：AI 配音，`--provider fish|elevenlabs`（默认 `fish`）。输出路径必须落在 `<edit>/voiceover/`。
- **`transcribe.py` / `transcribe_batch.py`**：词级 ASR，`--provider paraformer|elevenlabs`（默认 `elevenlabs`；中文口播优先 `paraformer`）。`--num-speakers` 仅 Scribe；`--audio-track N` 选零基音轨（非 0 轨写入 `{stem}.trackN.json`）；拒传峰值 < -60 dBFS 的静音轨。
- **`mix_ad_audio.py`**：B站锁定混音（人声 -13 LUFS、BGM -27 LUFS、不闪避、限幅器延迟补偿）。混音前校验视频流时长覆盖完整口播，不足直接失败。
- **`build_tts_subtitles.py` / `verify_tts_subtitles.py` / `ad_subtitles.py`**：中文单行字幕生成（支持 `--lines-file` LLM 语义断行）、逐字验收与锁定样式烧录。
- **`env_file.py`**：`.env` 路径查看（`--user-path`）与迁移（`--migrate`）。
- **`pack_transcripts.py` / `timeline_view.py` / `render.py` / `grade.py`**：通用剪辑与边界视觉自检工具（见 [general-edit.md](references/general-edit.md)）。

### TTS 与 ASR 选择

- **TTS 配音（`<skill_root>/helpers/tts.py`）**：**默认 Fish Audio**（`--provider fish`），仅当用户点名 ElevenLabs 时切换。创建任何声音克隆前确认用户拥有参考说话人的声音授权；本 helper 始终以 `visibility=private` 创建 Fish Audio 克隆，严禁公开克隆模型。
  - **Fish Audio（默认）**：需 `FISH_API_KEY`。传入 `--reference-audio "<videos_dir>/sample.wav"`（支持 `.wav`、`.mp3`、`.m4a`、`.opus`，建议干净单人声 ≥10s）创建可复用私有音色，或传 `--fish-voice-id <id>` 复用；默认模型 `s2.1-pro-free`（可用 `--fish-model` 覆盖）。仅当用户明确要求调整语速／音量／稳定性等时使用 `--extra_params '<JSON>'`，支持 `temperature`、`top_p`、`repetition_penalty`、`max_new_tokens`、`chunk_length`、`latency`、`normalize`、`min_chunk_length`、`condition_on_previous_chunks`、`early_stop_threshold`、`prosody`（含 `speed`/`volume`）；`top_k` 仅作兼容透传。CLI 禁止通过 `--extra_params` 覆盖 `text`、`reference_id`、`references`、`format`、`model`。注意剔除 [对外文本禁词](#对外文本禁词硬性)。
  - **ElevenLabs**：需 `ELEVENLABS_API_KEY`，通过 `--voice-id` 指定音色，多语言 MP3 输出。
  ```bash
  # 首次创建 Fish Audio 私有声音克隆并合成
  python "<skill_root>/helpers/tts.py" "欢迎来到本期视频" -o "<edit>/voiceover/narration.mp3" \
    --provider fish --reference-audio "<videos_dir>/speaker.wav" --fish-voice-title "品牌旁白"

  # 复用已打印的 Fish voice ID
  python "<skill_root>/helpers/tts.py" "下一段旁白" -o "<edit>/voiceover/next.mp3" \
    --provider fish --fish-voice-id <voice_id>

  # 按需微调稳定性与语速
  python "<skill_root>/helpers/tts.py" "更稳定的旁白" -o "<edit>/voiceover/tuned.mp3" \
    --provider fish --fish-voice-id <voice_id> \
    --extra_params '{"temperature":0.5,"top_p":0.7,"prosody":{"speed":1.1}}'
  ```
- **ASR 后端（`<skill_root>/helpers/transcribe.py`）**：不要盲目使用默认值。
  - **Paraformer**（`--provider paraformer`）：托管 FunASR Paraformer-large，中文优先字符级时间戳，无说话人分离和音频事件。**B站中文 TTS／口播字幕对齐首选**（需 `PARAFORMER_API_URL` 与 `PARAFORMER_API_TOKEN`）。禁止将 `response_format=srt` 传入流程。
  - **ElevenLabs Scribe**（`--provider elevenlabs`）：词级时间戳、说话人分离、语气词与音频事件标签（`(laughs)` / `(sighs)`），适合多机位访谈、需区分说话人或非中文素材（需 `ELEVENLABS_API_KEY`）。
  ```bash
  python "<skill_root>/helpers/transcribe.py" "<edit>/voiceover/narration.mp3" --edit-dir "<edit>" --provider paraformer
  ```

---

## 执行流程（12 步）

以下是 B站宣传视频的唯一主干流程，后续各章按步骤展开细则。

### 输入参数（开始前核齐，缺失即追问）

赏商品图可由 [赏奖池采集 helper](references/lottery.md#接口采集) 自动取得，仍须先确定 `<videos_dir>` / `<edit>`：

| 参数 | 占位 | 说明 |
|---|---|---|
| 商品 ID／链接 | `<商品 ID 或 URL>` | 普通商品和票务先调用 `biliup_goods.py` 获取商品／票务详情；赏商品调用 `lottery_goods.py`，不凭名称猜测 |
| 成片时长 | `<时长>` | **只从用户提示词读取**；缺失时追问，不默认任何时长 |
| 素材文件夹 | `<文件夹路径>` | 商品图片、效果图所在目录；票务任务本地素材过少时可用 biliup 票务图片补充 |
| 参考声音 | `<.mp3>` | Fish Audio 声音克隆参考音频（建议 ≥10s、干净单人声） |
| BGM 风格 | `<风格>` | 检索关键词（作品名、OST、曲风）；仅用于在 YouTube / Bilibili 找现成 BGM，禁止据此生成音乐 |
| TTS 风格提示词 | `<用户提示词>` | 可选；Fish Audio 默认不使用。仅当用户明确要求语速／音量等时写入 `--extra_params` |

### 题材分支入口

- **一番赏／魔力赏分支**：步骤 1–2 直接运行 `lottery_goods.py`，读取奖池清单、接口原图及图质报告，不查看商品页面；促销和挂载信息由 `biliup_goods.py` 补充。步骤 5 按奖级选品，步骤 6 审阅竖屏模板，步骤 8 用 `lottery_cards.py` 渲染，步骤 11 使用 `--profile lottery-portrait` 和 16 字单行上限。详见 [lottery.md](references/lottery.md)。
- **票务／漫展分支**：步骤 1 先用 `biliup_goods.py` 获取票务详情（`detail.kind == "ticket"`）；步骤 2 先挑拣本地素材，不足时按档位调用 `biliup_ticket_images.py` 补图并去重并入 `<edit>/stills_inventory.md`。触发档位、Cookie 衔接、命名对照与去重规则统一以 [票务素材采集与分拣](references/convention.md#票务素材采集与分拣) 为准。

### 主干步骤

1. **采集商品／票务事实**：必须调用 `biliup goods search`，不要先凭商品名或图片文件名写文案。运行 `python "<skill_root>/helpers/biliup_goods.py" <商品 ID 或 URL> --cookie <cookies.json> --output <edit>/product_info.json`（指定 Release 二进制时加 `--biliup-bin <绝对路径>`）。核对 `itemId`、`goodsName`、`detail.kind`、`detail`、`detail.promotions`。会员购逐项查看活动有效期、券门槛／资格、活动说明、赠品和 SKU 对应的价格／库存／活动标签；票务核对城市、场馆、日期、地址、简介、主办方及图片字段。只写已核实且适用于目标 SKU 的优惠；区分已生效与未开始活动；常规标价／票价默认仅作后台核验；无法从 JSON 得到的卖点不得写入文案。
2. **清点素材（静图分拣在文案之前）**：`ffprobe` 检查视频素材。静图必须按 [静图分拣](#静图分拣硬性) 跑 `inventory_stills.py`、打开每张原图与长图 y 刻度总览，识别实际栏目与主体后再定窗裁图复核，写入 `<edit>/stills_inventory.md`。票务任务如需补图，按 [票务素材采集与分拣](references/convention.md#票务素材采集与分拣) 下载、去重并并入同一份分拣表（注明本地／biliup 来源）。将 `product_info.json` 图片／属性与最终素材逐项对照；按栏目记录上镜／只取信息／弃用，再写口播。活动另做 [主视觉复用审核](references/convention.md#活动选材与主视觉复用审核)。
3. **分层收集外部动态视频（可选）**：按 [视频素材规范](#视频素材规范) 严格从 A→D 降级检索（排除玩家二创、实况、reaction）。Bilibili 视频必须先 `probe-frames` 抽帧目检无水印再 `download --video-out`；YouTube／其他平台免检。选择视频时记录检索层级、关键词、来源、源时间码及计划插入的口播语义点，不为凑数量下载。
4. **检索设定**：在 `https://zh.moegirl.org.cn/` 查找相关动漫设定与梗；设定只能补充世界观，不能替代 `product_info.json` 事实。
5. **撰写文案**：按 [内容与文案规范](#内容与文案规范) 起草。先用 `detail.summary` 建立角色／商品事实清单，再把 `detail.promotions` 中已核实且适用于目标 SKU 的优惠按实际生效状态自然写进口播；漫展按 [漫展视频构成](references/convention.md#漫展视频构成) 安排段落。密字图里的规则重点只提炼准确门槛与期限写进口播（字幕随口播），画面改用其他上镜素材；弃用条目两端都不进。
6. **确认方案**：向用户展示文案 + 素材搭配，**确认后再制作**。必须附上静图分拣表（上镜／只取信息／弃用，含理由与本地／biliup 来源；上镜长图写出 `--region`）；活动另附分镜搭配与主视觉复用审核（每段写实际主体、原图／栏目、主视觉组与选择理由，说明可用非主视觉栏目为何未用）。搭配只钉「哪句对哪张图／哪一窗」，不要把估秒数当成最终时长。选了动态视频的标明语义点，未选的说明静图如何独立完成节奏。不能只列 BGM 或下载链接。
7. **整段 TTS 配音与词级转写（画面之前）**：按 [TTS 与 ASR 选择](#tts-与-asr-选择) 生成**整段**口播（不要按句多次合成），立刻运行 `python "<skill_root>/helpers/transcribe.py" <口播音频> --edit-dir <edit> --provider paraformer`。用词级转写把每句口播映射到真实时间窗：镜头 `i` 从该句第一个字的 `start` 起，到下一句第一个字的 `start` 止（最后一句到音频结尾）；句间停顿并入当前镜头，使各镜 `--duration` 之和等于口播 `ffprobe` 时长。禁止手估秒数渲画面；后续字幕复用该转写缓存，音频未改不得重跑。
8. **合成视频**：按真实时间窗渲染各画面（`stable_motion.py --duration`、OP/ED 裁切都用该窗）。活动先用真实时间窗更新分镜搭配，汇总同组主视觉出现次数与累计时长，完成复用审核后再渲染。动态视频仅在其计划语义点进入时间轴。静图与穿插视频之间必须用 `transitions.py` 做转场，禁止 `-c copy` 硬切；默认 `--keep-duration --an`，画面总长仍须等于口播时长。
9. **检索并下载 BGM**：按 [混音规范](#混音规范人声为主数值硬性) 从 YouTube 或 Bilibili 下载相关作品现成 OST／BGM，禁止 AI 或本地合成。
10. **固定混音**：对无字幕的视觉成片运行 `python "<skill_root>/helpers/mix_ad_audio.py" <visual.mp4> <narration.mp3> <bgm.mp3> -o <mixed.mp4>`。脚本以临时文件原子写入，混音前检查视频流是否覆盖完整口播（过短即失败），分别两遍标准化人声 -13 LUFS、BGM -27 LUFS、无闪避与限幅器延迟补偿，完成后自动复测输出文件的综合响度与真峰值（≤ 0.0 dBTP）；禁止再对 `mixed.mp4` 做整轨 `loudnorm`。
11. **烧录字幕（最后一步）**：按 [字幕规范](#字幕规范中文单行字幕) 烧录到 `mixed.mp4` 上；不得先烧字幕再混音，也不得在烧录后用 `render.py` 的默认整轨 `loudnorm` 覆盖分轨响度。
12. **自检、挑刺审片与交付**：检查字幕在最上层、无削波、无爆音、图与文案匹配；`ffprobe` 对照画面与口播时长（仅允许转场取整误差，不得差出一整句）；动态视频抽查首、中、尾帧确认语义点真实上镜；按 [对外文本禁词](#对外文本禁词硬性) 检查口播、字幕、标题、简介、封面文字与标签。随后执行**挑刺审片（Critic Review）**（当前代理直接串行，或在支持同步本地子代理环境可选派发 critic sub-agent）：对照各镜代表帧、字幕截图、`stills_inventory.md`、实测响度、标题、简介和两张封面专门挑刺，核查商品主体是否被裁切（头、脚、底座、配件）、字幕是否压住主体或闪屏、漫展 KV 是否无理由过度复用、对外文本是否残留禁词或未核实承诺，按时间码给出排序问题与前 5 项必修项；阻塞问题修复后放行。**最终交付为不可拆分套件**：`final.mp4` + **1 个** B站标题 + **16:9 与 4:3 两张封面**（商品封面附完整生图提示词；官方漫展海报注明「使用官方宣传图，未调用生图」），缺任何一项均不得宣告完成。

---

## 素材采集与处理规范

### 静图分拣（硬性）

票务任务下载到 `<edit>/ticket_assets` 的官方图片同样必须按本节流程分拣并写入 `<edit>/stills_inventory.md`；命名对照与去重规则见 [票务素材采集与分拣](references/convention.md#票务素材采集与分拣)，下载图不能绕过静图分拣或活动主视觉复用审核。

目标是找出**能当镜头的完整栏目**（栏目标题 + 它解释的那块画面），而不是把长图切成等高条。禁止用 16:9 视窗等分、颜色空隙或 OCR 禁切线自动切片。

1. **出总览**：`python "<skill_root>/helpers/inventory_stills.py" "<素材文件夹>" --overview-dir "<edit>/verify/overview"`（需更细刻度加 `--y-tick 100`）。`tall: true` 的图写出 `{stem}_overview.jpg`；3:4 KV、方图、横图不画总览，直接看原图。
2. **先识别栏目再分拣**：逐张打开原图，长图对照总览逐栏查看，记录可见标题与实际主体。禁止仅凭文件名、缩略图字密程度或尺寸决定去留；混合图各栏分别判定（规则文字只取信息，清楚的奖品／周边图仍可评估上镜；人物头像与姓名卡不能误记为纯文字名录）。
3. **对候选上镜栏目定窗**：在总览按栏目估 `y0–y1`，一个窗口承接一个完整信息单元；整宽只裁上下，不强凑 16:9。总览估 y 会有误差，**宁可多带一点相邻栏目，也不要把本栏切残**；套装、对比、多件展示须框进全部主体。
4. **裁窗并看图补全**：`python "<skill_root>/helpers/inventory_stills.py" --crop --folder "<素材文件夹>" --out-dir "<edit>/verify/stills" --window <name>,<source>,<y0>,<y1>`（可重复 `--window`；默认上下各扩 16px，边界精确时可加 `--pad 0`）。**必须打开每张裁图**：主体、关键数字或名称被切掉就加大窗口重裁，禁止为了「收干净」往里收。JSON 里的 `region` 传给 `stable_motion.py --region`。
5. **标题核对**：可用 `python "<skill_root>/helpers/inventory_stills.py" --suggest-role "<可见标题>"` 辅助核对，但以看图为准。
6. **落盘分拣表**：写入 `<edit>/stills_inventory.md` 后再写文案。表格至少包含：**文件与栏目、判定、可见标题与主体、用法**（上镜写裁图路径和 `--region`；只取信息写「不进画面 + 口播要点」；弃用写「两端都不用」）、**理由**。同图多栏写多行，不确定内容回看原图。

| 判定 | 何时 | 处理 |
|---|---|---|
| 上镜 | 画面清楚、好看，观众看得清 | 主视觉用 `static`／`push`；长图按栏／标题语义切窗，一句口播对一窗 |
| 只取信息 | 该栏文字过密不适合当镜头，但含口播需要的重点 | **该栏不上镜**；重点写进口播，字幕跟口播走；同图其他栏目仍单独评估 |
| 弃用 | 无可讲重点，或与主题无关 | 不进画面、不入口播、不进封面 |

纯密字栏目默认按「只取信息」或「弃用」处理，不要把整张密字图滚进成片。不要为了滚完整张长图而拉长 TTS。题材约束参见已选的 [product.md](references/product.md#普通商品详情)、[convention.md](references/convention.md#漫展展览活动长图) 或 [lottery.md](references/lottery.md#模板与渲染)。

### 图片素材规范

- **选图优先级**：商品以本体图为主，尽量多使用主图，少量使用仍清楚可读的详情图。活动按各段内容匹配的主视觉、人物／节目、作品、玩法或实物栏目组织分镜，详见 [活动选材与主视觉复用审核](references/convention.md#活动选材与主视觉复用审核)，不得把商品「多用主图」套成活动主视觉循环。
- **票务补图**：票务／漫展任务优先使用本地素材；不足时按 [票务素材采集与分拣](references/convention.md#票务素材采集与分拣) 补充、去重并合并做复用审核。
- **文字过密**：纯密字栏目默认不上镜；混合图先评估可用视觉栏目；无法上镜的重点写进口播和字幕，画面换合适素材。
- **画面适配（1920×1080 画布）**：
  - **带透明通道的抠像图（PNG）必须先铺底**：透明区会被渲染成黑底，模糊填充也取不到背景。先用 PIL 把图 `alpha_composite` 到与商品 KV 同色系的浅色渐变底并存成不透明 JPG，再送 `stable_motion.py`。
  - 高度不足画布高度 → 等比例放大占满画面高度（允许裁切左右）。
  - 比 16:9 更高：3:4／方图主视觉用 `--mode push`；详情／信息长图用 `--mode scroll`。滚动速度**固定 0.18 屏／秒**（约 5.5 秒一屏），禁止为某张图改 `--max-viewports-per-sec`，禁止用 `duration` 拉满或刷完整张。镜头比内容长就停末帧；比内容短就用 `--region` 或 `--anchor top|center|bottom` 选可读窗口。
- **音画匹配与时长**：讲到哪张图／哪一段长图就展示哪一段；只取信息不上镜的句子用其他上镜素材垫画面。`--duration` 必须来自词级转写算出的时间窗，禁止手估或按图有多长反推。

#### 静图分镜模式与用法

统一通过 `<skill_root>/helpers/stable_motion.py` 生成所有静图分镜，按镜头意图选模式，**不要对所有图片强制推镜**。

> **硬规则：禁止绕过 `stable_motion.py` 手写 1× FFmpeg `zoompan` 替代慢推拉**
> - 若在 macOS 沙盒／无头会话遇到 `h264_videotoolbox` 不可用（如退出码 187），应使用 `stable_motion.py --encoder auto`（自动 1 帧空测回退 `libx264 -preset fast -crf 18`）或显式传入 `--encoder libx264`，禁止临时编写替代包装脚本或直接改写 1× `zoompan`。
> - FFmpeg `zoompan` 内部按输入图整数像素截断 `x`、`y`、`iw/zoom`，把 `s=2880x1620` 放在输出端超采样无法补回亚像素精度，慢速推拉会出现明显停顿-跳变抖动和轻微伸缩。
> - 若因特殊故障确实需要兜底渲染，仅允许以下任一亚像素方案：
>   1. **Python 浮点重采样管道（优先）**：用 Pillow `im.resize((W, H), Image.Resampling.LANCZOS, box=(x0, y0, x1, y1))`（浮点 `box` 坐标）或 OpenCV `cv2.warpAffine` 逐帧管道喂给 `ffmpeg -f rawvideo`。
>   2. **高倍预放大后再用 FFmpeg `zoompan`**：必须在 `zoompan` **之前**将输入底图放大至至少 3×–4×（如 `5760×3240`），再在输出端 `scale=1920:1080:flags=lanczos`。

| 模式 | 适用场景 | 关键参数 |
|---|---|---|
| `--mode static` | 构图完整的主视觉或需定格展示的大图 | `--duration` |
| `--mode focus` | 静态局部特写（面部、武器、底座、配件） | `--focus X,Y,ZOOM`（默认 `0.5,0.5,1.4`）；竖图／方图保完整高度加 `--preserve-aspect` |
| `--mode push` | 轻微推近（起点满轴不留小图边） | 可选 `--focus X,Y,ZOOM`（默认 `0.5,0.5,1.045`）、`--easing ease\|linear`（默认 `ease`） |
| `--mode pull` | 大特写由近到远拉回全貌（终点贴满至少一轴，不留四周模糊白边） | 可选 `--focus X,Y,ZOOM`（默认 `0.5,0.5,1.08`，揭幕常用 `1.3–1.5`）、`--easing ease\|linear` |
| `--mode pan-right` / `pan-left` | 超宽图（0.12 屏宽／秒）或近 16:9 细节图横扫（约 1.12× 轻放大、0.04 屏宽／秒，上下各约裁 5.4%） | `--anchor top\|center\|bottom`（保头选 `top`，保底座选 `bottom`）；完整商品主图勿用此模式 |
| `--mode scroll` | 明显超出一屏的商详／信息长图（固定 0.18 屏／秒，滚完停末帧） | `--anchor top\|center\|bottom`、`--region START,END`；过短长图自动回退 `push` |

- **调用示例**：
  - 静态展示：`python "<skill_root>/helpers/stable_motion.py" "<videos_dir>/主图.jpg" -o "<edit>/clips_visual/main_static.mp4" --mode static --duration 5`
  - 静态局部特写：`... --mode focus --focus 0.5,0.28,1.6 --duration 4`（竖图可加 `--preserve-aspect`）
  - 焦点轻推镜：`... --mode push --focus 0.5,0.34,1.08 --duration 5`
  - 由近到远拉镜：`... --mode pull --focus 0.5,0.34,1.40 --duration 4`
  - 横向扫镜：`... --mode pan-left --anchor top --duration 5`
  - 商详长图滚动：`... --mode scroll --region 0.28,0.62 --duration 7`
- **预检与自检**：渲染前加 `--probe` 查看 JSON 裁窗与运动计划；生成后逐段以 1× 速度检查首帧、中帧、尾帧，确认主体无误裁、运动流畅且方向不回跳。

### 视频素材规范

- **来源优先级（逐层降级，同层平台平级）**：**Exact product/SKU 商品视频 → Exact character 具体人物官方视频 → Exact work 具体作品官方 OP / ED / Trailer → Broader related 其他相关动漫／游戏官方片段**。仅限官方视频；明确排除玩家二创、同人剪辑、游戏实况、reaction。不得因某平台更易下载而跳过高相关层级。
- **Bilibili 素材获取（`bilibili_src.py`）**：
  - 检索：`python "<skill_root>/helpers/bilibili_src.py" search "<关键词>" --n 5`
  - 水印目检（**仅 B站视频必做**）：`python "<skill_root>/helpers/bilibili_src.py" probe-frames <BVid> --frames-out <edit>/verify/bili_wm/<BVid>`，用多模态 Read 输出 PNG；四角（尤其右上角）有烧录水印／Logo／UP 角标则弃用。YouTube／其他平台免检。
  - 下载：`python "<skill_root>/helpers/bilibili_src.py" download <BVid> --video-out <路径> --cookies-from-browser <chrome|firefox|edge|safari|brave>`（取 BGM 用 `--audio-out`，无需 cookie 与水印检）。
- **叙事优先**：仅在能提供「世界观建立／角色设定承接／节奏重置」价值时插入，切点落在自然口播停顿、角色名／设定词落点或静图展示结束后的呼吸点；无自然落点宁可不插，不设固定数量或占比。
- **定窗必扫完整段**：宣传 PV 常在角色段落后紧跟纯字卡／无人场景／界面转场。先按 **0.5 秒粒度**对候选区间抽帧铺成网格，确认区间内**每一帧**都有目标角色／主体再定入出点；首末帧合格不代表中段合格。
- **真实编码与转场（硬性）**：穿插视频必须真实编码进成片，不得用「已下载」「仅作 BGM」或静态首帧替代。静图与 OP/ED/Trailer 之间禁止硬切，默认交叉溶解 `fade` **0.4 秒**；全景切细节可用 `smoothright:0.35` 或 `smoothleft:0.35`，不同素材类型间用短溶解 `fade:0.25`。
  ```bash
  python "<skill_root>/helpers/transitions.py" "<edit>/静图1.mp4" "<edit>/穿插.mp4" "<edit>/静图2.mp4" \
    -o "<edit>/clips_visual/visual.mp4" --joins smoothright:0.35,fade:0.25 --keep-duration --an
  ```
  `--an` 用于后续 `mix_ad_audio.py` 替换音轨。默认 `--keep-duration` 在出点补 handle，成片时长仍等于各镜头之和，口播和 `master.srt` **不改时间戳**；仅打算按缩短后画面重做 TTS 与字幕时才加 `--no-keep-duration`。

---

## 内容与文案规范

### 对外文本禁词（硬性）

面向观众或平台发布的文本，禁止出现制作配方用语和提示词。适用范围：**口播文案、烧录字幕、B站标题、投稿简介、商品封面画面文字、标签**。

禁止出现：`云逛、口播、混剪、资讯、宣传片、广告、配方、提示词、BGM、字幕、封面`

- **例外**：官方漫展海报封面保留原有文字，原图中的禁词、票价、Logo 和英文不按商品生图规则清除；新写文本仍严格遵守本节。
- **生图 prompt 边界**：送入 TTS 的口播文案同样不得含上述禁词；发给图像模型的生成提示词可以使用「封面」等内部用语（禁词约束画面文字，不约束 prompt）。

### 内容重心（用户偏好硬规则）

- **普通商品先讲商品／人物，再讲字段**：主叙事必须围绕商品本身或其中的角色展开，优先写外观、姿态、表情、服装、气质、世界观关系和能被画面证明的设定。不要讲材质、尺寸、规格、配料、工艺等商品属性。`product_info.json` 是事实来源，但不是逐项播报清单，事实字段不必全部进入口播。
- **商品属性与技术参数**：普通商品的口播、烧录字幕、标题、投稿简介和挂载评论默认不写材质、尺寸、规格、配料、工艺及参数清单（用户明确要求时例外）。数码电子等功能型商品允许技术参数成为叙事中心，文案和标题可使用经商品事实核实的功能与参数，详见 [数码及功能型商品](references/product.md#数码及功能型商品)。
- **促销信息来自实时商品数据**：默认从 `product_info.json` 的 `detail.promotions` 选取已核实且适用于目标 SKU 的优惠。对外文案**不主动写活动开始日期或时间**；活动未开始时不得说成优惠已经生效，可讲已核实的活动亮点，提醒观众先加入购物车、届时符合活动条件再享受优惠，并引导查看链接。优惠券不等同于直接降价或保证到手价，不把资格不明的优惠说成人人可享。
- **文案面向观众**：口播、简介和挂载文案用自然、顺口的表达，避免说明书式罗列、字段堆叠和客服腔。不写「商品页标注」「具体规则以商品页为准」等生硬转述。
- **普通售价默认不出现在对外文本**：除非用户明确要求，商品标价不得写入口播、烧录字幕、标题、投稿简介、商品封面新增文字或标签；官方漫展海报封面允许保留原有票价。用户要求纳入促销时，可写促销券面金额与门槛，但不可据此计算或承诺最终到手价；不得用「低价」「划算」等话术制造购买承诺。
- **赏类参与引导**：按 [魔力赏口播结构](references/lottery.md#魔力赏口播结构) 或 [一番赏口播结构](references/lottery.md#一番赏口播结构) 组织，可在口播说明接口核实的单抽价和随机获得机会；奖品参考价默认只在商品卡上。魔力升级仅用于有明确接口规则的魔力赏；一番赏按实际档位及 Last 赏条件介绍。
- **结尾引导区分**：视频文案或投稿简介自然引导观众点击「评论区链接」；商品挂载卡片紧贴链接的文案必须称「商品链接」或直接说「点链接」，禁止说「评论区」。不要在视频里替观众把所有优惠规则讲完。
- **写作自测**：如果删掉数字和商品属性后，普通商品的文案反而更像角色／商品介绍，就删掉这些数字和属性。

### 口播脚本规范

活动任务按 [convention.md](references/convention.md) 组织段落；下述口语化、点击引导、促销状态、禁词及分句节奏共同适用。

- **体裁与风格**：商品／角色设定导向的短视频解说，多放动漫梗引起 ACG 爱好者共鸣；结合效果图与 moegirl 设定展开。普通商品优先写设定、外观、动作、服装、表情与氛围，不播报材质等属性；数码及功能型商品可围绕已核实的技术参数展开。口播覆盖 `stills_inventory.md` 中「上镜」与「只取信息」条目，排除「弃用」条目。
- **表达**：口语化、像朋友分享喜欢的角色／造型，句子短而顺，避免说明书式罗列和「商品页标注」「具体规则以商品页为准」。用具体画面细节带出感受，结尾一句简短点击引导。促销只选最值得说的一点；有券说「有优惠券」，宝箱／抽奖说「有机会中／抽到」，不得写成保证人人可领或必中；未开始活动不写成已生效。篇幅按用户指定时长写；**禁止**「总之」「综上所述」「最后总结一下」等总结词，**禁止分点列条**。
- **数字与分数**：促销门槛、优惠金额、设定数字等使用阿拉伯数字；普通商品不报尺寸规格与标价；数码及功能型商品参数用阿拉伯数字并保留原量化符号。口语虚词「一个」「一下」保持汉字。送入 TTS 与烧录字幕的文案**必须保留分数线**（禁止把 `1/7` 改成 `17` 或 `1 7`）。
- **面向字幕的分句节奏**：每个逗号／句末标点间的自然分句尽量控制在 **8–16 字**（竖屏赏视频 **6–14 字**），避免超过 18 字不带标点的长从句；避免把专有名词、作品名或 `1/7` 卡在行尾产生孤字。

### B站商品挂载文案

- `biliup goods search` 返回的 `detail.promotions` 中有目标 SKU 适用优惠时，挑最有吸引力的一点接一个清楚的点击引导。`--prefix-text` / `--postfix-text` 面向观众，短、口语、轻松，不写成规则摘要或客服公告，不粘贴接口 JSON 或券清单。
- `--prefix-text` 默认控制在 **15 字左右**，包含一个已核实的促销亮点或点击引导（能同时写两者时优先两者）。字数是方向而非硬上限；自然、直接优先，不为了卡字数写生硬（用户明确给出硬上限时才严格计数）。按商品和活动语境灵活写 CTA，避免每条复用同一句模板。紧贴链接称「商品链接」或直接说「点链接」，不要说「评论区」（「评论区」仅用于视频文案或投稿简介）。
- 有优惠券可突出「还有优惠券」，不必主动列使用日期或所有门槛；确有大额优惠可说「前XX名有大额优惠哦」（需优惠金额支撑）；确有欧气宝箱活动可用「欧气宝箱出没中」「去商品链接碰碰运气」等积极表达，不得写成人人必得。对外文案不主动写活动开始日期或时间；活动未开始时不说已生效，可提醒先加入购物车、届时符合条件再参与。
- 严禁把优惠券说成人人可领、无门槛直降或保证到手价，严禁保证中奖、编造优惠或制造虚假稀缺；资格或库存不确定时保持邀请式表达。
- 示例（按实际 `detail.promotions` 挑选改写，删除没有的活动类型）：
  - `前80名尾款有优惠哦，点商品链接看看～`
  - `优惠券也有，商品链接里瞧瞧～`
  - `欧气宝箱出没中，去商品链接碰碰运气～`
- 多商品挂载时，仅把属于所挂商品且已核实的优惠合并成一段易懂文案。

---

## 音画规格、混音与字幕规范

### 视频规格

- 常规商品与活动：画布 **1920×1080**；背景**高斯模糊填充**（原图放大铺满并高斯模糊作为底层，前景叠放适配后的清晰画面）。
- 一番赏／魔力赏：用 [模板 helper](references/lottery.md#模板与渲染) 渲染 **1080×1920、30fps** 商品卡（默认 `default`，可用 `--template` 切换），先审阅预览图核对商品与文字，缺价时隐藏，不使用横屏模糊填充。

### 混音规范（人声为主，数值硬性）

| 轨 | 响度目标 | 说明 |
|---|---|---|
| 口播人声 | **-13 LUFS** | 保持自然清晰，开头 **0.05 秒**淡入 |
| BGM | **-27 LUFS** | 分轨两遍标准化后固定叠加，开头 **0.5 秒**淡入、结尾 **1.1 秒**淡出 |

- **BGM 恒定**：不随人声出现、停顿或强弱自动降低；**禁止侧链压缩或自动闪避（ducking）**。
- **防削波**：`alimiter=limit=0.95:latency=true` 补偿前瞻延迟，避免削波失真。
- **BGM 来源（硬性）**：必须从 **YouTube 或 Bilibili** 检索并下载相关动漫／游戏的现成 OST、OP/ED 音源或官方 BGM（两平台平级；也可从已下载的官方视频提取音轨，音频免水印检）。优先用作品名、角色名、官方曲名检索，`<风格>` 仅作辅助关键词；必须记录曲名与来源 URL。
- **严禁生成 BGM**：禁止用 TTS、Suno、Udio、音乐模型、MIDI、循环拼贴或任何本地合成制作 BGM；找不到时换关键词继续搜。
- **执行脚本**：必须使用 `<skill_root>/helpers/mix_ad_audio.py`。先检查原口播长度 → 分轨两遍标准化 → 复查标准化口播长度 → 以 `amix=normalize=0` 固定叠加。画面须覆盖口播完整时长（仅容许 48 kHz 1 个采样点的探测误差），不足时修正时间窗，严禁截尾、拉伸或加速口播。

### 字幕规范（中文单行字幕）

样式锁在 `<skill_root>/helpers/ad_subtitles.py`，禁止手写或改写 `force_style`。该脚本会 `ffprobe` 成片宽高，将 `PlayResX` / `PlayResY` 设为**当前视频显示分辨率**再按 `height/1080` 缩放——只写 `PlayResY=1080` 会让 libass 按 4:3 的 `PlayResX=1440` 把 1920×1080 字幕横向拉宽，**严禁那样烧录**。赏视频用 `--profile lottery-portrait`（参数见 [赏字幕](references/lottery.md#制作与字幕)）。

- **生成与验收（硬性，优先 LLM 语义断行稿）**：拿到定稿 TTS 文案与词级转写后，由当前 LLM 通读定稿文案，**不改动任何字、标点语义或语序**，仅按自然语义与节奏把每条单行字幕排成一行，写入 `<edit>/subtitles_lines.txt`（每行 ≤18 字，赏视频 ≤16 字；优先断在自然停顿、分句或连词前；避免拆开词组、`1/7`、`《作品名》`；避免 `18+2` 孤字尾行）。再执行：
  ```bash
  python "<skill_root>/helpers/transcribe.py" "<最终口播音频>" --edit-dir "<edit>" --provider paraformer
  python "<skill_root>/helpers/build_tts_subtitles.py" "<定稿TTS文案>" "<词级转写JSON>" --lines-file "<edit>/subtitles_lines.txt" -o "<edit>/master.srt" --max-chars 18 --min-chars 8
  python "<skill_root>/helpers/verify_tts_subtitles.py" "<定稿TTS文案>" "<edit>/master.srt" --max-chars 18 --semantic-lines
  python "<skill_root>/helpers/ad_subtitles.py" "<edit>/mixed.mp4" "<edit>/master.srt" -o "<edit>/final.mp4" --primary-colour "<ASS颜色>"
  ```
  省略 `--lines-file` 时退回自动断句（标点 → 强停顿 `>=0.30s` → 中英／空格边界 → 均衡中点回退，优先轻停顿 `>=0.15s`），验收时相应去掉 `--semantic-lines`。音频未改则复用 `transcripts/` 缓存。**严禁对 TTS 成片使用 `render.py --build-subtitles`**（会误用 ASR 文本）；`verify_tts_subtitles.py` 失败即禁烧（Hard Rule 13）。
- **锁定样式（1080p 基准，按成片高度自动缩放）**：`Hiragino Sans GB` W6、`FontSize=72`、`Spacing=1`、`Outline=3`（四周细描边）、`Shadow=0`、`WrapStyle=2`、`MarginV=8`、`MarginL=64`、`MarginR=64`。Linux 未安装冬青黑体时仅允许将 `FontName` 换成 `Noto Sans SC`。
- **单行硬性**：每条字幕仅一行，≤ `--max-chars 18`（赏视频 16）。`--lines-file` 会逐字校验等价并拒绝超长行（不静默硬切，须由 LLM 重调断点）；自动模式句读标点（`。！？；` 必断，`，、` 优先断）切分，`--min-chars 8` 防止孤字行；禁止条内换行，`WrapStyle=2` 禁止自动折成两行。
- **断句验收**：`verify_tts_subtitles.py` 校验逐字等价、单行、字数上限并打印行长分布与短行（<4 字）提示；自动模式额外校验断点落在分句边界上。
- **颜色、对比度与特效**：默认白色 `&H00FFFFFF`；高亮覆盖须为高亮度浅色（粉色 `&H00FF8FCF` 仅为可选强调色，非默认色），禁用接近暗部的低亮度色。抽查首、中、尾帧确认可读。只用四周细描边，**禁用**底框、投影阴影、弹跳或花哨特效。
- **烧录顺序**：所有画面、转场和叠加层完成后**最后烧录**（Hard Rule 1）。
- **文字与标点处理（关键）**：字幕必须逐字采用定稿 TTS 文案且顺序一致。**句末标点（`。！？；`）与其后换行直接删除**；**句读标点（`，、`）保留为一个可见空格**（即使整句未断行也要保留停顿空格，禁止吞掉汉字间空格让整句糊成一串）；分数线 `/`、小数点、百分号、比例冒号等量化符号原样保留。字距仅由 `Spacing=1` 控制。不得按 ASR 文本改写、纠错、概括、删减或补写字幕。ASR 仅用于取得词级时间戳。

---

## 交付物规范

### B站标题交付规范

最终交付必须同时提供 **1 个** 可直接发布的 B站标题（与封面、成片同为强制交付物）。先确认商品或活动准确名称与已核实简称，不得编造昵称、场景或亲身体验；遵守 [对外文本禁词](#对外文本禁词硬性)。

**业务分流**：商品用下方「商品标题要求」；漫展、游戏展、展览、音乐会等活动用 [活动视频标题](references/convention.md#活动视频标题)（不套用商品的强烈感受开头）。

#### 商品标题要求

- 核实产品全名与常用圈内昵称；发布标题用准确、简短的称呼，不必照搬详情页全名，也不必同时堆全名与昵称。普通商品不写材质、尺寸、规格；数码及功能型商品可用经核实的技术参数作为核心卖点。
- **写成一个自然单句，只抓一个打动人的点（硬性）**：前置钩子严格控制在 **6–12 字以内，越精炼越好**（采用 `商品名｜核心看点` 结构时，看点同样控制在 **6–12 字**）。删掉「那抹」「这种」「那个」等指代赘词，只抓**一个最抓眼或最有共鸣的画面／情绪**，写成自然顺口的单句，**不要把多个特点硬塞进同一个标题里**。
- **禁用万能套话与拼接句式（硬性）**：
  - 禁用空泛标签词：**「反差萌」「拉满」「超标」「炸场」「天花板」「绝绝子」**；禁用纯语气词开头：**「救命啊」「谁顶得住」「我破防了」**。
  - 禁用硬拼接／不相干元素堆砌句式：如 **「A 配 B」「A 撞上 B」「把 XX 和 XX 全占了」** 等把多个特征强行拼在一起的写法。
  - **反面示例（禁止模仿）**：
    - `左手抱猫右手扛枪，《星塔旅人》琥珀粘土人把萌和帅全占了`（多个特点硬堆砌 + 生硬评语）
    - `白大褂配高马尾气场好稳，《命运石之门》牧濑红莉栖手办`（不相干特征硬拼在一起）
    - `暗黑涂装撞上粉嫩涂鸦元素，初音未来 GLOOMY Ver. 粘土人`（「A 撞上 B」拼接公式，不够自然）
- **4 类自然切入角度（按商品特征择一，勿千篇一律）**：
  - **动作／外观细节特写**（抓一处最灵动的设计）：
    - `迎风翻开的蓝里斗篷太灵动！《魔女之旅》伊蕾娜 bloom Ver. 手办`
    - `傲娇抬眼太传神！《命运石之门》牧濑红莉栖手办`
  - **角色性格／原作梗共鸣**（唤起圈内好感）：
    - `标志性疯笑太对味了！《明日方舟》拉普兰德粘土人再版`
    - `把微醺慵懒的神态做进了毛绒里，《酒鬼女神的酒诡》梵·醺儿玩偶`
  - **桌面／日常画面感**（让人脑补拥有它的画面）：
    - `把小怪兽直接围在脖子上？《明日方舟》Mon3tr 联名围巾也太会了`
    - `摆在泡面盖上都要看呆，《妮姬》拉毗：小红帽挚爱之红手办`
  - **数码／功能型产品**：围绕经核实的核心功能或使用体验升级自然切入，不堆砌参数。
- **句式与后缀灵活自然**：不要每条机械写成「XX拉满！《IP》商品名推荐」；按语境自然选用「推荐」「周边分享」「好物安利」或直接用具体看点收尾。避免「手办手办推荐」「周边周边推荐」等重复用词。无实际开箱／上手／测试内容时禁写「开箱」「实测」「测评」；禁用「必买」「闭眼入」等购买承诺。
- **保留作品／IP 名、角色名与必要版本**：厂商、系列和营销赘词过长时删掉即可，不得缩写或截断作品名、角色名。
- **文风与自检**：像真实 UP 主分享喜欢的周边；禁用「最」「第一」「100%」等绝对化表述，不堆砌标签。**删掉商品名自检法**：删掉商品名后若前缀能套到任意商品上（如「XX感拉满！」），必须重写为只有这件商品才成立的自然单句。

#### 共用输出与自检

输出格式：**`B站标题：<单行标题>`**（仅 1 个最终标题，不提供备选列表）。商品交付前核对：作品／IP、角色／商品名、必要版本、是否为自然单句且未堆砌特点、赘词与后缀及删名自检；活动交付前核对类型、名称、时间状态与钩子均获事实支持。

### B站投稿简介规范

投稿简介只写给观众看的产品与活动信息，遵守 [对外文本禁词](#对外文本禁词硬性)；严禁写入内部制作过程、工具参数、文件路径、凭证或调试日志。

- **结构与语气**：默认写 **2–4 行短句**，不强求固定模板：保留完整商品名与核心介绍，挑一个确有依据的优惠点，末尾简短、明确地引导点击「评论区链接」。**商品简介不使用句号**；活动同样保留准确名称与核心看点并引导评论区链接。避免「商品页标注」「具体规则以商品页为准」等客服腔与字段堆叠。普通商品不列价格或规格清单；数码及功能型商品可写经核实的功能卖点与技术参数。
- **优惠表述**：有券可只说「还有优惠券」，不必列可用时间或所有门槛；宝箱／抽奖说「有机会中／抽到」，不得承诺人人中奖；不主动写活动开始日期或时间；未开始活动不得说已生效，可提醒先加入购物车、届时符合条件再享受优惠。用户明确要求保留的文案照做。
- **外链规则**：除非用户明确要求，简介不放素材来源 URL（授权／来源记入 `<edit>/project.md`）。用户要求的外链必须**独占一行**，并在发布后核对平台没有扩大自动链接范围。
- **真实换行（硬性）**：通过 API 或 CLI 发送简介时必须传递真实换行符，**禁止**在单引号参数里写字面量 `\\n`、`\\r\\n` 或其他转义文本。
- **发送前校验**：核对禁词、无字面量反斜杠转义、无路径／凭证标识、无非用户要求的 URL。
- **发布后回读（硬性）**：每次新投稿或编辑后，必须运行 `biliup show <BV>` 回读 `archive.desc`，精确核对文本、真实换行与链接范围。回读不一致时**停止商品挂载、评论等后续发布动作**，修正并再次回读通过后才能继续。

### B站封面交付规范

最终交付必须包含 `<edit>/cover.jpg`（16:9）与 `<edit>/cover-4x3.jpg`（从同一张 16:9 看图选择连续 `crop_center_x` 裁出），**严禁单独生成第二张 4:3**。商品传 `product` 模式（默认调用内置生图工具；无法生成图片时立即停止并告知原因，交付实际使用的完整提示词）；官方漫展海报传 `poster` 模式（注明「使用官方宣传图，未调用生图」）。构图、提示词、保真度、裁切与验收规则仅在 [封面子 skill](skills/bili-cover/SKILL.md) 维护。投稿参数使用 biliup `--cover` + `--cover43`。

---

## B站唯一投稿闸门

仅用户明确要求投稿时执行；制作视频本身不授权投稿、评论或其他发布动作，后置动作需要对应授权。

- **固定分区**：模型手办必须 `--tid 210`（「动画 → 模玩·周边」）；展会视频必须 `--tid 21`（「生活 → 日常」）。

1. **封存参数与哈希**：将最终 `final.mp4`、标题、简介、标签、分区、`cover.jpg`、`cover-4x3.jpg` 及商品参数（如有）写入 `<edit>/submission_preflight.md`，并记录视频与两张封面的 SHA-256；封存后不得替换文件或修改字段。
2. **投稿前逐项校验并记录**：`ffprobe`（可读性、容器、音视频流、编码、时长、分辨率、帧率）；抽查首段、中段、尾段及关键切点；活动按 [主视觉复用审核](references/convention.md#活动选材与主视觉复用审核) 核对代表帧总览；字幕、混音实测响度／真峰值、画面与文案匹配、外部素材相关性、对外文本禁词、标题／简介／标签、两张封面及挑刺审片均无阻塞项。**简介真实换行与链接范围必须在投稿前确认**（投稿后 `show` 回读不能替代投稿前检查）。
3. **仅执行一次上传**：全部通过后才允许执行一次 `biliup upload ...`；执行后即使发现错误也不得自动修正并重投，须停止并向用户说明。
4. **不确定状态禁止重试**：命令超时、断网、进程中断或返回不明确时，严禁重跑上传命令，改用 `biliup list` / `biliup show <BV/AV>` 只读核实；仍无法确认时按已投稿处理。
5. **允许的后置动作**：成功后可执行 `biliup show <BV/AV>` 及已授权的商品挂载／评论；任何需要换视频文件的修正版都属于新的投稿任务。

---

## 任务示例

```text
使用 skill: video-use 任务：制作一个关于「明日香」手办的宣传广告视频，时长 <时长>。
素材在 <素材文件夹> 中。参考声音用 <参考音频.mp3>，
BGM 风格：电音。
```

```text
使用 skill: video-use 任务：制作一个关于「<漫展名称>」的漫展宣传视频，时长 <时长>。
票务链接：<show.bilibili.com 票务详情页链接>。素材在 <素材文件夹> 中（本地素材不足时可用 biliup 票务图片补充）。
参考声音用 <参考音频.mp3>，BGM 风格：<风格>。
```
