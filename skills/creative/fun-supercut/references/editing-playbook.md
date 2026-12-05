# Editing playbook

The script makes any plan look polished. Whether the edit is fun depends on what you choose to keep. These notes come from cuts that worked. Treat the numbers as starting points: an idea that serves the footage better wins over a default.

## Find the story first

Read the whole transcript and look at every contact sheet and photo before writing a segment. Most home clips hold one small story:

1. **Setup:** what is about to happen ("Operation: Surprise", walking to the room).
2. **Build:** curiosity, peeking, questions ("What's that?").
3. **Reveal:** the door opens, the box opens, the thing appears.
4. **Reaction:** the face, the laugh, the dance. This is the point of the clip.
5. **Payoff:** a closing beat (a wave, "take a photo!") into the end card.

The **hook** goes before all of it: 1.5-2 s of the best reaction, ramp-zoomed with a title word. Viewers decide in the first second whether to keep watching, so show the payoff first and then tell how it happened. Reusing those frames later is fine; they read as a callback.

## Supercuts from many files

- Start from `scan`. Its capture-time order and the gaps it marks between events usually show the chapters: a morning surprise, then a party three hours later. Ask the user which event they mean when a folder mixes several, rather than guessing.
- Leave out near-duplicate photos (burst shots, the same pose twice), blurred frames, screenshots and anything that does not belong to the event. Five strong photos beat fifteen similar ones.
- Tell it in time order after the hook. Each event becomes a chapter: a 1.5 s colour card ("Part 2" / "Party time!"), then its best clips and photos.
- Alternate media so the rhythm keeps changing: a clip with sound, then a photo or a pile of polaroids, then another clip. Two long clips back to back, or six photos in a row, sag.
- A longer edit is fine when the material is there, but every beat has to earn its seconds. Around 30-90 s suits a day of footage; much beyond two minutes, split it into separate edits.

## Cutting video

- Cut transit, not moments. Walking, waiting, fumbling, repeated takes and dead air are the first to go. A short source usually ends up at 60-80% of its length; a long one goes much lower.
- Cut on word boundaries from the transcript, leaving 0.05-0.1 s of air on each side. A word clipped mid-syllable sounds broken even when it looks fine.
- Speed up transit only: 1.5-2x for walking or setup with no speech you keep. Speech at 1.25x is acceptable when it is filler. Reactions and punchlines always play at 1x.
- When neighbouring segments show the same subject from the same angle, change the zoom between them (1.0, then 1.12, then 1.4) so the jump cut looks deliberate.
- Do not reorder events in a way that changes what happened. The hook is the one flash-forward, and it reads as one.

## Zooms

- Punch in (1.1-1.4) on faces during reactions and punchlines, and on the object at the reveal.
- Put `focus` on the face. Use `frames --grid` at the segment's midpoint and read off the fractions, then check the review sheet for clipped heads. A subject that moves a lot within the segment needs a smaller zoom or a shorter segment.
- Use a ramp zoom (`from`/`to`) for the hook and for slow builds. One ramp per edit is plenty.

## Photos

- 2-3.5 s each; hold the best photo longest. Under 1.5 s a photo reads as a flicker unless it is part of a deliberate fast burst.
- Every Ken Burns move needs a direction: from the detail to the scene (pull out, `from` 1.3 to `to` 1.05) for a reveal, from the scene to a face (push in) for a reaction. Read `focus` and `focus_to` off the gridded preview. The default slow push to the centre is safe but plain.
- A photo whose shape is far from the canvas (a landscape shot in a portrait edit) is shown whole over a blurred copy of itself. Do not force `cover` on it unless the subject sits in the middle third.
- Polaroids suit groups: two to four photos of the same moment drop onto one pile, each with a short handwritten caption ("Party table!", "The whole crew!"). Crop each polaroid square around faces, not the whole scene.
- A photo is silent. Give it music, a `flash` in (the shutter sound sells it), or a pop word that matches what is in it.

## Transitions

- Inside one moment, cut. A transition says "time or place changed", so a fade between two shots of the same reaction looks like a mistake.
- Use them at the seams: into and out of photos, between clips from different times, into each chapter card. `flash` into photos and polaroids, `slide` or `smooth` to move forward in time, `zoom` or `dip` into a chapter, `whip` between two energetic clips.
- Pick three or four kinds per edit and repeat them; a different transition at every seam looks like a template demo.
- Keep them short: 0.25-0.5 s. The default lengths are right for most cuts.

## Captions

- **Dialogue lines** are for speech worth reading: questions, answers and funny lines. Quote the words exactly as the transcript has them, after checking against the audio when the transcript looks unsure. Leave out filler and crosstalk. Children's speech is often misheard; caption only what you are sure of.
- **One label** near the start sets the premise ("Operation: Surprise", "Day 1 of swim class"). Keep it under about 22 characters.
- **Chapter cards** take a small label ("Part 2") and a title ("Party time!") in the middle of the colour card.
- **Pop words** (YAY!, WOW!, NICE!, hehehe!) go on peaks: a reveal, a laugh, a jump. Allow at most about one every 2-3 seconds, vary the position and tilt (between -10 and 10 degrees), and keep them off faces. A pop word does not have to be spoken, but it should match what is on screen.
- **Title** is the hook word, used once.
- Avoid names unless the user used them, even when a name is visible on a banner or a cake.
- A caption with no speech or peak behind it is clutter. If unsure, leave it out.
- Faces generally sit in the middle third of portrait phone footage, so default positions (labels at the top, lines at the bottom) usually clear them. Check the review sheet.

## Sound

- A whoosh into every speed-up and every jump in place or time. Do not add one to every cut.
- A soft pop (volume 0.3-0.35) when a punch-in lands. Pop and title captions bring their own pops, and sliding, wiping and flashing transitions bring theirs.
- The end card's flash plays a shutter, then a chime. Nothing else is needed there.

## Music

- Use the built-in bed for anything with photos or several clips: photos are silent, and a bed ties a montage together. Volume 0.25-0.3 with ducking keeps speech clear over it.
- Turn on `beat_sync` when there are photos or chapter cards, so their changes land on the beat. It never changes video timing.
- A single clip that is mostly talk or laughter is often better with no music at all. Its own audio is usually the best part of a family clip.
- Use the user's own track only when they supply the file and have the rights to it. Never add a commercial song they name; explain why, and offer the built-in bed or their own licensed file. They can also add a licensed track in the app they share to.

## End card

- Choose the clearest face with the best expression: eyes open, no motion blur. From video, scrub a few frames either side with `frames --at` at several close times; a sharp photo often makes a better card than a video frame.
- Crop tight: the subject's face and shoulders should fill most of the photo. A wide crop of a room makes a weak card.
- Caption in two to four words, in the user's voice when they gave you one ("Best surprise ever!", "Swim star!").

## Before you call it done

- Look at the review sheet frame by frame. Check for clipped text, captions over faces, captions shown with no speech, a zoom or crop that cuts off a head, sideways or washed-out photos, and an end card that misses the face.
- Check each transition with `frames --at` on output times just before, during and after it. No caption should be left hanging over the incoming shot.
- Read the output timeline against the transcript: every dialogue caption should sit inside its segment and match the words spoken there.
- Say plainly what you could not check. You cannot hear the result, so the user has to judge sound levels, the music balance and caption sync.
