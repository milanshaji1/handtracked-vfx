# Handtracked VFX

Hold both hands up to a webcam and three filtered windows stretch between your fingertips. It is a TouchDesigner project, inspired by the "manual tracking" edits people post on Instagram and TikTok.

![A webcam frame. Three slanted bands join the fingers of the left and right hands, each with a different colour effect and a thin white outline](media/preview.png)

## Try it

You need a webcam and [TouchDesigner](https://derivative.ca/download) 2025.32820 or newer. The free non-commercial licence is enough.

1. Download `handtracked-vfx.toe` (180 MB) from the [latest release](https://github.com/milanshaji1/handtracked-vfx/releases/latest).
2. Open it. The hand-tracking plugin is already inside the project, so there is nothing else to install.
3. Click the `MediaPipe` component and pick your camera from its **Webcam** menu. Your computer may ask for permission to use the camera.
4. Press F1 to see the output on its own, and hold both hands up with your fingers spread.

If nothing shows, check that the timeline is playing (the space bar starts and stops it), because hand tracking freezes while it is paused. If a window stretches oddly, move your hands into better light. MediaPipe needs a clear view of every fingertip.

## How it works

```mermaid
flowchart LR
  cam[Webcam] --> mp["MediaPipe plugin<br/>21 points on each hand"]
  mp --> corner["Corner Pin<br/>a quad between two fingers of each hand"]
  corner --> gate["Gate<br/>off unless both hands are tracked"]
  cam --> filter[Filter]
  gate --> fill["Fill: the filtered picture, cut to the quad"]
  filter --> fill
  gate --> line["Edge: white outline"]
  fill --> out[Composite over the camera picture]
  line --> out
  cam --> out
```

The middle part runs three times, once for each pair of fingers:

| Window | Fingers | Filter |
|---|---|---|
| 1 | thumb and index | RGB Contrast |
| 2 | index and middle | Pixel Relocator, then recoloured |
| 3 | middle and little | Solarize, then recoloured |

The filters come with TouchDesigner, in its palette. Each one runs on the whole picture, and the quad cuts its shape out of the result. The order matters for Pixel Relocator, which moves the transparent pixels along with the rest: cut the shape first, and the effect spills outside it.

### When a hand leaves the picture

The plugin reports a hand it has lost as zeros, and (0, 0) is the bottom-left corner of the frame. Left alone, all three windows would stretch down to that corner. So each quad goes through a Level TOP (`gate1`, `gate2` and `gate3`) that switches it off unless all four of its corners are tracked, and both the fill and the outline are taken after that gate. With one hand missing, you see the plain camera picture.

## Changing the project

The project file is 180 MB, nearly all of it the plugin, so it is attached to each [release](https://github.com/milanshaji1/handtracked-vfx/releases) and not kept in git. Before publishing a new one, check it on a Mac that has TouchDesigner:

```bash
python3 scripts/check_project.py handtracked-vfx.toe --render
```

It unpacks a copy to look for network ports, home folder paths and quads that skip their gate. Then it opens TouchDesigner for a few seconds with made-up hand positions and a still picture, and checks that nothing is drawn when either hand is missing.

## Licence

My own work here is under the [MIT licence](LICENSE). Hand tracking is by [MediaPipe TouchDesigner](https://github.com/torinmb/mediapipe-touchdesigner), Torin Blankensmith's plugin for Google's MediaPipe. Their licences are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
