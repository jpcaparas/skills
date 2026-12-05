---
name: fun-supercut
description: "Turns phone videos and photos into a punchy, shareable supercut: teaser hook, tight cuts, speed ramps, punch-in zooms, Ken Burns photos, polaroid piles, transitions, captions, sound effects and a royalty-free music bed. Local ffmpeg pipeline; media stays on the machine. Not for screen recordings, long-form film editing or AI-generated video."
compatibility: "Needs ffmpeg and ffprobe, Python 3.11+ and Pillow (uv supplies it). Whisper (mlx-whisper or openai-whisper) is optional, for timed captions. HDR clips need macOS avconvert or an ffmpeg with zscale or libplacebo; HEIC photos need sips, pillow-heif, libheif or ImageMagick."
---

# Fun supercut

Turn one clip, or a pile of clips and photos, into an edit that is fun to watch: a teaser hook, the story told tightly, photos that move, transitions between moments, captions people can read with the sound off, sound effects, a music bed and a payoff end card. One clip usually becomes 15-45 seconds; a day's worth of clips and photos can run 30-90 seconds, which is fine when every beat earns its place. You make the editorial calls; `scripts/supercut.py` does the mechanics from a JSON plan. The plan format covers the common moves, not every good idea: when the footage calls for more, extend the tools as described under "Beyond the plan format". Run it with `uv run scripts/supercut.py <command>` (Pillow is declared inline), or with `python3` where Pillow is installed.

## Ground rules

- Media stays local. Do not send clips, photos, frames or audio to a hosted model, transcription or video service unless the user names that service and agrees to the upload; ask before any upload showing children or private homes.
- Never modify or overwrite a source. Write the result next to the first source (the default is `<name> fun cut.mp4` for one input, `<name> supercut.mp4` for several), and keep scratch files in a work directory.
- No copyrighted music. Use the built-in music bed, which the script synthesizes, or a file the user supplies and has the rights to. Never download, imitate or insert a commercial song, even when asked; say why and offer those two options.
- Dialogue captions quote what was said, checked against the transcript. Labels, chapter titles, pop words (YAY!, WOW!) and polaroid captions are commentary. Never invent dialogue or attribute words to someone who did not say them.
- An OS privacy error reading a file (macOS "Operation not permitted", a Windows controlled-folder block) means the process running your commands needs access granted by the user. Tell them which setting and wait; do not route around it by copying through other apps or scripts.

## Workflow

1. `doctor`: confirm ffmpeg, the filters, HDR tone mapping, HEIC decoding, a Whisper backend and fonts. Fix `MISSING` rows for ffmpeg, filters or Pillow first; the rest degrade as `references/troubleshooting.md` describes.
2. Gather the media. For a folder or a loose pile ("my recent photos", "everything from the party"), run `scan <folder or files> [--days N] --work <dir>`. It lists videos and photos in capture order with gaps between events marked, skips byte-identical duplicates, screenshots and earlier renders, and writes one contact sheet. Pick the files that belong to the story the user asked for; when it is unclear which event they mean, show the list and ask.
3. `analyze <video> --work <dir>` for every video you will use. It converts HDR (iPhone HLG, Dolby Vision, HDR10) to SDR first, because editing HDR directly looks washed out and grey, then writes contact sheets labelled in source seconds, a word-timed transcript, quiet stretches and `analysis.json`. Look at every sheet and read the whole transcript before choosing anything.
4. `frames <photo> --out <file.jpg>` for every photo you will use: a gridded preview for Ken Burns focus points and polaroid crops. For videos, `frames <video> --at 12.4,17.6 --grid --work <dir> --out <file.jpg>` places zoom focus points, caption positions and the end-card crop. Grid labels are fractions of width and height.
5. Find the story: the best moment for the hook, then the beats in the order they happened, grouped into chapters when the material spans several events. `references/editing-playbook.md` covers pacing, photos, transitions, captions, sound and music.
6. Write the plan (`references/plan-format.md`; `references/example-plan.json` for one clip, `references/example-montage.json` for mixed media). Cut video on word boundaries with about 0.05-0.1 s of air, speed up only transit, give each photo 2-3.5 s, and save transitions for changes of moment, medium or chapter.
7. `render <plan.json>`: validates the plan, then prints the timeline with output times and transitions. Plan errors name the field to fix.
8. `review <output>`: labelled contact sheet plus loudness. Check for text clipped at the frame edge, captions over faces or carried into a transition, zooms or crops that cut off heads, photos that sit sideways, and an end card that misses the subject. To inspect a transition, run `frames <output> --at` on output times around it. Fix the plan and render again; two or three passes is normal.
9. Report the output path, its length, what went in and what was left out and why, and what you could not verify. You cannot hear the mix, so say that sound-effect and music levels and caption timing are unchecked by ear and ask the user to watch it with sound on.

