# Nano Banana 3 recipes

Run these commands from the skill directory. Use `generate --dry-run` to inspect the request without a key, upload or render. Python needs Pillow for local mask and upscale checks. The JSON summary names the files actually saved and estimates token cost.

## Keep the silhouette or constrain an edit

```bash
python3 scripts/nanobanana.py generate --ratio 1:1 --background transparent --out sticker.png 'An isolated folded red paper sailboat. Fully transparent outside its silhouette; no floor shadow.'
python3 scripts/nanobanana.py generate --ref shelf.png --ref marked-shelf.png --background transparent --out bottle.png 'Keep only the bottle circled in image 2. Use the clean pixels of image 1 at their original position and scale. Preserve glass highlights and translucency; omit the circle.'
python3 scripts/nanobanana.py generate --ref room.png --mask chair-mask.png --out room-edited.png 'Change the upholstery to #1E6B4F. Preserve the seams and cast shadow.'
```

For cutouts, inspect `magick sticker.png -alpha extract -format '%[fx:minima] %[fx:maxima]' info:` and composite over light and dark backgrounds. An all-white alpha plane means every pixel is opaque. For hard masks, orient the source first, then draw an opaque black-and-white PNG at exactly those dimensions. Compare masked and protected regions separately. If protected pixels must be identical, composite the returned edit onto the original through the mask locally.

## Choose raster layers or editable type

```bash
python3 scripts/nanobanana.py generate --task decompose --ref poster.png --ratio 3:4 --out stage.png 'Separate the empty stage, red curtain and dancer. Keep each group on the full original canvas.'
python3 scripts/nanobanana.py generate --task svg --ratio 1:1 --size 1K --out cover.svg 'Create a square screen-printed sailing club poster. One blue paper sailboat above the exact title "SAIL CLUB" in editable sans-serif text. No other words.'
```

Decomposition returns 3–6 registered raster layers, numbered from the inpainted base. Inspect the actual number, dimensions and alpha before stacking them in returned order. For parallax, keep the layers full-canvas; trimming transparent margins loses the original offsets. SVG layering instead returns `cover.svg` and `cover-preview.png`. Inspect the SVG as untrusted XML before embedding or rendering it. Look for live `<text>` and `<g>` groups, embedded rasters and external references. A correct-looking preview is insufficient if the editor needs to change the title.

## Upscale or generate a perception map

```bash
python3 scripts/nanobanana.py generate --task upscale --ref scan-2k.png --size 8K --out scan-large.png
python3 scripts/nanobanana.py generate --ref shelves.png --thinking high --out instances.png 'Segment each bottle in a distinct solid colour. All other pixels solid black. No borders, gradients or labels. Align to the source.'
```

Upscale takes only images. Check the dimensions of each result: requesting 4K on a 512×512 source can return 2048×2048. For perception maps, PNG is essential because JPEG changes the encoded RGB values. For metric depth use the exact distance-to-colour stops in Google's [depth prompt](https://ai.google.dev/gemini-api/docs/image-generation#monocular-metric-depth); state whether glass itself or the scene behind it defines the surface. For normals use Google's [camera-space axes and channel signs](https://ai.google.dev/gemini-api/docs/image-generation#surface-normals). Both are predictions; validate independently before using them as measurements.

## Continue, ground or batch ordinary images

```bash
python3 scripts/nanobanana.py generate --ref bottle.png --ref desk.png --ratio 4:3 --out product.jpg 'Place the exact product from image 1 on the desk in image 2. Match the light from the window.'
python3 scripts/nanobanana.py generate --continue INTERACTION_ID --ratio 4:3 --size 1K --out revision.jpg 'Move only the bottle to the right. Keep its label, the desk and the light unchanged.'
python3 scripts/nanobanana.py generate --search --image-search --ratio 3:4 --out takahe.jpg 'Use image search to check the beak and plumage of a takahē, then illustrate the bird in profile. Label it "Takahē".'
```

Continue only a stored interaction. Use `--no-store` for one-offs that need no history. Grounded requests use generateContent; check the queries and sources, preserve the `.search.html` attribution when provided, and refine via `--ref` rather than `--continue`.

For a catalogue that can wait, give `batch-submit jobs.jsonl --name catalogue` one object per line, e.g. `{"key":"teapot","prompt":"A cobalt teapot on a limestone shelf.","ratio":"4:5","size":"1K","thinking":"minimal"}`. Fetch the returned name with `batch-fetch batches/ID --out-dir catalogue --wait 1800`; exit 3 means still pending. Batch runs asynchronously at half the standard token price. For a 256px thumbnail generate at 1K and downsize locally, rather than requesting an undocumented tier.
