# B 版口播与字幕

随包的 [b.wav](../assets/b.wav) 是原项目选定的 Qwen3-TTS VoiceDesign 合成参考音，[b.txt](../assets/b.txt) 是录音原文。它保留了早期试音中的“往家走”，请勿为迁就后来的文案改动逐字稿。新稿依据眼前画面另写。

本次 VoiceDesign 的种子为 721，temperature 0.71，top_k 45，top_p 0.94。原始指令如下。

> 日常对话的真实录音。三十出头的江浙男性，说流利普通话，中音，声音略干，质感粗糙一点，说话节奏利落。随口给旁边人讲解画里的东西，口气平常，话说得很连贯。

复用时直接用 Base 和参考音。脚本逐段生成，temperature 0.63，top_k 45，top_p 0.94，不整体降速。音色可复用，措辞和随机种子变化会影响节奏。

## 运行

在工程目录把 SKILL 指向本技能绝对路径。检查计划、混已有音频只需 Python 3.10+ 与 NumPy。生成新声音还需能使用 Metal 的 Apple Silicon、本地 MLX 版 Qwen3-TTS Base 和 mlx-audio（实测 0.6.10）。脚本离线运行，不自动下载模型。没有模型时可将已有录音转为单声道 24 kHz PCM16 WAV，给每段写 audio 相对路径。

```sh
cp "$SKILL/assets/narration.json" draft.json
# 编辑 draft.json 并设置 QWEN3_TTS_BASE 为本地 Base 模型目录
python3 "$SKILL/scripts/voice.py" draft.json mix --check
python3 "$SKILL/scripts/voice.py" draft.json mix --only pasture
python3 "$SKILL/scripts/voice.py" draft.json mix
```

- 样例的 pasture 是段落 id。--only 只准备选中的原始录音，试听后用同一个输出目录运行完整命令。结果有 takes 逐段缓存、voice.wav、voice.srt 和 timeline.json。混音会重写这三个文件，留存定稿时先备份。模型路径、参考音、spoken 和 take 决定缓存，改字幕不重录。要换一次读法就只增加该段 take 整数。--check 检查结构，无法代替听校。
- gap 是句后秒数。默认收短合成句中超过约 250 毫秒的静音，保留约 200 毫秒。刻意停顿可设 tighten 为 false。外部录音默认保留内部静音。more 是后续字幕的 [相对秒数, 字幕] 列表，时间从处理后的该句开头算。首句前留 0.15 秒。按新生成的声音重新听校这些偏移，脚本只算句级时间。
- 保持画名、展名和人名完整。把“先看秋郊归牧图”连读，“禹玉是夏圭的字”中间不插逗号。若模型误读，可只在 spoken 里用“斜斜的”提示轻声 de，或“快到倦尾了”提示 juàn。caption 和交付的书面稿仍写“斜斜地”“快到卷尾了”。
- 在上下文里回听前后两句。查虚声、颤音、机械重音、漏字、吞音和音量突变。有问题先改断句或局部换 take，再核对更新时间线。字幕换行不要求声音停顿。字幕、画面与章节同步平移，保留已确认的镜头和声音。
