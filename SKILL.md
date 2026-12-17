---
name: film-rough-cut
description: "ffmpeg 本地粗剪五件套：多段无损切割（cut.py）、按音量去停顿不放字幕（silence.py）、多段拼接与交叉淡化（join.py）、场景切点检测（scenes.py）、竖屏 9:16 裁切/补边（fit.py）。素材全程本地处理，不上传任何云端服务。触发：粗剪、切段、去停顿、去掉空白、合并素材、拼接视频、转场、找切点、高光片段、竖屏裁切、9:16、横转竖。"
---

# film-rough-cut · ffmpeg 粗剪五件套

纯本地、免费、无 API key。适用于「拍了一堆素材要粗剪成一条能看的片子、不要字幕」这类活。

## 本机环境（实测 2026-12-16）

- `ffmpeg` / `ffprobe` **已在 PATH**（`ffmpeg 9.1-full_build`），直接调用命令名即可，不需要写全路径。
- Python 3.13 在 PATH；脚本只用标准库。
- 中间产物放任务目录 `tmp/rough-cut/`，成品放 `output/YYYY-MM-DD/`。

## 五条命令速查

设 `S=C:/Users/Administrator/.codex/skills/film-rough-cut/scripts`，按需把 `python` 换成 `py -3`。

| 需求 | 命令 |
|---|---|
| 从一条素材切出几段（无损） | `python $S/cut.py -i in.mp4 -o out_dir -s "00:00:05-00:00:15,00:01:00-00:02:00"` |
| 自动剪掉停顿/空白（无字幕） | `python $S/silence.py -i in.mp4 -o out.mp4` |
| 多条素材拼成一条 | `python $S/join.py -i a.mp4,b.mp4 -o merged.mp4` |
| 带 0.4s 交叉淡化拼接 | `python $S/join.py -i a.mp4,b.mp4 -o merged.mp4 --xfade 0.4` |
| 找镜头切点（换镜头时刻） | `python $S/scenes.py -i in.mp4 -o scenes.json` |
| 横屏转 9:16 竖屏（裁切保主体） | `python $S/fit.py -i in.mp4 -o out.mp4 --mode crop --focus 0.5` |
| 横屏转 9:16（不裁，模糊底补边） | `python $S/fit.py -i in.mp4 -o out.mp4 --mode pad` |

## 参数要点

### cut.py · 多段无损切
- `-s/--segments`：逗号分隔的 `起点-终点`，时间格式 `HH:MM:SS(.ms)` 或秒数。`-c copy` 不重编码，**切点会吸附到最近关键帧**（快、无损，适合粗剪）；要帧精确就加 `--accurate` 重编码。
- 输出命名 `<原文件名>_seg01.mp4`、`_seg02.mp4`…
- `--list` 只打印时段不执行。

### silence.py · 按音频能量去停顿
- 先用 `ffmpeg -af silencedetect` 检测静音段，再保留「有声音的段」并拼起来。**不需要转写、不需要字幕、不依赖任何模型**。
- `--noise`：静音阈值，默认 `-35dB`（人声小/环境吵可调到 `-30dB` 或 `-42dB`）。
- `--min-silence`：多长的静音才开始剪，默认 `0.65` 秒（低于这个不动，避免把句间呼吸剪碎）。
- `--pad`：每个保留段前后各留的安全余量，默认 `0.12` 秒（防止吞字）。
- 因为切完要拼接，输出为重编码（x264 crf18 + aac），不是无损坏。
- 报错/检测不到静音时：原样保留并在输出里提示，不生成空文件。

### join.py · 拼接 / 交叉转场
- 默认：`concat` 分离器 + `-c copy`（同参数素材最快、无损）。
- 素材参数不一致（分辨率/帧率/编码不同）时会失败，此时加 `--reencode`：统一成第一条的宽高、30fps、x264 crf18 + aac。
- `--xfade 0.4`：视频 `xfade` + 音频 `acrossfade` 链式交叉淡化；自动走重编码路线，按第一条宽高统一尺寸。

### scenes.py · 场景切点
- `--threshold`：`select='gt(scene,T)'` 阈值，默认 `0.30`（0.2 更敏感，0.45 更保守）。默认 `--threshold 0.30` 对手机素材偏灵敏，可用 0.35。
- 输出 JSON：`{input, duration, threshold, cuts:[{t, hms}]}`，终端同时打印可读清单。可加 `--contact` 顺便出切点缩略图联系表（需要 ffmpeg）。

### fit.py · 竖屏适配
- `--ratio`：默认 `9:16`。`--mode crop` 居中裁剪（`--focus 0..1` 控制水平/垂直焦点，0.5 居中）；`--mode pad` 不裁画面，用模糊放大底 + 居中前景填充，避免黑边。
- 输出统一 `1080x1920`、`yuv420p`、bt709 标记、x264 crf18 + aac。

## 本机素材色彩陷阱（重要）

iPhone live 素材是 `1920x1440` 存储 + rotation -90，**`yuvj420p` 全范围 + Display-P3**。若不经转码直接出片，金饰过饱和、肤色偏红。凡涉及「live 素材 → 成片」的转码，必须在滤镜里显式做：

```
scale=out_color_matrix=bt709, format=yuv420p, scale=in_range=full:out_range=limited
```

`fit.py` 默认已按 bt709 limited 输出；`cut.py -c copy` 不改编码所以不会触发该问题（但也不会修正源素材）。

## 不做什么

- 不做字幕、不转写（用户 2026-11 明确：粗剪不用字幕）。
- 不上传任何素材；不调用云端模型。
- 不删除源文件；所有产物写入 `-o` 指定路径。
