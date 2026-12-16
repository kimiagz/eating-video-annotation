# Method

## Data

- 30 videos of two people eating together (in-person setup), 1920×1080, 25 frames per second, no audio.
- Each person's camera view is in the top half of the frame: the left person in the top-left 960×540 area,
  the right person in the top-right 960×540 area. The two people are always annotated separately.
- Video length: from about 2 minutes to about 23 minutes, 9.6 minutes on average, about 4.8 hours in total.

## Step 1: clips

1. **Split into people.** FFmpeg reads each video once and writes two cropped videos at the same time
   (left and right person), with a keyframe at every whole second.
2. **Cut into clips.** Each person video is cut into 2-second clips; a new clip starts every second.
   Because there is a keyframe at every second, the clips are cut without re-encoding and start exactly at whole seconds.
3. **Name and index.** File name = `<video>_<person>_<start>s-<end>s.mp4`. `clip_index.csv` has one row per clip:
   `clip_name, video_id, person, clip_no, start_s, end_s, duration_s, file`.

This is done once and stored, so every model later reads exactly the same clips.

## Step 2: labelling (planned)

- Each clip is given to a model on its own, with the list of labels below.
- The prompt asks the model to describe what it sees, then to list which labels happen in the clip, with a confidence.
- The prompt is neutral: it does not tell the model that the person is eating.
- The answer is saved under the clip name, so it is linked to the video, the person and the time.

## Labels

| Label | Definition given to the model |
| --- | --- |
| food_intake | a hand or utensil brings food into the mouth (a bite) |
| drinking | a glass, cup or bottle is at the mouth |
| chewing | the jaw moves rhythmically, mouth mostly closed, after food was taken |
| speaking | the lips move irregularly in a talking pattern, not a chewing rhythm |
| smiling | the mouth corners are raised, with or without teeth |
| laughing | an open-mouth smile with head or shoulder movement |
| handling_food | cutting, picking up or arranging food with hands or cutlery, away from the mouth |
| looking_at_partner | head and eyes turned toward the other person |

## How quality will be measured

- **Between models:** Cohen's kappa for each pair of models and Krippendorff's alpha across all models, per label,
  with 95% bootstrap intervals over videos.
- **Against human labels:** precision, recall and F1 per label; McNemar's test to compare two models;
  agreement between two human annotators as the upper limit.
