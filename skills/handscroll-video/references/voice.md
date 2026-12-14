# 青年男声与听校

## 音色与本地模型

assets/youth.wav 是《八十七神仙卷》定稿使用的原创合成参考音，配套逐字稿在 assets/youth.txt。声音由 Qwen3-TTS VoiceDesign 生成，风格为约 25 岁的青年男讲解员，清朗、温和、有底气，像在展厅里为身旁的一位朋友讲画。脚本用 Base 模型按这段声音生成新句子。无需另下 VoiceDesign。其他音色可在计划顶层同时指定有权使用的 reference 和准确的 reference_text。

在 Apple Silicon 上沿用 [分镜与命令](production.md) 里的 K 和 P。MLX 需要可用的 Metal 设备。激活装有配音依赖的环境，将 QWEN3_TTS_BASE 设为模型目录的绝对路径。

```sh
V="$(command -v python3.12)"
test -f "${QWEN3_TTS_BASE:?请先设置模型目录}/config.json"
"$V" -B "$K/scripts/narrate.py" "$P/pilot.json"
"$V" -B "$K/scripts/narrate.py" "$P/plan.json"
```

换机器时，用独立 Python 3.12 环境安装 mlx-audio==0.6.10 和 numpy。原项目使用 mlx==0.32.5。将本地 mlx-community/Qwen3-TTS-12Hz-1.7B-Base-4bit 完整目录（含 speech_tokenizer）传给 --model 或 QWEN3_TTS_BASE。技能包不含权重，合成脚本离线运行。没有 MLX 时，可接入已有录音，以每段的 audio 字段指向单声道、24000 Hz、16 位 PCM WAV，全部已有录音时可直接渲染。使用其他生成器需遵循用户的音色和数据处理要求。

## 让声音跟着语义走

- 先按自然句录音，字幕可一口气分两屏。若省略 spoken，脚本会在缺标点的字幕之间补逗号。校字或拆字幕时要保留原 spoken，以免改变配音。
- 例如字幕写“伏魔妙惠金童，立在伞幢下”，停顿落在“金童”之后。称号末尾的“女”“童”听清再过。注意麈尾 zhǔ、伞幢 chuáng、弹拨 tán、盛在 chéng、凭几 jī。仅在实际听错的句子里试同音替代或重新断句，字幕保持正字。
- 默认每批 5 句。内存紧时传 --batch 1，挑句试配用 --only 后接一个或多个 id。重录时只增加目标段的整数 take，保留旧文件以便切回。缓存依据 id、读稿、参考声和 take 匹配。更换模型权重时换新 --cache。修改后的音频要重新生成时间线。
- 默认只轻缓处理快于每秒 4.3 汉字的合成段落，最低 0.91 倍速。target_cps 设为 0 可关闭。录音默认保留原速。默认为同标签段间 0.42 秒，换标签 0.98 秒，换章 1.18 秒。听感急时优先在自然句间留白。检查首尾字、喘气、喷麦、重复和音色跳变，必要时仅重录问题段。
- 每条字幕尽量 12–21 字。自动切分是估计，切点不合语气时用 cuts 手调。独立听校可用 render.py 的 --audio-only。

## 可选的全片筛查

有 sherpa-onnx、scipy、numpy、pypinyin 和中文 Paraformer 的 model.int8.onnx、tokens.txt 时，用下列命令检查实际混音。将 ASR_DIR 设为识别模型目录，使用装有听校依赖的解释器。

```sh
python3.12 -B "$K/scripts/check_speech.py" "$P/film-01" --asr "${ASR_DIR:?请先设置识别模型目录}"
ffmpeg -v info -i "$P/film-01/voice.m4a" -af ebur128=peak=true -f null - 2>&1 | tail -14
```

listen.json 按段列出转写、时码和需回听标记。脚本比较无声调拼音并筛查异常语速，无法判定声调、气口或韵律。逐条回听标记、所有生僻称号和重录接缝，随机听开中末段。不要用自动识别结果覆写原文。参考原片约 −16.6 LUFS、峰值约 −1.6 dB，按实际平台和听感调整。

voice.wav 保留压缩与限幅前的混音。播放版 voice.m4a 和视频复用同一条 AAC 音轨，沿用原片的低切、轻压缩与限幅。评估响度时以播放版为准。
