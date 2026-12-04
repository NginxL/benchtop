# Architecture

## Two ways in, one model

Resolve Studio exposes its scripting API to outside apps when External scripting is set to Local. Resolve Free 21.1 has no Python scripting, and its in-app script UIs need Studio. Benchtop handles both by reducing every source to one `Timeline` model (`benchtop/timeline/model.py`):

| Source | Reader | Write-back |
| --- | --- | --- |
| Live Resolve Studio | `Live.read_timeline()` in `resolve_bridge.py` | `build_timeline`, `add_markers`, `relink`, render queue |
| FCPXML export | `timeline/fcpxml.py` | `write_fcpxml`, `rewrite_paths` |
| OTIO export | `timeline/otio.py` | `rewrite_paths` |

Tools read a `Timeline`, compute, and write back through whichever path the session has.

## Units

- `Clip.src_in` / `src_out` are source frames, counted from the media's first frame, at `Clip.src_rate` (or the timeline rate when that's `None`).
- `Clip.rec_in` is a timeline frame counted from the timeline's first frame. `Timeline.start_frame` holds the record timecode of that frame.
- `source_tc_start` is the media's embedded timecode, in source frames.
- Frame rates are `Fraction`s, so 23.976 is exactly 24000/1001.

## The `endFrame` question

`MediaPool.AppendToTimeline` has treated `endFrame` as exclusive in recent Resolve builds and inclusive in older ones. `Live.build_timeline` places the first clip, measures its duration, and uses whichever convention this Resolve uses for the rest. Both are covered in `tests/test_tools.py`.

## The hub

`server.py` serves `benchtop/ui/` and a small JSON API on `127.0.0.1` with a random port. Each launch makes a token that every API call must send as `X-Benchtop-Token`; other web pages can't set that header without a CORS preflight, which the server never approves. Long work runs as a background `Job` the UI polls for progress.

The window is a native web view (pywebview) when available, otherwise a Chromium-family browser in app mode, otherwise the default browser. A second launch focuses the running one.

## Demo mode

`python -m benchtop --demo` generates three clips (speech-like audio with real pauses, gradient video, embedded timecode) and builds a `MockResolve` project on them. Every tool runs its real code path. The screenshots and the README GIF come from `scripts/screenshots.py` and `scripts/demo_video.py`.

## Auto Color

`benchtop/color/` is the whole pipeline, with no Resolve calls in it:

| Stage | Module | Output |
| --- | --- | --- |
| Perceive | `perceive.py` | A `ShotProfile`: camera from the rulebook, bit depth, 8 sampled frames, noise in 10-bit code values |
| Decide and build | `grade.py` | A `ShotGrade`: CDLs for `BALANCE`, `CONTRAST`, `MATCH`, and the NR level |
| Check | `qc.py` | Pass, check or fix per shot, measured on the sampled frames through the preview display transform |
| Files | `build.py`, `cdl.py` | Input, output and per-shot `.cube` LUTs, `.ccc`, previews |

`spaces.py` holds the camera curves, gamuts (with Bradford adaptation), the two working spaces and the preview display transform. Rec.709 sources decode through the exact inverse of that display transform, so an untouched Rec.709 clip comes back unchanged.

`tools/autocolor.py` runs the stages and hands the result to `Live.apply_auto_color` (Studio) or writes the export folder (Free). The analysis is cached per timeline, so **Grade** reuses what **Analyze** showed.
