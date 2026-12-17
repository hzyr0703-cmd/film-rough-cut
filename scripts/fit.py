#!/usr/bin/env python3
"""fit.py - 竖屏适配（9:16 等）。

模式:
  crop : 裁掉多余画面，主体保在其中（--focus 控制 0..1 的裁切位置）
  pad  : 不裁画面，模糊放大底 + 居中前景填充到目标比例

用法:
  python fit.py -i in.mp4 -o out.mp4 --mode crop --focus 0.5
  python fit.py -i in.mp4 -o out.mp4 --mode pad --size 1080x1920
"""
import argparse
import os
import subprocess
import sys


def parse_size(s: str):
    w, h = s.lower().split("x")
    return int(w), int(h)


def main():
    ap = argparse.ArgumentParser(description="竖屏/比例适配")
    ap.add_argument("-i", "--input", required=True)
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--ratio", default="9:16", help="目标比例 (默认 9:16)")
    ap.add_argument("--size", default="", help="目标输出尺寸，如 1080x1920；默认按比例与 1080 宽推断")
    ap.add_argument("--mode", choices=["crop", "pad"], default="crop")
    ap.add_argument("--focus", type=float, default=0.5, help="crop 模式的焦点 0(左/上)~1(右/下)，默认 0.5")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="fast")
    ap.add_argument("--no-audio", action="store_true", help="丢弃音轨")
    args = ap.parse_args()

    if not os.path.isfile(args.input):
        raise SystemExit(f"输入不存在: {args.input}")
    rw, rh = [int(x) for x in args.ratio.split(":")]
    if args.size:
        ow, oh = parse_size(args.size)
    else:
        if rw <= rh:
            ow, oh = 1080, round(1080 * rh / rw / 2) * 2
        else:
            oh, ow = 1080, round(1080 * rw / rh / 2) * 2
    ot = rw / rh
    f = max(0.0, min(1.0, args.focus))
    # 颜色统一：bt709 limited（避免 full-range / P3 素材过饱和）
    color_tail = f"scale={ow}:{oh}:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1"

    if args.mode == "crop":
        # 在源尺寸上按目标比例裁最大区域，再用 focus 定位
        crop_expr = f"crop=w='min(iw\\,ih*{ot})':h='min(ih\\,iw/{ot})':x='(iw-ow)*{f}':y='(ih-oh)*{f}'"
        vf = f"crop=min(iw\\,ih*{ot}):min(ih\\,iw/{ot}):(iw-min(iw\\,ih*{ot}))*{f}:(ih-min(ih\\,iw/{ot}))*{f},{color_tail}"
    else:
        # 模糊底 + 前景
        vf = (
            f"split=2[bg][fg];"
            f"[bg]scale={ow}:{oh}:force_original_aspect_ratio=increase,crop={ow}:{oh},boxblur=24:2,eq=brightness=-0.05[bgb];"
            f"[fg]scale={ow}:{oh}:force_original_aspect_ratio=decrease:out_color_matrix=bt709:out_range=tv[fgs];"
            f"[bgb][fgs]overlay=(W-w)/2:(H-h)/2,{color_tail}"
        )

    out_dir = os.path.dirname(os.path.abspath(args.output))
    os.makedirs(out_dir, exist_ok=True)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", args.input,
           "-vf", vf, "-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf),
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    if args.no_audio:
        cmd += ["-an"]
    else:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    cmd += ["-movflags", "+faststart", args.output]
    print(f"[{args.mode}] {args.ratio} -> {ow}x{oh}  {args.output}")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr.strip()[-1000:], file=sys.stderr)
        raise SystemExit("fit 处理失败")
    print("完成。")


if __name__ == "__main__":
    main()
