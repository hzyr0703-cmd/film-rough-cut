#!/usr/bin/env python3
"""scenes.py - 找镜头切点（换镜头时刻）。

用法:
  python scenes.py -i in.mp4 -o scenes.json
  python scenes.py -i in.mp4 --threshold 0.3 --contact tmp/contact.jpg
"""
import argparse
import json
import os
import re
import subprocess
import sys


def hms(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t - h * 3600 - m * 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


def main():
    ap = argparse.ArgumentParser(description="检测视频镜头切点")
    ap.add_argument("-i", "--input", required=True)
    ap.add_argument("-o", "--output", default="", help="输出 JSON 路径（可选）")
    ap.add_argument("--threshold", type=float, default=0.30, help="场景变化阈值 0.1~0.9 (默认 0.30)")
    ap.add_argument("--contact", default="", help="可选：输出切点缩略图联系表 jpg")
    args = ap.parse_args()

    if not os.path.isfile(args.input):
        raise SystemExit(f"输入不存在: {args.input}")
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", args.input,
           "-vf", f"select='gt(scene,{args.threshold})',showinfo", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    log = r.stderr
    cuts = []
    for m in re.finditer(r"pts_time:([0-9.]+)", log):
        t = float(m.group(1))
        if not cuts or t - cuts[-1] > 0.05:
            cuts.append(t)

    dur = None
    dm = re.search(r"Duration:\s*(\d+):(\d+):([0-9.]+)", log)
    if dm:
        dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3))

    data = {
        "input": os.path.abspath(args.input),
        "duration": dur,
        "threshold": args.threshold,
        "cuts": [{"t": round(t, 3), "hms": hms(t)} for t in cuts],
    }
    print(f"时长: {dur if dur else '?'}s  阈值: {args.threshold}  切点: {len(cuts)} 个")
    for c in data["cuts"]:
        print(f"  {c['hms']}")
    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print("已写入:", args.output)

    if args.contact and cuts:
        # 每个切点后 0.2s 取一帧，拼成网格联系表
        os.makedirs(os.path.dirname(os.path.abspath(args.contact)), exist_ok=True)
        times = [min((c if dur is None else min(c + 0.2, max(0, dur - 0.05))), 1e9) for c in cuts]
        n = len(times)
        cols = min(4, n)
        rows = (n + cols - 1) // cols
        expr = "+".join(f"between(t,{t - 0.02:.3f},{t + 0.02:.3f})" for t in times[:12])
        vf = (f"select='{expr}',scale=320:-1,tile={min(cols, 4)}x{rows}")
        cmd2 = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", args.input,
                "-vf", vf, "-frames:v", "1", "-q:v", "3", args.contact]
        r2 = subprocess.run(cmd2, capture_output=True, text=True)
        if r2.returncode == 0 and os.path.exists(args.contact):
            print("联系表:", args.contact)
        else:
            print("联系表生成失败（可忽略）:", r2.stderr.strip()[-200:], file=sys.stderr)


if __name__ == "__main__":
    main()
