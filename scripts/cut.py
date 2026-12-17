#!/usr/bin/env python3
"""cut.py - 多段无损切割 (ffmpeg -c copy).

用法:
  python cut.py -i in.mp4 -o out_dir -s "00:00:05-00:00:15,00:01:00-00:02:00"
  python cut.py -i in.mp4 -o out_dir -s "5-15,60-120" --accurate
"""
import argparse
import os
import subprocess
import sys


def parse_time(s: str) -> float:
    s = s.strip()
    if ":" in s:
        parts = [float(p) for p in s.split(":")]
        while len(parts) < 3:
            parts.insert(0, 0.0)
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    return float(s)


def fmt_time(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    sec = t - h * 3600 - m * 60
    return f"{h:02d}:{m:02d}:{sec:06.3f}"


def parse_segments(spec: str):
    segs = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "-" not in chunk:
            raise SystemExit(f"时间段格式错误(需要 起点-终点): {chunk}")
        a, b = chunk.split("-", 1)
        start, end = parse_time(a), parse_time(b)
        if end <= start:
            raise SystemExit(f"时间段终点必须大于起点: {chunk}")
        segs.append((start, end))
    if not segs:
        raise SystemExit("没有解析到任何时间段")
    return segs


def main():
    ap = argparse.ArgumentParser(description="多段切割视频（默认无损 -c copy）")
    ap.add_argument("-i", "--input", required=True, help="输入视频")
    ap.add_argument("-o", "--out-dir", required=True, help="输出目录")
    ap.add_argument("-s", "--segments", required=True, help='时间段，如 "00:00:05-00:00:15,00:01:00-00:02:00"')
    ap.add_argument("--accurate", action="store_true", help="重编码到帧精确（更慢，切点不吸附关键帧）")
    ap.add_argument("--list", action="store_true", help="只打印计划，不执行")
    args = ap.parse_args()

    if not os.path.isfile(args.input):
        raise SystemExit(f"输入文件不存在: {args.input}")
    segs = parse_segments(args.segments)
    stem = os.path.splitext(os.path.basename(args.input))[0]
    os.makedirs(args.out_dir, exist_ok=True)

    for idx, (start, end) in enumerate(segs, 1):
        out = os.path.join(args.out_dir, f"{stem}_seg{idx:02d}.mp4")
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
        if args.accurate:
            cmd += ["-ss", fmt_time(start), "-i", args.input, "-to", fmt_time(end - start),
                    "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-c:a", "aac", "-b:a", "192k"]
        else:
            # -ss 放在 -i 前：快速 seek；-t 指定时长
            cmd += ["-ss", fmt_time(start), "-i", args.input, "-t", fmt_time(end - start), "-c", "copy"]
        cmd += ["-movflags", "+faststart", out]
        print(f"[{idx}/{len(segs)}] {fmt_time(start)} -> {fmt_time(end)}  =>  {out}")
        if args.list:
            print("   (仅预览: " + " ".join(cmd) + ")")
            continue
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr.strip()[-800:], file=sys.stderr)
            raise SystemExit(f"切割失败: 第 {idx} 段")
    print("完成。")


if __name__ == "__main__":
    main()
