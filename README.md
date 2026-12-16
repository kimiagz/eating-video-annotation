# Eating-video annotation with multimodal LLMs

Master thesis project, MSc in Data Science, University of Verona.
Author: Kimiya Ghassemzadeh. Supervisor: Prof. Cigdem Beyan.

The goal is to label short clips of eating videos (two people eating together) with actions such as
`food_intake`, `chewing`, `speaking` or `smiling`, using open multimodal large language models, and to measure how
reliable these labels are.

The videos themselves are **not** in this repository (they are confidential and too large). See [`data/README.md`](data/README.md).

## Repository layout

```
scripts/     Python scripts that run on any computer (Python + FFmpeg)
notebooks/   Google Colab notebooks, numbered in the order they are used
docs/        Method
data/        Where the data lives (no data files are committed)
```

## Step 1: cut the videos into clips (done once, offline)

Each video is split into the left and the right person, and each person video is cut into 2-second clips,
with a new clip every second (1 second of overlap). Every file name says the video, the person and the time in the
original video:

```
clips/AI66 FA98 2_noaudio/left/AI66-FA98-2-noaudio_left_0013s-0015s.mp4
      = left person of video "AI66 FA98 2_noaudio", from second 13 to second 15
```

`clip_index.csv` lists every clip with its start and end time, so any label given to a clip can be mapped back to
the time in the original video.

On your own computer (needs Python 3.8+ and FFmpeg, no other packages):

```bash
python scripts/cut_videos_into_clips.py --input <folder or .zip with the videos> --output video_clips
```

Options: `--clip 2` (clip length in seconds), `--step 1` (a new clip every N seconds; `--step 2` = no overlap),
`--max-videos 3` (quick test). Running it again skips the videos that are already done.

In Google Colab: `notebooks/01_cut_videos_into_clips.ipynb` (same steps, reads the videos from a zip on Google Drive).

**Result for the full dataset:** 30 videos (about 4.8 hours), 34,656 clips (17,328 per person), all 2 seconds long.

## Next steps

- Step 2: give each clip to the model with the list of labels and a neutral prompt, and save the answer under the
  clip name.
- Step 3: compare models and prompts clip by clip, and against human labels.

See [`docs/method.md`](docs/method.md) for the details of the method.
