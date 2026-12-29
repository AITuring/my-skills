# My Skills

册页解说与海报、长卷导览、画作拼接与验收和界面设计工具集。每个技能都是 [skills](skills) 下的独立目录。

## 书画与影像

| 技能 | 用途 |
| --- | --- |
| [album-leaf-studio](skills/album-leaf-studio/SKILL.md) | 为册页写看画文案，复用 B 版自然男声生成旁白与字幕，制作单幅竖题海报和双画竖屏封面 |
| [handscroll-video](skills/handscroll-video/SKILL.md) | 将长卷制作成竖屏导览，随讲解移动镜头、标注人物、推近细节、高亮书法笔画与印章，导出视频、配音与字幕 |
| [artwork-stitch](skills/artwork-stitch/SKILL.md) | 跨盘找片、拼接画心与全卷、精修对比，外盘保留 JPG、16 位 TIFF 和拼接记录，按授权整理原片 |
| [artwork-mosaic-validation](skills/artwork-mosaic-validation/SKILL.md) | 在 raw-editor 项目中检查素材完整性、拼接质量、重复运行的一致性与实际画面 |
| [exhibit-label-photo-renaming](skills/exhibit-label-photo-renaming/SKILL.md) | 根据展牌、相邻照片和馆方记录，为博物馆照片生成有证据支持的文件名 |
| [raw-editor-focus-stack-diagnosis](skills/raw-editor-focus-stack-diagnosis/SKILL.md) | 用真实素材定位 raw-editor 焦点堆栈拼接失败、裁切和模糊问题 |

## 本地项目验证

| 技能 | 用途 |
| --- | --- |
| [museum-docker-runtime-verify](skills/museum-docker-runtime-verify/SKILL.md) | 在实际运行的 Compose 服务中验证 museum-image-AI 的后端或页面修复 |

例如，向 Codex 提出下面的请求。

> 用 $artwork-stitch 低负载拼接这组书画原片，保留装裱和细绢纹，对比未增强版与 V6 风格，交付原尺寸 BigTIFF 和 JPG。

> 用 $album-leaf-studio 给两幅册页分别写解说，用 B 版声音配音，再做一张 10∶16 竖版封面。

册页技能内含合成参考音及逐字稿。可单独使用[配音脚本](skills/album-leaf-studio/references/voice.md)或[海报脚本](skills/album-leaf-studio/references/poster.md)，原画、字体和模型权重自备。

> 用 $handscroll-video 把这幅长卷做成从右向左缓慢展开的竖屏导览。用青年男声，先做一段带字幕和人物标注的样片。

长卷技能附有 [分镜样例](skills/handscroll-video/assets/example.json)、[渲染说明](skills/handscroll-video/references/production.md)、[书迹逐句高亮](skills/handscroll-video/references/ink.md) 和 [配音与听校说明](skills/handscroll-video/references/voice.md)。内含合成青年男声的短参考音和逐字稿。原画、水印、字体及模型权重需自备。可直接使用已有录音。

## 界面设计

21 个设计技能来自 [Impeccable](https://github.com/pbakaus/impeccable/tree/e818c14ff11b55054ba917e8cacb74b8c3cbafd5/.claude/skills)。本仓库保存本机安装版本，20 份技能的元数据使用 `user-invocable` 拼写。建议一起保留 `frontend-design` 和 `teach-impeccable`，其他设计技能会引用它们。

| 任务 | 技能 |
| --- | --- |
| 设计原则与项目背景 | `frontend-design`、`teach-impeccable` |
| 评估与改进 | `audit`、`critique`、`polish`、`harden`、`optimize` |
| 布局与系统 | `adapt`、`arrange`、`extract`、`normalize`、`typeset` |
| 视觉与动效 | `animate`、`bolder`、`colorize`、`delight`、`overdrive`、`quieter` |
| 内容与引导 | `clarify`、`distill`、`onboard` |

第三方设计技能的 [Apache 2.0 许可](third-party/impeccable/LICENSE) 和 [版权声明](third-party/impeccable/NOTICE.md) 随仓库保留。

## 在 Codex 中使用

克隆仓库后，在仓库根目录运行以下命令安装长卷技能。已有同名目录时先对照本地修改。安装其他技能时替换目录名即可。

```sh
dest="${CODEX_HOME:-$HOME/.codex}/skills"
mkdir -p "$dest"
test ! -e "$dest/handscroll-video" && cp -R skills/handscroll-video "$dest/"
```

在新会话中输入 `$handscroll-video` 调用。
