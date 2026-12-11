# Prompting Nano Banana 3

[Google's guide](https://ai.google.dev/gemini-api/docs/image-generation) and [Sulat's December 2026 comparison](https://news.sulat.com/2026/12/09/nano-banana-3/) agree on a useful distinction: a scene description tells the model where things go; a keyword list invites it to add props. Sulat's two-sample tests found accurate menu prices on 3, but also an unrequested subtitle and ambiguous chess pieces. Use those as inspection cues, not quality guarantees.

## New compositions and exact copy

Brief it as you would a photographer: subject and action, setting, where each element sits, lens or medium, lighting, then what the image is for. For example: “A ceramic cup on a worn table beside a rain-streaked window. Focus on the rosetta in the foreground; the street lights behind the glass dissolve into amber circles.” For a wide banner, describe one uninterrupted scene and reserve quiet space where the surrounding page will place its text.

For a sign, menu or slide, write the approved copy **before** designing the image. Quote every string including prices, punctuation and macrons. Specify where it goes and close with “Show exactly these lines and nothing else. Keep the capitalisation and punctuation as written.” If the audience will edit the headline, ask for live SVG text and check that the words appear in `<text>` elements rather than paths or embedded pixels.

## Infographics

Keep the requested count, channel, ratio, palette and copy, including nonstandard choices such as a dark radial layout. State the ratio in the prompt and request. Group information by the reader's task: paired blocks for a comparison, or a single axis with supplied units and scale for a trend. Give exact values, labels and qualifiers. Use only supplied or verified data. A bigger image doesn't correct a wrong denominator.

Inspect the result at delivery size. Look for invented icons, headings, shortened attribution and text that loses contrast on a phone. Use labels or shapes as well as colour; supply a text equivalent for publication. Use a deterministic chart, type overlay or vector diagram when the geometry, scale or typography must be exact. For prompt-only briefs, deliver the prompt and any requested text equivalent without rendering.

## Edits, references and cutouts

Name the change and list the invariants: “Recolour only the upholstery to #1E6B4F. Keep the seams, silhouette, cast shadow and room exactly as shown.” Sample the returned colour when accuracy matters. A masked edit constrains location; naming the hex still does not guarantee a pixel-exact swatch. If mirroring solves handedness, first check that it won't reverse writing, logos or other asymmetric details.

For several references, number them and assign each a job: “Image 1 supplies the product and label. Image 2 supplies lighting only. Place the product on the shelf in Image 3.” In follow-ups, restate distinguishing features, such as the single earring. If they drift, restart from the best image rather than compounding the error.

For object extraction, say whether to centre the cutout or leave it at its original coordinates for later compositing. For glass, hair or smoke describe the partially transparent region. For ambiguous targets send the clean image first and an annotated copy second; ask to isolate the indicated object without copying the markup. For decomposition, identify the background and foreground groups, specify z-order, and prohibit recentering or cropping individual layers.

For depth, normals or instance maps, specify what surface you mean (the sheet of a crumpled print versus the person pictured on it). Ask for one lossless map per requested output and describe the encoding. Use Google's [dense perception templates](https://ai.google.dev/gemini-api/docs/image-generation#promptable-dense-visual-perception) for machine decoding. A plausible grayscale rendering alone is not calibrated depth.

For grounded images, name the search, the fact or appearance to extract, and how to show it. Check the returned sources and the image separately. Image Search grounding does not support real-world images of people as references.