## Defaults that work

These are starting points that make a good edit reliably, not limits. When the material supports a stronger idea (a longer hold, a bolder transition, more or fewer captions, a different structure), use it and say why in the report.

- Canvas: the first video's shape (9:16 stays 9:16), or set `canvas` to `portrait`, `landscape` or `square`. Clips of another shape are cover-cropped. Photos fill the frame when that crop is mild and otherwise sit on a blurred copy of themselves.
- Hook first: 1.5-2 s of the best reaction, with a slow ramp zoom (1.1 to 1.35) and a title pop word, even when the rest runs in time order.
- Video: keep 60-80% of a short clip. Punch-ins of 1.1-1.4 on reactions and punchlines; change the scale between consecutive shots of the same subject.
- Photos: 2-3.5 s each, with a gentle Ken Burns move towards the subject. Show two to four related photos as a polaroid pile. Hold the strongest photo longest.
- Transitions: hard cuts inside a moment; `flash` into photos, `slide` or `smooth` to move forward in time, `zoom` or `dip` into a new chapter. Use three or four kinds per edit at most.
- Chapters: a 1.5 s colour card with a label ("Part 2") and a title ("Party time!") when the material jumps to a new place or time of day.
- Captions: dialogue lines at the bottom for speech worth reading, one context label early on, pop words sparingly on peaks, kept clear of faces.
- Sound: a whoosh into each speed-up or scene jump and a soft pop (volume 0.3) on punch-ins. Title and pop captions, sliding transitions, flashes and the end card get their sounds automatically.
- Music: for anything with photos or several clips, the built-in bed at volume 0.25-0.3 with ducking, so speech stays clear, and `beat_sync` so photos change on the beat. A single clip full of talk is often better without music.
- End card: the clearest smile or payoff frame, from a video or a photo, cropped tight around the subject, with a caption of two to four words.

## Beyond the plan format

When an edit needs something the plan cannot express, such as a split screen, a freeze-frame, a reverse, a sticker or emoji overlay, a different music cue per chapter, a grade for one clip or a new caption style, pick one route:

- **Extend a copy of the script.** Copy `scripts/supercut.py` into the work directory, add the feature there (a plan field, a check in `validate_plan` and the rendering), and render with the copy, so the installed skill stays unchanged. If the feature would help future edits, offer it to the user as an improvement to the skill, with a test in `scripts/test_supercut.py`.
- **Post-process the render.** For a one-off effect, run your own ffmpeg or Pillow step on the rendered file and write a new file rather than replacing it.

Either way the ground rules still apply, `review` still runs on the final file, and the report says what was added and how.

## Commands

| Command | Purpose |
| --- | --- |
| `doctor` | Tool, filter, tone-mapper, HEIC, transcriber and font check |
| `scan PATHS... [--days N] [--recursive] [--include-graphics] [--work DIR]` | Inventory, capture order, duplicates and a contact sheet |
| `analyze VIDEO [--work DIR] [--fps N] [--transcriber auto\|mlx\|openai\|none] [--language CODE]` | SDR copy, contact sheets, transcript, quiet stretches |
| `frames VIDEO --at T1,T2 [--grid] [--work DIR] --out FILE` | Stills at source times |
| `frames PHOTO --out FILE` | Upright, gridded photo preview |
| `render PLAN [--work DIR]` | Render the plan; scratch defaults to `<plan>.work` |
| `review VIDEO [--fps N] [--out FILE]` | Contact sheet and loudness of a render |

## References

- `references/plan-format.md`: every plan field: segments (video, photo, colour), transitions, captions, sound, music, end card.
- `references/editing-playbook.md`: story beats, pacing, photos, transitions, captions, sound, music and end cards.
- `references/troubleshooting.md`: HDR, HEIC and photo colour, missing filters or fonts, transcription, OS file-access errors, sync, loudness and render time.
- `references/example-plan.json`: one gift-reveal clip. `references/example-montage.json`: a day of clips and photos with chapters, polaroids and music.
