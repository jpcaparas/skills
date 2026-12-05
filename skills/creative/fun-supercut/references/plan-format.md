# Plan format

A plan is one JSON file. `render` validates it before doing any work and lists every problem with its field path. Relative paths resolve from the plan's directory. Two complete examples sit beside this file: `example-plan.json` (one clip) and `example-montage.json` (clips, photos, chapters and music).

## Top level

| Field | Required | Meaning |
| --- | --- | --- |
| `segments` | yes | The cut list, in playback order: video, photo and colour segments. |
| `source` | no | Default clip for video segments that do not name their own `source`. |
| `canvas` | no | `"portrait"` (1080x1920), `"landscape"` (1920x1080), `"square"` (1080x1080) or `[width, height]`. Default: the first video segment's clip, same orientation, short side capped at 1080 px; with no video, the first photo's orientation. |
| `output` | no | Default: beside the first source, `<stem> fun cut.mp4` for one input or `<stem> supercut.mp4` for several. Refused if it would overwrite an input. |
| `captions` | no | Text overlays. |
| `sfx` | no | Sound effects besides the automatic ones. |
| `music` | no | Music bed under the whole edit. |
| `end_card` | no | Polaroid payoff card after the last segment. |
| `look` | no | `{"contrast", "saturation", "gamma"}` for ffmpeg `eq`, applied to video. Default 1.06 / 1.18 / 0.97, a gentle lift for phone footage. `null` turns it off. |
| `loudness` | no | Integrated loudness target in LUFS. Default -14, which suits social platforms. Peaks are limited to about -1.5 dBFS. |
| `fps` | no | Output frame rate. Default 30. |
| `crf` | no | x264 quality. Default 18. |
| `palette` | no | `{"accent": "#FFD43B", "outline": "#3A1F0B"}` for title and pop text. |
| `fonts` | no | `{"bold": path, "hand": path}` to override the discovered fonts. `hand` is the polaroid caption face. |
| `auto_pop` | no | Default true: a pop sound on every `title` and `pop` caption. |
| `auto_transition_sfx` | no | Default true: a whoosh under sliding, wiping, whipping and zooming transitions and a soft shutter under flashes, unless an `sfx` entry is already anchored to that segment with `before` or `at_start`. |
| `auto_end_sfx` | no | Default true: a camera shutter and chime when a flashing end card appears. |

## Video segments

```json
{"id": "react", "source": "IMG_2041.MOV", "in": 17.30, "out": 19.10, "speed": 1.0, "zoom": {"scale": 1.22, "focus": [0.8, 0.46]}}
```

- `id`: unique name. Captions and sound effects refer to segments by id.
- `in`, `out`: source seconds, as labelled on the contact sheets and in the transcript.
- `source`: the clip, unless the top-level `source` applies. Each clip is converted to SDR separately; a clip whose shape differs from the canvas is scaled to cover it and centre-cropped. A clip with no audio track gets silence.
- `speed`: 0.5-4. Audio is time-stretched with pitch kept. Output length is `(out - in) / speed`, rounded to whole frames.
- `volume`: 0-3, default 1, for the clip's own audio.
- `zoom`, static punch-in: `{"scale": 1.2, "focus": [x, y]}`.
- `zoom`, ramp: `{"from": 1.1, "to": 1.35, "focus": [x, y]}` eases linearly across the segment. Use it for the hook and for slow push-ins.
- `focus` is the point to keep in frame. Values from 0 to 1 are fractions of the canvas; larger values are canvas pixels. The crop window keeps the focus 40% from its top, which suits faces, and is clamped inside the frame. Zoom factors must be 1-3; beyond 1.5 phone footage looks soft.

Each segment is cut frame-accurately and its audio gets 12-15 ms fades, so cuts do not click.

## Photo segments

```json
{"id": "shore", "image": "IMG_0401.HEIC", "seconds": 3.0, "zoom": {"from": 1.28, "to": 1.04, "focus": [0.48, 0.72], "focus_to": [0.5, 0.45]}}
```

- `image`: JPEG, HEIC/HEIF, PNG, WebP or TIFF. EXIF orientation is applied and wide-gamut (Display P3) colour is converted to sRGB, so iPhone photos come out upright with their real colours.
- `seconds`: 0.3-20, default 2.5.
- `fit`:
  - `auto` (default): `cover` when cropping keeps at least 72% of the photo's width or height (a 3:4 photo on a 9:16 canvas, 4:3 on 16:9), otherwise `blur`.
  - `cover`: fills the frame.
  - `blur`: the whole photo with rounded corners and a shadow over a blurred, darkened copy of itself.
  - `polaroid`: the photo is printed as an instant-photo card that drops onto a pile. Consecutive polaroid segments land on the same pile, each slightly offset and tilted; `"pile": false` starts a fresh one.
- `zoom` (Ken Burns, for `cover` and `blur`): `from` and `to` are scales from 1 to 3 (default 1.0 to 1.08), `focus` is where the move starts and `focus_to` where it ends, both as fractions of the photo (default `[0.5, 0.45]`). The scale changes linearly and the pan eases in and out. `"zoom": false` holds the photo still. For a polaroid, `from` and `to` set a gentle drift of the card instead (default 1.0 to 1.04).
- `crop` (polaroid): `{"center": [x, y], "size": s}` picks the square that is printed, as fractions of the photo (`size` is a share of its short side) or pixels. Default `[0.5, 0.45]` and 0.9.
- `card_caption` (polaroid): handwritten words under the photo.
- `tilt` (polaroid): degrees. Defaults cycle through -5, 4, -3, 6, -6 and 3.

Photo segments are silent; the music bed and sound effects carry them.

## Colour segments

