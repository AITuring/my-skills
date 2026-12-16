# 有总览的平面作品初稿

脚本以第一张照片的完整取景作为输出范围，其他分图直接与它配准。总览同时作为低权重兜底，超出取景的局部会被裁掉。总览缺画、反光、带水印或分辨率过低时先换参考方案。不要把用户用来对比的成片混进原片。

在独立 Python 环境中准备 numpy、opencv-python-headless、Pillow、tifffile 和 imagecodecs。RAW 另需 rawpy。JPG 导出需 PATH 中有支持 ICC 的 libjpeg-turbo cjpeg 与 djpeg。使用 Python 3.11 或更新版本。脚本目录相对本技能根目录。工作和成片目录都必须尚不存在，失败重试用新目录。

```sh
python3 scripts/mosaic.py plan work/run1 overview.jpg left.NEF right.NEF
# 检查 work/run1/plan.json 和对应细节，必要时调整变换
python3 scripts/mosaic.py render work/run1 outputs/proof --amount 0
python3 scripts/mosaic.py render work/run1 outputs/sharp --amount 0.8
```

- 每张输入只选一个版本。支持 LibRaw 能解码的相机原片、8 位 RGB JPG 或 PNG。RAW 用相机白平衡、关闭自动提亮，转 16 位 sRGB。无配置文件的 RGB 输入按 sRGB 处理。混用机内 JPG 与 RAW 前检查色调是否一致。曝光差异大时先做线性曝光匹配，脚本未做光照均衡。
- 需要四角矫正时给 plan 追加 `--quad 80 40 1960 60 1950 1410 75 1390 --aspect 1.4`。替换成旋正后总览的左上、右上、右下、左下像素坐标，以及对应实体的宽高比。只选画心四角会裁掉装裱。省略比例时用对边平均长度估计，无法据此推断真实长宽比。
- 预览只用于 SIFT 与 RANSAC。缓存每张照片约需宽×高×6 字节。原图解码和特征提取需容纳单帧，渲染阶段用内存映射和带 64 像素外圈的 1024 分块。按总览画幅及分图中心局部采样密度中位数定尺寸。极端特写或不同尺度混拍请另求分区密度。工作盘另留母版、JPEG 和试算余量。
- plan.json 中 matrix 将已旋正的原片像素中心映射到最终画布。逐帧查看内点分布、area、density、p90_reference_px 和按中位密度粗估的 p90_canvas_px_estimate。警告只作排查线索。检查同一墨线两侧的真实偏移，不能只看内点数。低清总览放大十倍会把一像素偏移放大约十倍。偏差大时改用相邻原片约束并局部配准。可提供新的 matrix、width、height 和每帧可选的正权重 weight。保留原计划供回退。
- render 使用反向透视映射、边缘羽化和局部带通能量加权。总览参与时没有空洞也可能只有低清覆盖。先检查高密度素材的独立覆盖。锐度权重可能偏爱噪声、反光、密绢纹。光线或焦点差异大时按重建说明改造。此脚本未自动解镜头参数、全局束调、稠密光流、Bayer 滴注或真多帧超分。
- `--amount` 范围 0 到 1，仅控制亮度精修。0 为未增强基线。JPEG 以质量 99、4:4:4 编码。任一边超过 65500 时用 `--tiff-only` 保留全尺寸母版，另出编号分片及总览。不要静默缩小母版。
- master.tif、full.jpg、srgb.icc 和 tiles.sha256 只在相应模式下产生。散列按行优先，针对解压后裁掉边缘填充的原生 uint16 RGB 字节，不能当作整个 TIFF 文件的散列。失败后不要发布 .part 文件。转交前检查真实裁片，工作缓存含私人图像，不提交到技能仓库。
