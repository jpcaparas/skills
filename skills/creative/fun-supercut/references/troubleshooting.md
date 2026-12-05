# Troubleshooting

## Colours look grey, flat or washed out

The source is HDR (`analyze` reports `HDR arib-std-b67` or `HDR smpte2084`; iPhones record HLG by default). It has to be tone-mapped to SDR before editing. `analyze`, `frames` and `render` do this automatically, using the first of these that is available:

1. macOS `avconvert` (AVFoundation, the best match for Photos), producing at most 1920x1080 or 1080x1920.
2. ffmpeg `zscale` plus `tonemap` (needs an ffmpeg built with libzimg).
3. ffmpeg `libplacebo`.

With none of them the script warns and edits the HDR source as it is. Install an ffmpeg build with zimg (most full static builds and distro `ffmpeg` packages have it), or on a Mac export the clip as "Most Compatible" or turn off HDR when sharing it from Photos. Conversions are cached in the work directory and keyed by the source's path, size and modification time.

## Photos: HEIC will not open, sideways, or dull colours

- **HEIC/HEIF** is decoded with the first of pillow-heif, macOS `sips`, libheif's `heif-convert`, ImageMagick or ffmpeg that is available (`doctor` lists them). Decoded copies are cached in the work directory. ffmpeg alone works but drops the photo's orientation and colour profile, so prefer one of the others: `uv run --with pillow-heif scripts/supercut.py ...` adds pillow-heif for one run.
- **Sideways photos** mean the EXIF orientation was lost before the script saw the file, usually by a converter or messaging app. Rotate the file the user gave you into a new copy, never the original, and point the plan at the copy.
- **Dull or shifted colours**: iPhone photos are Display P3; the script converts embedded profiles to sRGB with Pillow's ImageCms. A photo with no profile is assumed to be sRGB already.
- **Large photos** are scaled to at most 3200 px on the long side as they load, which is plenty for Ken Burns moves on a 1080 px canvas.

## Scan misses or mislabels files

- `scan` only looks at the top level of a folder unless you pass `--recursive`, and `--days` filters by the file's modification time, which is when it was saved or downloaded, not when it was shot.
- Capture times come from EXIF (with its time-zone offset) for photos and from QuickTime creation dates for videos. Downloaded or messaged media often has neither, so it shows as "time unknown" and sorts by modification time.
- Duplicates are files with the same size and the same first and last megabyte (the " 2" and "copy" files a Mac makes). Re-encoded copies of the same clip are not detected; check the sheet.
- PNG and WebP images with no camera data, and files named like screenshots, are skipped as graphics; `--include-graphics` keeps them. Videos this skill rendered carry a "made with fun-supercut" comment and are skipped as earlier renders.

## Transition errors

The plan validator rejects a transition on the first segment, an unknown name, and a length outside 0.1-1.5 s or not shorter than both segments it joins. Shorten the transition or lengthen the segments. Names follow `plan-format.md`; `xfade:<name>` passes any other ffmpeg `xfade` transition through, and an ffmpeg too old to know it fails at render time with the filter's own error.

## Music too loud, too quiet or off the beat

- The bed is mixed at `volume` (default 0.3) and ducked under clip audio, then the whole mix is loudness-normalised. If speech is hard to hear, lower `volume` to 0.2; if photo stretches feel empty, raise it to 0.35-0.4.
- `beat_sync` snaps photo and colour segment ends to the bed's beat grid. Video segments keep their exact length, so a cut out of a video segment can still land off the beat. With a user's file, `tempo` must be that track's real BPM and `start` should put a downbeat at 0.
- Single-pass loudness normalisation follows the material, so a mix that is mostly music measures about 1 LU quieter than one that is mostly speech. That is expected.

## A filter is missing

`doctor` lists required filters. Minimal ffmpeg builds sometimes lack `zoompan`, `loudnorm`, `silencedetect`, `xfade`, `acrossfade` or `sidechaincompress`; install a full build. The script never needs `drawtext` or a fontconfig-enabled ffmpeg, because all text is drawn with Pillow.

## Fonts look plain

The script uses Arial Rounded Bold (macOS), DejaVu Sans Bold (Linux) or Arial Bold (Windows) for captions, and Chalkboard SE (macOS) or Comic Sans Bold (Windows) for the end-card caption, falling back to the bold face. With no font found it uses Pillow's built-in font, which renders but looks generic. Set `"fonts": {"bold": "/path/to/font.ttf", "hand": "/path/to/other.ttf"}` in the plan to choose your own; a `.ttc` collection uses its first face.

## No transcript

`analyze --transcriber auto` tries, in order, `mlx_whisper` (Apple Silicon), `whisper` (openai-whisper), then `uvx --from mlx-whisper` on Apple Silicon. All of them run locally after a one-time model download. Without any of them, the analysis still writes contact sheets and quiet stretches, and you time captions from those: speech usually sits between the quiet stretches. Watch out for these transcript errors:

- **Wrong language or nonsense words:** pass `--language en` (or the correct code).
- **Children's speech and crosstalk** are often misheard. Caption only lines you are confident about, and say which ones were uncertain.
- **Hallucinated text during silence or music**, such as "Thank you for watching": drop any line that falls inside a quiet stretch.

## "Operation not permitted" or access denied reading a file

This is the operating system's privacy protection, not a file permission problem. On macOS the process that runs your commands (the terminal app or the agent's helper process) needs Full Disk Access, or Files and Folders access to that folder, under System Settings → Privacy & Security, followed by a restart of that app. On Windows, Controlled Folder Access can block writes. Tell the user exactly which setting to change. Do not work around it through other apps, copy scripts or automation.

## Captions out of sync

- Caption times are source seconds inside their segment for video, and seconds from the segment's first frame for photos and colour cards. If you copied an output time from the `render` printout by mistake, the caption lands in the wrong place.
- Whisper word times can be off by 0.1-0.3 s, especially at segment edges. Nudge `from` and `to`, then check the review sheet at `--fps 4` or more around that caption.

## Audio clicks or drifts

Segments are trimmed with exact frame counts, padded or cut to match, and faded for 12-15 ms, so clicks at cuts should not happen. A variable-frame-rate phone source can drift slightly on long segments; if it does, split the segment in two. Clips with no audio track get silence automatically.

## Loudness

`review` prints integrated loudness and true peak. Expect about -14 to -16 LUFS and a true peak below -1 dBFS. A much lower value usually means the source audio is mostly silence, which is fine. Change `loudness` in the plan if the user publishes somewhere with a different target (for example -16 for podcasts or -23 for broadcast).

## Slow renders

Rendering costs about two to three seconds of compute per second of output on a laptop (a 40 s supercut of two clips and two photos takes about 90 s on an Apple Silicon laptop), mostly in drawing overlay, photo and polaroid frames and in the final slow-preset encode. Ramp zooms upscale to twice the canvas size, so they are the slowest video segments. HDR conversions and decoded photos are cached in the work directory, so re-renders after a plan change are faster. For quick drafts, set `"crf": 23` and keep ramp zooms short.
