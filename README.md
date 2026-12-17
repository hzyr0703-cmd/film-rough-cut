# film-rough-cut

> ffmpeg 本地粗剪五件套。纯本地、免费、无 API key、不出字幕，素材不上传任何云端。

## 五条命令

| 脚本 | 作用 |
|---|---|
| `scripts/cut.py` | 多段无损切割（`-c copy`） |
| `scripts/silence.py` | 按音频能量去停顿，不需要转写、不放字幕 |
| `scripts/join.py` | 多段拼接与交叉淡化转场 |
| `scripts/scenes.py` | 场景切点检测与高光片段 |
| `scripts/fit.py` | 竖屏 9:16 裁切 / 补边 |

用法与参数见 `SKILL.md` 的「五条命令速查」。

## 依赖

`ffmpeg` / `ffprobe` 在 PATH，Python 3 标准库，无第三方依赖。

## 输出约定

中间产物放 `tmp/rough-cut/`，成品放 `output/YYYY-MM-DD/`（已 gitignore）。
