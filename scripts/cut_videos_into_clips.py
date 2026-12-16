#!/usr/bin/env python3
"""
Cut the eating videos into person clips of fixed length (done once, offline).

For every video:
  1. Split it into the two people: the left and the right camera view are cropped into two
     separate videos (no audio). The original is read once and both crops are written at the
     same time, with a keyframe every second.
  2. Cut each person video into clips of CLIP_S seconds; a new clip starts every STEP_S seconds
     (default: 2-second clips, a new one every second = 1 second of overlap).
     Because there is a keyframe at every whole second, the clips are cut without re-encoding
     and start exactly at whole seconds.
  3. Write clip_index.csv: one row per clip with its name, video, person, start and end time
     in the original video, and its real duration.

File names say everything:
    clips/<video>/<person>/<video>_<person>_<start>s-<end>s.mp4
    e.g. clips/AI66 FA98 2_noaudio/left/AI66-FA98-2-noaudio_left_0013s-0015s.mp4
         = left person of video "AI66 FA98 2_noaudio", from second 13 to second 15.
So any label given to a clip can be mapped back to the time in the original video.

Requirements: Python 3.8+ and FFmpeg (ffmpeg and ffprobe on the PATH). No other packages.

Usage:
    python cut_videos_into_clips.py --input <folder or .zip with the videos> --output <folder>
    python cut_videos_into_clips.py --input muted.zip --output video_clips --clip 2 --step 1

Running it again skips the videos that are already done.
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

VIDEO_EXT = (".mp4", ".mov", ".avi", ".mkv")

# Where each person is in the picture, by video size "WIDTHxHEIGHT". Box = (x, y, width, height) in pixels.
# In the in-person recordings (1920x1080) the two camera views are side by side in the top half.
LAYOUTS = {
    "1920x1080": {"left": (0, 0, 960, 540), "right": (960, 0, 960, 540)},
}


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(cmd)}\n{r.stderr[-1500:]}")
    return r.stdout


def probe(path):
    out = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height:format=duration", "-of", "json", path]))
    st = out["streams"][0]
    return st["width"], st["height"], float(out["format"]["duration"])


def duration(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).strip() or 0)


def video_id(path):
    return os.path.splitext(os.path.basename(path))[0]


def clean_name(vid):
    # "AI66 FA98 2_noaudio" -> "AI66-FA98-2-noaudio" (no spaces in file names)
    return re.sub(r"[^A-Za-z0-9]+", "-", vid).strip("-")


def make_person_videos(src, vid, boxes, persons, person_dir, crf):
    """Read the video once and write one cropped video per person, with a keyframe every second."""
    targets = {p: os.path.join(person_dir, f"{vid}__{p}.mp4") for p in persons}
    todo = [p for p in persons if not os.path.exists(targets[p])]
    if not todo:
        return targets
    split = f"[0:v]split={len(todo)}" + "".join(f"[s{i}]" for i in range(len(todo)))
    crops = ";".join(f"[s{i}]crop={w}:{h}:{x}:{y}[o{i}]"
                     for i, p in enumerate(todo) for (x, y, w, h) in [boxes[p]])
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-filter_complex", f"{split};{crops}"]
    for i, p in enumerate(todo):
        cmd += ["-map", f"[o{i}]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(crf),
                "-pix_fmt", "yuv420p", "-force_key_frames", "expr:gte(t,n_forced*1)", targets[p] + ".part.mp4"]
    run(cmd)
    for p in todo:
        os.replace(targets[p] + ".part.mp4", targets[p])
    return targets


def cut_clips(person_video, vid, person, folder, clip_s, step_s):
    """Cut one person video into clips of clip_s seconds, a new one every step_s seconds."""
    done_flag = os.path.join(folder, "_index.csv")
    if os.path.exists(done_flag):
        with open(done_flag, newline="") as f:
            return list(csv.DictReader(f))
    if os.path.exists(folder):
        shutil.rmtree(folder)
    os.makedirs(folder)

    # With overlap, the clips are made in clip_s/step_s passes, each starting step_s seconds later:
    # pass 0 gives 0-2, 2-4, 4-6 ...; pass 1 gives 1-3, 3-5, 5-7 ... (for clip 2 s, step 1 s).
    pieces = []
    for j in range(clip_s // step_s):
        offset = j * step_s
        tmp = os.path.join(folder, f"_pass{j}")
        os.makedirs(tmp)
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(offset), "-i", person_video, "-map", "0:v",
             "-c", "copy", "-f", "segment", "-segment_time", str(clip_s), "-reset_timestamps", "1",
             "-segment_format_options", "movflags=+faststart", os.path.join(tmp, "%06d.mp4")])
        for f in sorted(os.listdir(tmp)):
            start = offset + int(f[:6]) * clip_s
            pieces.append((start, os.path.join(tmp, f)))

    rows = []
    for k, (start, path) in enumerate(sorted(pieces), start=1):
        dur = duration(path)
        if dur < clip_s - 0.1:          # the last bit of the video, shorter than one clip: not used
            continue
        name = f"{clean_name(vid)}_{person}_{start:04d}s-{start + clip_s:04d}s"
        final = os.path.join(folder, name + ".mp4")
        os.replace(path, final)
        rows.append({"clip_name": name, "video_id": vid, "person": person, "clip_no": k,
                     "start_s": start, "end_s": start + clip_s, "duration_s": round(dur, 2), "file": final})
    for j in range(clip_s // step_s):
        shutil.rmtree(os.path.join(folder, f"_pass{j}"), ignore_errors=True)
    with open(done_flag, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["clip_name"])
        w.writeheader()
        w.writerows(rows)
    return rows


def list_videos(inp, workdir):
    """Return the video files: from a folder, or extracted one by one from a zip."""
    if os.path.isdir(inp):
        return sorted(os.path.join(inp, f) for f in os.listdir(inp) if f.lower().endswith(VIDEO_EXT))
    out = []
    with zipfile.ZipFile(inp) as z:
        for n in sorted(z.namelist()):
            if n.lower().endswith(VIDEO_EXT) and not os.path.basename(n).startswith("._"):
                dest = os.path.join(workdir, os.path.basename(n))
                if not os.path.exists(dest):
                    with z.open(n) as src, open(dest, "wb") as dst:
                        shutil.copyfileobj(src, dst, 16 * 1024 * 1024)
                out.append(dest)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", required=True, help="folder with the videos, or a .zip of them")
    ap.add_argument("--output", required=True, help="output folder (clips/, persons/, clip_index.csv)")
    ap.add_argument("--clip", type=int, default=2, help="clip length in seconds (default 2)")
    ap.add_argument("--step", type=int, default=1, help="a new clip starts every STEP seconds (default 1 = 1 s overlap)")
    ap.add_argument("--crf", type=int, default=20, help="quality of the person videos, lower = better (default 20)")
    ap.add_argument("--max-videos", type=int, default=None, help="only the first N videos (for a quick test)")
    ap.add_argument("--delete-person-videos", action="store_true", help="delete the cropped person videos at the end")
    a = ap.parse_args()
    if a.clip % a.step:
        sys.exit("--clip must be a multiple of --step")
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            sys.exit(f"{tool} not found: please install FFmpeg")

    person_dir, clip_dir = os.path.join(a.output, "persons"), os.path.join(a.output, "clips")
    os.makedirs(person_dir, exist_ok=True)
    os.makedirs(clip_dir, exist_ok=True)
    workdir = tempfile.mkdtemp(prefix="videos_") if not os.path.isdir(a.input) else None

    all_rows, done = [], 0
    for path in list_videos(a.input, workdir):
        if a.max_videos and done >= a.max_videos:
            break
        vid = video_id(path)
        w, h, dur = probe(path)
        boxes = LAYOUTS.get(f"{w}x{h}")
        if not boxes:
            print(f"skip {vid}: no layout for size {w}x{h} (add it to LAYOUTS)")
            continue
        print(f"{vid}: {dur / 60:.1f} min, cutting ...", flush=True)
        persons = list(boxes)
        pv = make_person_videos(path, vid, boxes, persons, person_dir, a.crf)
        for p in persons:
            rows = cut_clips(pv[p], vid, p, os.path.join(clip_dir, vid, p), a.clip, a.step)
            all_rows += rows
            print(f"   {p}: {len(rows)} clips")
            if a.delete_person_videos:
                os.remove(pv[p])
        done += 1

    with open(os.path.join(a.output, "clip_index.csv"), "w", newline="") as f:
        if all_rows:
            wr = csv.DictWriter(f, fieldnames=list(all_rows[0]))
            wr.writeheader()
            wr.writerows(all_rows)
    if workdir:
        shutil.rmtree(workdir, ignore_errors=True)
    print(f"done: {done} videos, {len(all_rows)} clips -> {os.path.join(a.output, 'clip_index.csv')}")


if __name__ == "__main__":
    main()
