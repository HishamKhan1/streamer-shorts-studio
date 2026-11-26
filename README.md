# Streamer Shorts Studio

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-4.x-5C3EE8?logo=opencv&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-H.264%20%2F%20AAC-007808?logo=ffmpeg&logoColor=white)
![Platform](https://img.shields.io/badge/platform-Windows-0078D6?logo=windows&logoColor=white)

A Windows desktop app that turns landscape stream clips into **1080×1920 vertical Shorts**. It finds the streamer's webcam, picks the right layout for every clip on its own, and renders with FFmpeg. Everything runs offline.

Drop a folder of mixed clips in (gaming with a facecam, green-screen cams, IRL footage, group shots) and each one is classified and edited on its own.

## Features

- **Automatic webcam detection.** Haar face scans plus edge-stability analysis find a fixed rectangular facecam anywhere in the frame.
- **Green-screen removal.** Strong, persistent green behind the streamer is keyed out automatically.
- **Borderless camera support.** Optional MediaPipe person segmentation cuts the streamer out when there's no webcam border.
- **Smart 9:16 crop for IRL clips.** Faces are tracked up to 4×/second and smoothed within each scene. Estimated hard cuts reset the crop so it never pans across unrelated shots.
- **Group and body framing.** Nearby faces are framed together. If faces can't be tracked, a scene-aware body crop takes over.
- **Full-view fallback.** When nothing reliable is found, the whole picture sits over a blurred vertical background, so game HUDs and context are kept.
- **Review, don't guess.** Uncertain detections go to review instead of being exported wrong.
- **Detection reports.** Every clip gets a report with the chosen route, sampled cuts, tracking points and fallback reasons.
- **Safe file handling.** Originals are archived only after the export is verified, and existing outputs are never overwritten.
- **Manual mode (v1).** Drag a facecam rectangle and a gameplay region, save it as a per-streamer profile, and batch-convert.

## How it works

```mermaid
flowchart LR
    A[Landscape clip] --> B{Classify}
    B -->|Stable bordered webcam| C[Webcam on top / gameplay below]
    B -->|Green screen| D[Keyed cam over gameplay]
    B -->|Borderless cam + Person AI| E[Segmented streamer]
    B -->|Faces, no webcam| F[Moving 9:16 face crop]
    B -->|Body only| G[Scene-aware body crop]
    B -->|Nothing reliable| H[Full view on blurred background]
    C & D & E & F & G & H --> I[FFmpeg render<br/>1080x1920 H.264 CRF 19, AAC]
    I --> J[Verify, then archive original]
```

## Getting started

**Requirements:** Windows 10/11, Python 3 with Tkinter, FFmpeg.

1. Clone the repo:
   ```powershell
   git clone https://github.com/HishamKhan1/streamer-shorts-studio.git
   cd streamer-shorts-studio
   ```
2. If FFmpeg isn't on your PATH, download it into the app folder:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\Install_FFmpeg.ps1
   ```
3. Double-click **`Install_Auto_Detection.bat`**. It creates a `.shorts_venv` with OpenCV.
4. *(Optional)* Double-click **`Install_Person_AI.bat`** for MediaPipe segmentation. It downloads the selfie-segmenter model into `models/`.
5. Double-click **`Launch_Auto_Shorts.bat`**. Put clips in `01_Input_Clips` (or use *Add clips*) and press **Convert**.

The original manual studio needs no packages: run **`Launch_Studio.bat`**.

### Folders the app creates

| Folder | Purpose |
|---|---|
| `01_Input_Clips` | Unprocessed videos |
| `02_Finished_Shorts` | Finished 1080×1920 MP4s |
| `03_Used_Originals` | Originals moved here after a verified export |
| `04_Detection_Reports` | Per-clip routing and tracking reports |

## Project structure

| File | What it does |
|---|---|
| `streamer_shorts_v2.py` | Main app (v2.4.2): Tkinter UI, batch queue, FFmpeg filter graphs, export verification |
| `webcam_detection.py` | Finds a stable facecam and its rectangular border |
| `smart_reframe.py` | Clip classification, scene-cut sampling and smoothed crop tracking |
| `clip_types.py` | Green-screen keying, MediaPipe segmentation and IRL tracking |
| `body_reframe.py` | Body-based subject fallback when faces can't be tracked |
| `streamer_shorts.py` | Original v1 manual studio with saved per-streamer profiles |
| `profiles.json` | Saved layout profiles |

## Limitations

This is an offline heuristic, not a trained video classifier. It can mistake in-game faces for people, and it can struggle with side profiles, tiny faces, rapid edits or borderless webcams. Cut timestamps are approximate to the sampling interval. Always watch the exports before posting.

## Version history

| Version | Highlights |
|---|---|
| 2.4.2 | Body-based subject fallback using MediaPipe segmentation |
| 2.4.1 | Cleaner layout: convert buttons above the canvas, unconfirmed webcam crops hidden |
| 2.4 | Mixed-clip auto editing: each clip routed independently, scene-aware moving crop, full-view fallback |
| 2.3 | Camera types: green-screen keying and optional Person AI (MediaPipe) for borderless cameras |
| 2.2 | Smart split layout: facecam on top, aspect-correct gameplay crop below |
| 2.1 | Better small-face corner scans and webcam-border ranking |
| 2.0 | Automatic webcam detection with OpenCV, detection reports |
| 1.0 | Manual facecam/gameplay regions, saved profiles, batch conversion |

---

Also used as the reframing engine inside [FunnyComm Twitch Pipeline](https://github.com/HishamKhan1/funnycomm-twitch-pipeline).
