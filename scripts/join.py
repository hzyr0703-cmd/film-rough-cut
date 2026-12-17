#!/usr/bin/env python3
"""join.py - 拼接多条视频；可选交叉淡化转场。

用法:
  python join.py -i a.mp4,b.mp4 -o merged.mp4                 # 同参数，无损 concat
  python join.py -i a.mp4,b.mp4 -o merged.mp4 --reencode      # 参数不一致时统一重编码
  python join.py -i a.mp4,b.mp4 -o merged.mp4 --xfade 0.4     # 0.4s 交叉淡化
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile


def probe(path: str):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", path],
        capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"ffprobe 失败: {path}")
    data = json.loads(r.stdout)
    vs = [s for s in data["streams"] if s.get("codec_type") == "video"]
    if not vs:
        raise SystemExit(f"没有视频流: {path}")
    v = vs[0]
    return {
        "w": int(v["width"]), "h": int(v["height"]),
        "duration": float(data["format"].get("duration", 0)),
    }


def main():
    ap = argparse.ArgumentParser(description="拼接多条视频")
    ap.add_argument("-i", "--inputs", required=True, help="逗号分隔的输入视频，按顺序")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--reencode", action="store_true", help="统一分辨率/帧率重编码后拼接")
    ap.add_argument("--xfade", type=float, default=0.0, help="相邻片段交叉淡化秒数(自动重编码)")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--crf", type=int, default=18)
    args = ap.parse_args()

    files = [p.strip() for p in args.inputs.split(",") if p.strip()]
    if len(files) < 2:
        raise SystemExit("至少需要两条输入视频")
    for f in files:
        if not os.path.isfile(f):
            raise SystemExit(f"输入不存在: {f}")
    infos = [probe(f) for f in files]
    w, h = infos[0]["w"], infos[0]["h"]
    out_dir = os.path.dirname(os.path.abspath(args.output))
    os.makedirs(out_dir, exist_ok=True)

    if args.xfade > 0:
        # 链式 xfade + acrossfade；先把每路统一成同一套 分辨率/帧率/像素格式/音频参数
        fc = []
        for i in range(len(files)):
            fc.append(
                f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={args.fps},format=yuv420p,settb=AVTB[v{i}]")
            fc.append(f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]")
        last_v, last_a = "v0", "a0"
        offset = infos[0]["duration"]
        for i in range(1, len(files)):
            ov = f"vx{i}"
            oa = f"ax{i}"
            fc.append(f"[{last_v}][v{i}]xfade=transition=fade:duration={args.xfade}:offset={max(0.0, offset - args.xfade)}[{ov}]")
            fc.append(f"[{last_a}][a{i}]acrossfade=d={args.xfade}[{oa}]")
            last_v, last_a = ov, oa
            offset += infos[i]["duration"] - args.xfade
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
        for f in files:
            cmd += ["-i", f]
        cmd += ["-filter_complex", ";".join(fc), "-map", f"[{last_v}]", "-map", f"[{last_a}]",
                "-c:v", "libx264", "-preset", "fast", "-crf", str(args.crf), "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", args.output]
        print("交叉淡化重编码拼接 ->", args.output)
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr.strip()[-1200:], file=sys.stderr)
            raise SystemExit("xfade 拼接失败")
        print("完成。")
        return

    if args.reencode:
        fc = []
        for i in range(len(files)):
            fc.append(
                f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,"
                f"pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={args.fps},format=yuv420p[v{i}]")
            fc.append(f"[{i}:a]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]")
        fc.append("".join(f"[v{i}][a{i}]" for i in range(len(files))) + f"concat=n={len(files)}:v=1:a=1[vout][aout]")
        cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"]
        for f in files:
            cmd += ["-i", f]
        cmd += ["-filter_complex", ";".join(fc), "-map", "[vout]", "-map", "[aout]",
                "-c:v", "libx264", "-preset", "fast", "-crf", str(args.crf), "-c:a", "aac", "-b:a", "192k",
                "-movflags", "+faststart", args.output]
        print("统一重编码拼接 ->", args.output)
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            print(r.stderr.strip()[-1200:], file=sys.stderr)
            raise SystemExit("reencode 拼接失败")
        print("完成。")
        return

    # 无损 concat demuxer
    tmpdir = tempfile.mkdtemp(prefix="join_")
    lst = os.path.join(tmpdir, "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for p in files:
            f.write("file '" + os.path.abspath(p).replace("\\", "/") + "'\n")
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
           "-c", "copy", "-movflags", "+faststart", args.output]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(r.stderr.strip()[-800:], file=sys.stderr)
        print("提示: 素材参数可能不一致，去掉 -c copy 改用 --reencode", file=sys.stderr)
        raise SystemExit("无损拼接失败")
    print("无损拼接 ->", args.output)
    print("完成。")


if __name__ == "__main__":
    main()