```json
{"id": "part2", "color": "#FF6B6B", "seconds": 1.6, "transition": "zoom"}
```

A full-frame colour card with a soft vertical gradient, for chapter titles or a pause. `color` is `#RRGGBB`; `seconds` is 0.3-20, default 2. Put the text on it with captions (a `label` and a `title` at `[0.5, 0.5]` work well).

## Transitions

Any segment except the first may have `transition`: a name, or `{"type": name, "seconds": s}`. It overlaps the start of that segment with the end of the one before, so the edit gets shorter by the transition's length. The default length is 0.4 s, or 0.25 s for `flash` and `dip`; allowed lengths are 0.1-1.5 s and shorter than both segments involved. `"cut"` or no field means a hard cut.

| Name | Look |
| --- | --- |
| `fade`, `dissolve` | cross-fade, or a grainy dissolve |
| `flash` | through white, like a camera flash |
| `dip` | through black |
| `slide`, `slide-right`, `slide-up`, `slide-down` | the next shot slides in and pushes the last one out |
| `wipe` | hard-edged wipe |
| `smooth` | soft-edged wipe |
| `whip` | horizontal motion blur, like a whip pan |
| `zoom` | zooms into the outgoing shot as it fades |
| `circle` | iris opening from the centre |
| `pixel` | pixelates through |
| `radial` | clock wipe |
| `xfade:<name>` | any other ffmpeg `xfade` transition, such as `xfade:diagtl` |

Video uses ffmpeg `xfade`; audio cross-fades over the same span. The end card always follows with its own flash, so it takes no transition.

## Captions

```json
{"seg": "react", "from": 17.34, "to": 19.02, "style": "line", "text": "What can you say about this?"}
```

Times are **inside the named segment**: source seconds for video segments, so speed changes and reordering are handled for you, and seconds from the segment's first frame for photo and colour segments. A segment with an incoming transition shares its first frames with the one before, so start photo and colour captions at or after the transition's length.

- `from`: start. Default: once the segment is fully on screen, after its incoming transition.
- `to`: end. `line` captions hold 0.1 s past it so the last word stays up while it is spoken.
- `until_seg`: instead of `to`, stay up until that later segment ends. Use it for labels that span several shots.
- `seconds`: instead of either, a fixed duration in output seconds.
- With none of these, the caption lasts until its segment starts to leave. Captions never run into an outgoing transition unless `seconds` says so.
- `at`: `[x, y]` centre, fractions or pixels as for zoom focus. `tilt`: degrees, counter-clockwise positive.

| Style | Look | Motion | Default position |
| --- | --- | --- | --- |
| `line` | white, black outline, wraps at 86% width | quick scale-up | bottom, `[0.5, 0.79]` |
| `label` | small white text on a translucent pill | slides in from the left | top, `[0.5, 0.13]` |
| `title` | big accent colour, dark outline | bouncy pop with a wobble | `[0.5, 0.22]` |
| `pop` | bigger accent colour, dark outline | bouncy pop with a wobble | `[0.5, 0.36]` |

Sizes are tuned for a 1080 px short side and scale with the canvas. Every caption fades out over its last 0.12 s.

## Sound effects

```json
{"sound": "whoosh", "before": "walk", "offset": 0.0, "volume": 0.55}
```

Choose exactly one anchor:

- `before`: a segment id. For `whoosh` the sound starts 0.28 s before that segment, so the swell lands on the cut; other sounds start at the cut.
- `at_start`: a segment id; the sound starts on its first frame.
- `seg` plus optional `from`: a time inside a segment, as for captions.
- `end_card`: seconds after the end card starts.

`offset` adds output seconds to any anchor. Built-in sounds are `whoosh`, `pop`, `shutter` and `chime`, all synthesized by ffmpeg, with default volumes of 0.55, 0.5, 0.9 and 0.6. `"file:<path>"` plays a sound file the user supplies. Everything is mixed under the clip audio without normalisation, then loudness-normalised once.

## Music

```json
{"builtin": true, "volume": 0.28, "beat_sync": true}
```

- `builtin: true`: a cheerful, royalty-free music-box loop (plucked arpeggio, bass, light drums, I-V-vi-IV in C) that the script synthesizes on the spot. `tempo` sets its BPM (60-200, default 120).
- `file`: a track the user supplies and has the rights to. `start` skips into it (seconds). Give its `tempo` to use `beat_sync`.
- `volume`: 0-1.5, default 0.3.
- `duck`: default true. The bed dips under clip audio (speech, laughter) and comes back up over photos and quiet stretches.
- `fade_in`, `fade_out`: seconds, defaults 0.5 and 2.
- `beat_sync`: default false. Photo and colour segments are lengthened or shortened by up to half a beat so that each ends on the beat. Video segments keep their exact length.

The bed loops to fill the edit and runs under the end card.

## End card

```json
{"still": 17.6, "center": [0.64, 0.45], "size": 0.72, "caption": "Best surprise ever!", "seconds": 3.2}
```

- `still`: source seconds of a video frame to print, from `source` or the top-level `source`. Or `image`: a photo to print instead.
- `center`, `size`: the square crop that becomes the photo, as fractions or pixels. For a `still` they refer to the canvas-sized frame; for an `image`, to the photo. A fractional `size` is a share of the short side. Defaults are `[0.5, 0.45]` and 0.9. Frame the face, not the whole room.
- `caption`: handwritten text under the photo; two to four words read best.
- `seconds`: 1-8, default 3.2.
- `confetti`, `flash`: both default true.

The card drops in and settles, the photo develops from blank over about 1.2 s, the caption fades in, and confetti falls over a blurred, darkened copy of the picture. The flash brings the automatic shutter and chime.
