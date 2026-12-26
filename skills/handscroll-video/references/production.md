# 分镜与命令

## 片尾检查

通用脚本用 scripts/endcard.py 生成居中图文，单独计算静音片尾，保留末句时长。导出后自动解码最后一帧并比对。定制片也要在最终封装后用 closing_card 和 check_last_frame 复核，另查最后 2 秒有无漏帧或重复。不要用最短音轨截断画面。

## 素材配置

本机固定目录为 `~/.config/handscroll-video/`，存放 `watermark.png`、`zq.ttf`（朱雀仿宋）、`life2.wav`。素材单独保管，不上传到仓库。通用脚本自动读取。换机先配置这三项，或在计划中显式指定用户认可的对应路径。已有全套定稿录音时直接用各段 audio。样例沿用相同规则。定制渲染器也须执行 SKILL.md 的视频必备项。

## 环境

将 K 设为当前 SKILL.md 所在的绝对路径，P 设为本次工程目录。以下命令采用已安装位置。在工程内执行，脚本不需要向技能目录写入文件。

```sh
K="${CODEX_HOME:-$HOME/.codex}/skills/handscroll-video"
P="$PWD"
```

渲染需 Python 3.12、numpy、opencv-python-headless、Pillow、中文字体和 PATH 内的 ffmpeg、ffprobe（含 libx264 和 AAC）。其他机器可建独立虚拟环境。合成与可选听校的依赖见 [配音](voice.md)。在已安装依赖的环境中检查渲染工具。

```sh
python3.12 -B -c 'import cv2,numpy,PIL'
```

## 计划

从 assets/example.json 复制到工程的 plan.json。例子基于 30000×2126 的《朝元仙仗图》局部，仅作坐标和语法示范，画作另备。所有素材路径相对计划文件或用绝对路径。执行前替换示例内容。

| 字段 | 用法 |
|---|---|
| image | 无字、方向正确、已处理色彩的高清图。单独音频可省略 |
| direction / bounds | rtl 默认，或 ltr。bounds 为本次扫描的左右界 [0,1]，默认全卷。样例 [0.93,1] 只走最右 7%，做全卷时移除 |
| watermark / opacity | 必需的透明 PNG，默认 watermark.png，完整图文跨画区平滑移动，默认乘 0.23 |
| font / label_font | 字幕和标注必用指定字体，默认均为朱雀仿宋 zq.ttf，缺失停止 |
| tail / target_cps | 正文末尾停留秒数，默认 1.6。视频另加固定 2 秒黑底居中 Logo，tail 为 0 也保留。配音处理见 voice.md |
| shots | 按播放顺序排列。每段对应一份录音，可含多条字幕 |
| id / at / captions | 必填。唯一英文、数字、下划线或连字符标识。at 为全图 [x/原宽,y/原高]，原点左上。captions 为非空的单行字幕数组。仅配音可给 at 填 [0.5,0.5] |
| spoken / take / audio | 完整读稿、重录编号、指定本地 WAV，见 voice.md |
| label / number / offset | 可选标签、序号及相对指向点的偏移 [水平占屏宽,垂直占画区高]，向右向下为正。省略 label 则无标注。用冠旁或器物边缘作锚点，避开五官和原题字 |
| center / zoom / focus | center 为常态镜头中心的全图横坐标比例，默认取 at 的 x。zoom 默认 1，常用 1.3–1.8。focus 为特写中心的全图坐标比例，默认同 at。片段内自动推近、退回 |
| chapter / gap / cuts | 在本段开启有名称的新章节。gap 是段前静音秒数。cuts 是与本段处理后声音起点相对的字幕切换秒数，长度为字幕数减一。默认按文字长度和低能量处自动切分 |
| ink | 可选。按字幕点亮实拍墨迹或印泥，支持同句跨行、定镜和跟随镜头，见[书迹逐句高亮](ink.md) |
| notes | 供校勘使用的出处、置信度、修订说明，不进入成片 |

举例，横坐标 15000、原宽 30000，则 x 为 0.5。截取局部试片仍用全图坐标。估计可视宽占全卷比例为 1080×原高÷(1406×原宽)。两点超出一屏，需另做宽景插镜或缩小画幅，不要用 zoom 放大。多段横坐标有回跳时，用 center 平滑路线，让 at 仍指向人物。检查程序输出的过快、逆行和标签离屏警告。长卷两端也要有内容或足够停留，避免最后一秒扫过空白。

## 执行

先配音。样片用同目录的 pilot.json，仅保留连续几段，并把 bounds 设为包含这些目标和左右余量的范围，至少能放一屏。全片用 plan.json。用新的输出目录，自动复用计划目录下的 speech，也可以两脚本均传 --cache 指向同一目录。

```sh
python3.12 -B "$K/scripts/render.py" "$P/pilot.json" "$P/preview-01" --width 540
python3.12 -B "$K/scripts/render.py" "$P/plan.json" "$P/film-01"
ffprobe -v error -show_entries stream=codec_name,width,height,duration,nb_frames:chapter=start_time,end_time -of compact "$P/film-01/film.mp4"
```

只做配音时加 --audio-only。生成 voice.wav、voice.m4a、subtitles.srt、timeline.json 和 chapters.txt，视频另有 film.mp4，导出后脚本会完整解码音视频。以 timeline.json 的起止时间检查字幕和镜头，检查独立音轨与 MP4 的时差在一帧内。字幕默认中心高 1470/1728，按目标平台实测遮挡；过长时按语义拆分。试片看清后再跑全分辨率。

现有项目只换音色时，从原定稿导入文案及镜头映射，重算每段时长，复用原项目设计。通用脚本提供基础运镜和标注，无法自动重建定制卡片或从压制成片恢复干净底图。
