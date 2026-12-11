# Gemini API contracts for Nano Banana 3

Checked 2026-12-11 against Google's [image generation guide](https://ai.google.dev/gemini-api/docs/image-generation), [model page](https://ai.google.dev/gemini-api/docs/models/gemini-nano-banana-3) and [pricing](https://ai.google.dev/gemini-api/docs/pricing#gemini-nano-banana-3). All endpoints below use `https://generativelanguage.googleapis.com` and an `x-goog-api-key` header. Don't print the header, full image payloads or thought signatures.

## Interactions: generation and editing

`POST /v1beta/interactions`:

```json
{
  "model": "gemini-nano-banana-3",
  "input": "A die-cut sticker of an orange cat. Transparent outside the white outline.",
  "generation_config": {"thinking_level": "minimal"},
  "response_format": {"type": "image", "image_size": "1K", "aspect_ratio": "1:1", "background": "transparent", "mime_type": "image/png"},
  "store": false
}
```

`response_format.background` controls alpha (`auto`, `opaque`, `transparent`). The top-level `background` option controls asynchronous execution. Do not confuse them. Transparent output requires PNG; never force JPEG for an edit that must preserve alpha. Use `image/png` explicitly for lossless RGB maps too.

The **documented model tiers** are `1K`, `2K`, `4K`, `8K` (uppercase K). Read actual dimensions from the output, especially for wide ratios and upscales. Thinking levels are `minimal`, `medium` (default) and `high`. Minimal can still incur thinking tokens. Omit `max_output_tokens`; it isn't a spending cap for images. Allow at least 300 seconds for complex layers or large outputs.

| Operation | What changes in the request |
| --- | --- |
| Edit or composite | `input` is an ordered list of image blocks (`type`, `mime_type`, base64 `data` or Files API `uri`) and the edit text. Up to 14 reference images; Google describes fidelity for up to four characters and ten objects. |
| Continue | Supply `previous_interaction_id` from a stored turn and repeat the output settings and any system instruction. `store: false` is for one-offs. |
| Hard mask | On the base and mask image blocks set `annotations: [{"type":"image_metadata","reference_type":"base_image"}]` and `reference_type: "mask"` respectively. Mask must be a lossless PNG matching the EXIF-oriented base dimensions. White (>127) edits; at least one editable pixel. Use a 512×512 through 2K-budget base, aspect at most 8:1 in either orientation. |
| Decompose | One source, prompt naming the groups, source ratio, `mime_type: "image/png"`, `high` thinking for complex occlusion. Omit background or use `auto`: forcing `transparent` would remove the inpainted base. No task enum. |
| Layered SVG | `generation_config.image_config.task: "svg_layering"`. Single turn, no tools; request editable text explicitly. Expect a flattened preview **and** an `image/svg+xml` part. |
| Direct upscale | `generation_config.image_config.task: "upscale"`, image-only input and target `image_size` (`2K`, `4K`, `8K`). No text, tools or `aspect_ratio`; thinking has no effect. The 8K path requires a 2K-tier input (>2,048 patches of 32×32 or a long side ≥4,096). A smaller source can need a separately billed intermediate upscale. |

Read every `steps[].content[]` from `type: "model_output"` steps in order. Save image bytes according to each part's `mime_type`; don't rely on the first or last part being the deliverable. Ignore thought steps. A completed request with only a preview does not satisfy an editable-SVG request. [Interactions reference](https://ai.google.dev/gemini-api/docs/interactions).

## generateContent: grounding and batch

`POST /v1beta/models/gemini-nano-banana-3:generateContent` uses a different shape: `contents[].parts`, `generationConfig.imageConfig` (`imageSize`, `aspectRatio`, `background`, `task`), `thinkingConfig` inside `generationConfig`, and `tools: [{"googleSearch":{}}]` for search. Direct upscale uses `task: "UPSCALE"`; layered SVG uses `"SVG_LAYERING"`. A hard mask uses `imageMetadata.referenceType` on each image part (`BASE_IMAGE`, `MASK`). Don't paste these field names into an Interactions body.

Collect final `inlineData` parts and their MIME types, skipping `thought: true`. `groundingMetadata` holds the actual queries, sources and `searchEntryPoint.renderedContent`; a request with search enabled isn't proof a search happened. Keep attribution with the image. Use the returned image as a new reference to refine a grounded result.

Submit ordinary [batch](https://ai.google.dev/gemini-api/docs/batch-api) jobs to `:batchGenerateContent`, poll the returned batch name and check **each item** for an error before reporting its output. For references too large to inline use the [Files API](https://ai.google.dev/gemini-api/docs/files); uploading sends the original file to Google.

## Estimate the whole request

Standard USD per million tokens: input $1.50, text/thinking output $7.50, image output $30. Image tokens alone cost $0.0336 at 1K, $0.0504 at 2K, about $0.113 at 4K, $0.3402 at 8K. Add input and thinking; count all output parts. Batch token rates are half. Search charges can apply per query beyond the shared allowance. An estimate from returned usage is not a billing receipt.

On an unexpected 400, compare the request against the model-specific section in the live guide. `contract` checks schema drift with invalid requests; a server-wide enum list is not proof that each value works with this model. On 403/404, check the model ID and paid project access. On a timeout, the request may have run: don't spend again without remaining authorization.
