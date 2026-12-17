#!/usr/bin/env python3
"""silence.py - 按音频能量去掉停顿/空白，不需要转写或字幕。

流程:
  1. ffmpeg silencedetect 找静音段 (noise 阈值 + 最短时长)
  2. 保留段 = 总时长 - 静音段，每段前后各留 pad 秒
  3. 每段重编码成临时小片段，concat 成一个输出

用法:
  python silence.py -i in.mp4 -o out.mp4
  python silence.py -i in.mp4 -o out.mp4 --noise -30dB --min-silence 0.5 --pad 0.1
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile


def probe_duration(path: str) -> float:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise SystemExit(f"无法读取时长: {path}")


def detect_silences(path: str, noise: str, min_silence: float):
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", path,
           "-af", f"silencedetect=noise={noise}:d={min_silence}", "-f", "null", "-"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    log = r.stderr
    starts = [float(m) for m in re.findall(r"silence_start:\s*([0-9.]+)", log)]
    ends = [float(m) for m in re.findall(r"silence_end:\s*([0-9.]+)", log)]
    sil = []
    for i, s in enumerate(starts):
        e = ends[i] if i < len(ends) else None
        sil.append((s, e))
    return sil


def main():
    ap = argparse.ArgumentParser(description="按音频能量去停顿（无字幕、无转写）")
    ap.add_argument("-i", "--input", required=True)
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--noise", default="-35dB", help="静音阈值 (默认 -35dB)")
    ap.add_argument("--min-silence", type=float, default=0.65, help="最短静音时长/秒 (默认 0.65)")
    ap.add_argument("--pad", type=float, default=0.12, help="保留段前后安全余量/秒 (默认 0.12)")
    ap.add_argument("--dry-run", action="store_true", help="只打印保留段，不实际输出")
    args = ap.parse_args()

    if not os.path.isfile(args.input):
        raise SystemExit(f"输入文件不存在: {args.input}")
    dur = probe_duration(args.input)
    silences = detect_silences(args.input, args.noise, args.min_silence)
    if not silences:
        print("未检测到符合条件的静音段，原样复制输出。")
        if not args.dry_run:
            shutil.copy2(args.input, args.output)
        return

    # 保留段：从静音之间的空隙构造
    keeps = []
    cursor = 0.0
    for s, e in silences:
        if e is None:
            e = dur
        if s - cursor > 0.05:
            keeps.append((cursor, s))
        cursor = max(cursor, e)
    if dur - cursor > 0.05:
        keeps.append((cursor, dur))

    # 加 pad 并合并重叠
    padded = []
    for a, b in keeps:
        a2, b2 = max(0.0, a - args.pad), min(dur, b + args.pad)
        if padded and a2 <= padded[-1][1]:
            padded[-1] = (padded[-1][0], max(padded[-1][1], b2))
        else:
            padded.append((a2, b2))

    print(f"检测到 {len(silences)} 处静音，保留 {len(padded)} 段：")
    for a, b in padded:
        print(f"  {a:8.2f}s -> {b:8.2f}s  ({b - a:.2f}s)")
    if args.dry_run:
        return

    out_dir = os.path.dirname(os.path.abspath(args.output))
    os.makedirs(out_dir, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="silence_")
    try:
        parts = []
        for idx, (a, b) in enumerate(padded):
            p = os.path.join(tmp, f"part{idx:03d}.mp4")
            cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                   "-ss", f"{a:.3f}", "-i", args.input, "-t", f"{b - a:.3f}",
                   "-c:v", "libx264", "-preset", "fast", "-crf", "18",
                   "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", p]
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0:
                print(r.stderr.strip()[-600:], file=sys.stderr)
                raise SystemExit(f"第 {idx + 1} 段处理失败")
            parts.append(p)
        lst = os.path.join(tmp, "list.txt")
        with open(lst, "w", encoding="utf-8") as f:
            for p in parts:
                f.write("file '" + p.replace("\\", "/") + "'\n")
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
               "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy",
               "-movflags", "+faststart", args.output]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr.strip()[-800:], file=sys.stderr)
            raise SystemExit("拼接保留段失败")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"输出: {args.output}")


if __name__ == "__main__":
    main()
