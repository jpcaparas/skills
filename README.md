# Skills

An installable collection of skills I find useful: engineering discipline, testing, agent workflows, writing and research, creative media, practical productivity, and a few playful detours. Each skill keeps its own purpose and detailed instructions while sharing one discovery and validation system.

Skills describe useful outcomes and real boundaries, leaving capable models room to choose their approach. Templates and style defaults are starting points, not universal requirements. When guidance becomes stale, skills consult relevant official or trusted sources and propose a correction to the canonical package rather than silently rewriting installed copies.

The category structure takes inspiration from [Matt Pocock's skills repository](https://github.com/mattpocock/skills), without copying its voice or skill prose.

Contributing? Start with the conventions and validation workflow in [AGENTS.md](AGENTS.md).

## Quick install

Install the full collection into the current project (the default):

```bash
npx skills add jpcaparas/skills
```

Install it globally only when you want the skills available across projects:

```bash
npx skills add jpcaparas/skills --global
```

For one skill, use the exact command beside its card below. To install a category, target its directory, for example `npx skills add jpcaparas/skills/skills/engineering`. Categories organise the repository; they are not invocation prefixes, and every existing `--skill` name remains stable. `SKILL.md` is the source of truth for each skill.

## Find a starting point

- Hardening a codebase? Start with `maintainable-code`, `strong-types`, and `maintainable-tests`.
- Auditing hidden lifecycle rules? Explicitly invoke `auditing-state-machines` for evidence-backed findings before refactoring.
- Paying for a whole package to call one function? Use `pruning-dependencies` to see what you can replace and what would actually disappear.
- Orienting yourself before a change? Try `zoom-out`, `eli12`, or `product-question`.
- Turning source material into something useful? Try `youtube-transcript-dossier`, `better-writing`, or `to-diagram`.
- Building visual output? Explore `interface-design-taste`, `modernize-ui`, `nanobanana`, or `oneshot-websites`; for videos and photos, `fun-supercut`.

## Category map

- [Engineering](#engineering) · [`skills/engineering/`](skills/engineering/)
- [Testing](#testing) · [`skills/testing/`](skills/testing/)
- [Agents](#agents) · [`skills/agents/`](skills/agents/)
- [Writing](#writing) · [`skills/writing/`](skills/writing/)
- [Research](#research) · [`skills/research/`](skills/research/)
- [Creative](#creative) · [`skills/creative/`](skills/creative/)
- [Productivity](#productivity) · [`skills/productivity/`](skills/productivity/)
- [Fun](#fun) · [`skills/fun/`](skills/fun/)

## Available Skills

### Engineering

#### `auditing-state-machines`

`npx skills add jpcaparas/skills --skill auditing-state-machines`

<p align="center">
  <img src="skills/engineering/auditing-state-machines/skill-card.png" alt="16-bit side-scrolling pixel art badge for auditing-state-machines" width="480">
</p>

Explicitly invoked, app-agnostic audits of hidden state machines across UI, services, persistence and background work. Reconstructs reachable transitions, guards, effects and recovery; separates proven defects from risks and useful existing code; and proposes the smallest explicit model with UX, DX and AX tradeoffs. Audit-first, with implementation only when authorised and no mandatory state-machine library.

#### `better-chezmoi`

`npx skills add jpcaparas/skills --skill better-chezmoi`

<p align="center">
  <img src="skills/engineering/better-chezmoi/skill-card.png" alt="16-bit side-scrolling pixel art badge for better-chezmoi" width="480">
</p>

Safe, version-aware chezmoi workflows for daily dotfile work, multi-machine templates, secrets, recovery, and searchable current official documentation.

#### `data-oriented-perf`

`npx skills add jpcaparas/skills --skill data-oriented-perf`

<p align="center">
  <img src="skills/engineering/data-oriented-perf/skill-card.png" alt="16-bit side-scrolling pixel art badge for data-oriented-perf" width="480">
</p>

Passive performance skill built on Jarred Sumner's (Bun) data-oriented design prompts. It applies flat arrays instead of hash tables, indices instead of pointers, hot data packed into index bits, structure of arrays, and redesign instead of caching. Measurement, preserved semantics, and a classify-before-delete rule for correctness-bearing caches keep it in bounds.

#### `eli12`

`npx skills add jpcaparas/skills --skill eli12`

<p align="center">
  <img src="skills/engineering/eli12/skill-card.png" alt="16-bit side-scrolling pixel art badge for eli12" width="480">
</p>

Production skill for surgically explaining codebases, subsystems, and feature flows in accessible language, using grounded real-world analogies and concrete file anchors without flattening the technical truth.

#### `idiomatic`

`npx skills add jpcaparas/skills --skill idiomatic`

<p align="center">
  <img src="skills/engineering/idiomatic/skill-card.png" alt="16-bit side-scrolling pixel art badge for idiomatic" width="480">
</p>

Evidence-backed workspace audits and phased plans for aligning legacy code with its actual frameworks, libraries and paradigms. Protects fragile behaviour, distinguishes conventions from preferences, plans safe data preparation, and supports endorsement-first handoffs or authorised execution.

#### `implicit-token-savings`

`npx skills add jpcaparas/skills --skill implicit-token-savings`

<p align="center">
  <img src="skills/engineering/implicit-token-savings/skill-card.png" alt="16-bit side-scrolling pixel art badge for implicit-token-savings" width="480">
</p>

Production skill for minimizing context burn during coding sessions by preferring compact filesystem, git, test, and container commands, with verified local probes and clean fallbacks when preferred binaries are absent.

#### `jev-opportunities`

`npx skills add jpcaparas/skills --skill jev-opportunities`

<p align="center">
  <img src="skills/engineering/jev-opportunities/skill-card.png" alt="16-bit side-scrolling pixel art badge for jev-opportunities" width="480">
</p>

Explicitly invoke this skill to evaluate TypeSafe Jev for a new workflow or an existing integration. Compare routing, verification, retrieval and image checks against the current path. Replay labelled decisions offline to see which actions a model upgrade would change. Live experiments require approval.

#### `maintainable-code`

`npx skills add jpcaparas/skills --skill maintainable-code`

<p align="center">
  <img src="skills/engineering/maintainable-code/skill-card.png" alt="16-bit side-scrolling pixel art badge for maintainable-code" width="480">
</p>

Passive production skill for keeping generated code maintainable, properly decomposed, strongly typed where the codebase supports it, resilient to production failures (jobs, queues, retries, observability), and easy to isolate in tests through replaceable dependency boundaries. It also covers turning a recurring mistake into a validator, normalizer, fixture or CI check.

#### `pruning-dependencies`

`npx skills add jpcaparas/skills --skill pruning-dependencies`

<p align="center">
  <img src="skills/engineering/pruning-dependencies/skill-card.png" alt="16-bit side-scrolling pixel art badge for pruning-dependencies" width="480">
</p>

Checks new dependencies, upgrades and housekeeping for packages you could drop in favour of built-ins or a small local function. On request, audits the whole app and ranks replacements by the work they save and the behaviour you would have to maintain. Traces shared dependencies to show which packages disappear together and verifies requested removals against a clean install.

#### `ripgrep`

`npx skills add jpcaparas/skills --skill ripgrep`

<p align="center">
  <img src="skills/engineering/ripgrep/skill-card.png" alt="16-bit side-scrolling pixel art badge for ripgrep" width="480">
</p>

Production skill for making `rg` the default search tool instead of `grep`, covering recursive text search, ignore-aware filename discovery via `rg --files`, config files, machine-readable output, and verified edge cases around globs, hidden files, multiline search, and PCRE2.

#### `strong-types`

`npx skills add jpcaparas/skills --skill strong-types`

<p align="center">
  <img src="skills/engineering/strong-types/skill-card.png" alt="16-bit side-scrolling pixel art badge for strong-types" width="480">
</p>

Passive always-on skill that eliminates type ambiguity — blind `??`/`||` fallback chains, `any`/`mixed` escape hatches, untyped signatures, and magic arrays — in any language with a usable type system, with per-language golden references and a heuristic ambiguity scanner, while deliberately not forcing typing onto languages that lack it.

#### `zoom-out`

`npx skills add jpcaparas/skills --skill zoom-out`

<p align="center">
  <img src="skills/engineering/zoom-out/skill-card.png" alt="16-bit side-scrolling pixel art badge for zoom-out" width="480">
</p>

Production skill for mapping unfamiliar code one layer up, covering relevant modules, callers, callees, entrypoints, boundaries, dependencies, evidence labels, unknowns, and concise next-read lists before editing or detailed explanation.

### Testing

#### `maintainable-tests`

`npx skills add jpcaparas/skills --skill maintainable-tests`

<p align="center">
  <img src="skills/testing/maintainable-tests/skill-card.png" alt="16-bit side-scrolling pixel art badge for maintainable-tests" width="480">
</p>

Passive production skill for writing and reviewing tests that read as living documentation, cover meaningful edge cases, explain legacy behavior, and stay maintainable for future developers. On request it also runs a bounded adversarial sweep of an existing suite: a risk ledger, attacks on malformed input, state, concurrency and dependency failures, stronger oracles, pruning only with comparative evidence, and a replayable regression for every confirmed defect.

### Agents

#### `bootstrap-agents-md`

`npx skills add jpcaparas/skills --skill bootstrap-agents-md`

<p align="center">
  <img src="skills/agents/bootstrap-agents-md/skill-card.png" alt="16-bit side-scrolling pixel art badge for bootstrap-agents-md" width="480">
</p>

Production skill for creating or replacing minimal, evidence-backed root agent guidance and an exact Claude import while preserving project-specific truth and capable-model judgment.

#### `scaffold-github-cloud-agent-environment`

`npx skills add jpcaparas/skills --skill scaffold-github-cloud-agent-environment`

<p align="center">
  <img src="skills/agents/scaffold-github-cloud-agent-environment/skill-card.png" alt="16-bit side-scrolling pixel art badge for scaffold-github-cloud-agent-environment" width="480">
</p>

Production scaffold-and-doctor skill for GitHub Copilot cloud agent environments that audits the repo, verifies the live GitHub Docs contract, and scaffolds or repairs `.github/workflows/copilot-setup-steps.yml` while separating repo-local fixes from GitHub settings changes.

#### `scaffold-hooks`

`npx skills add jpcaparas/skills --skill scaffold-hooks`

<p align="center">
  <img src="skills/agents/scaffold-hooks/skill-card.png" alt="16-bit side-scrolling pixel art badge for scaffold-hooks" width="480">
</p>

Universal `/scaffold-hooks` skill — the single hooks scaffolder for Claude Code, Codex, GitHub Copilot, Devin CLI, and OpenCode. Bundles each harness as a self-contained component, asks which harnesses to target (default all), writes one shared `hooks/` ports-and-adapters layout, and migrates legacy generated hook roots without colliding with custom hooks.

#### `secure-ai-agent-coding`

`npx skills add jpcaparas/skills --skill secure-ai-agent-coding`

<p align="center">
  <img src="skills/agents/secure-ai-agent-coding/skill-card.png" alt="16-bit side-scrolling pixel art badge for secure-ai-agent-coding" width="480">
</p>

Production skill for building, reviewing, and hardening AI agents, LLM applications, RAG systems, tool-calling workflows, and AI coding agents with secure-by-default controls, progressive review references, and a heuristic dangerous-pattern scanner.

#### `skill-creator-advanced`

`npx skills add jpcaparas/skills --skill skill-creator-advanced`

<p align="center">
  <img src="skills/agents/skill-creator-advanced/skill-card.png" alt="16-bit side-scrolling pixel art badge for skill-creator-advanced" width="480">
</p>

Outcome-led skill creator and library curator with optional blueprints, precise invocation, progressive disclosure, proportional verification, creative-alternative evals, evergreen source recovery, and consistent lifecycle updates.

### Writing

#### `azure-devops-wiki-markdown`

`npx skills add jpcaparas/skills --skill azure-devops-wiki-markdown`

<p align="center">
  <img src="skills/writing/azure-devops-wiki-markdown/skill-card.png" alt="16-bit side-scrolling pixel art badge for azure-devops-wiki-markdown" width="480">
</p>

Production skill for Azure DevOps wiki Markdown covering wiki-only blocks, Mermaid-safe authoring, code-fence language identifiers, and surface-specific support differences across Wiki, PR, README, Widget, and Done fields.

#### `better-writing`

`npx skills add jpcaparas/skills --skill better-writing`

<p align="center">
  <img src="skills/writing/better-writing/skill-card.png" alt="16-bit side-scrolling pixel art badge for better-writing" width="480">
</p>

Production writing system for drafting, rewriting, review, humanisation, and adaptation, with source-fidelity gates, publication-informed structural examples, long-prose digestibility, voice preservation, and a calibrated corpus of AI-like writing signals that never claims to determine authorship.

#### `client-report-from-commits`

`npx skills add jpcaparas/skills --skill client-report-from-commits`

<p align="center">
  <img src="skills/writing/client-report-from-commits/skill-card.png" alt="16-bit side-scrolling pixel art badge for client-report-from-commits" width="480">
</p>

Production skill for turning git commits and diffs since a resolved date into a feature-grouped client update, with evidence-backed date handling, repository checks, and a format suited to the audience.

#### `repository-readme-writer`

`npx skills add jpcaparas/skills --skill repository-readme-writer`

<p align="center">
  <img src="skills/writing/repository-readme-writer/skill-card.png" alt="16-bit side-scrolling pixel art badge for repository-readme-writer" width="480">
</p>

Production skill for creating and improving concise repository READMEs with first-use guidance suited to the project, repository-grounded commands, version-source guidance, and agent-safe wording that avoids brittle path inventories.

#### `simplified-technical-english`

`npx skills add jpcaparas/skills --skill simplified-technical-english`

<p align="center">
  <img src="skills/writing/simplified-technical-english/skill-card.png" alt="16-bit side-scrolling pixel art badge for simplified-technical-english" width="480">
</p>

Production skill for reference-backed or clearly bounded ASD-STE100 Issue 9 rewrites and audits of technical procedures, descriptions, and safety instructions, with terminology governance, protected-literal fidelity, and no unsupported certification claims.

### Research

#### `deepseek-search`

`npx skills add jpcaparas/skills --skill deepseek-search`

<p align="center">
  <img src="skills/research/deepseek-search/skill-card.png" alt="16-bit side-scrolling pixel art badge for deepseek-search" width="480">
</p>

Production skill for web search and page fetches through DeepSeek's Search and Fetch APIs at $0.75 per 1,000 successful requests, with live-measured traps such as dates written as midnight Beijing time, year-only `after:` filters that exclude the whole year, backslash-escaped fetch output, and a 5 requests-per-second account limit.

#### `exa-efficiency`

`npx skills add jpcaparas/skills --skill exa-efficiency`

<p align="center">
  <img src="skills/research/exa-efficiency/skill-card.png" alt="16-bit side-scrolling pixel art badge for exa-efficiency" width="480">
</p>

Production skill for using Exa (exa.ai) at the lowest sensible cost: `lite` search with highlights instead of the `auto` default, single-view `/contents`, fixed-effort or capped Agent runs, manual-first monitors, and an offline estimator whose tests reuse 60 live-billed requests.

#### `firecrawl-efficiency`

`npx skills add jpcaparas/skills --skill firecrawl-efficiency`

<p align="center">
  <img src="skills/research/firecrawl-efficiency/skill-card.png" alt="16-bit side-scrolling pixel art badge for firecrawl-efficiency" width="480">
</p>

Production skill for getting content out of Firecrawl for the fewest credits: the cheapest route per job, never `/agent` or `/extract`, a guard that prices requests before they are sent, and live-measured billing traps such as a one-page site crawl that billed 809 query-string variants.

#### `gemini-search`

`npx skills add jpcaparas/skills --skill gemini-search`

<p align="center">
  <img src="skills/research/gemini-search/skill-card.png" alt="16-bit side-scrolling pixel art badge for gemini-search" width="480">
</p>

Production skill for grounded, cited web search through Gemini's Grounding with Google Search and URL context at the lowest reliable cost, with live-measured traps such as skipped grounding, per-query billing fan-outs, silent 21-URL failures, and Deep Research and Pro models gated behind explicit permission.

#### `isitagentready`

`npx skills add jpcaparas/skills --skill isitagentready`

<p align="center">
  <img src="skills/research/isitagentready/skill-card.png" alt="16-bit side-scrolling pixel art badge for isitagentready" width="480">
</p>

Production skill for auditing repository agent readiness against Cloudflare's signals, combining scoped source and runtime evidence with optional official scan capture.

#### `markdown-new`

`npx skills add jpcaparas/skills --skill markdown-new`

<p align="center">
  <img src="skills/research/markdown-new/skill-card.png" alt="16-bit side-scrolling pixel art badge for markdown-new" width="480">
</p>

Production skill for markdown.new covering URL-to-Markdown conversion, file conversion, crawl jobs, the hosted editor, and live-tested edge cases.

#### `minimax-search`

`npx skills add jpcaparas/skills --skill minimax-search`

<p align="center">
  <img src="skills/research/minimax-search/skill-card.png" alt="16-bit side-scrolling pixel art badge for minimax-search" width="480">
</p>

Production skill for MiniMax's Token Plan web search API, turning "use MiniMax search to ..." into focused Google-style queries with compact, cited results, and documenting live-measured limits: at most ten results, a 32-word effective query, one honoured `site:` operator, HTTP 200 `base_resp` errors, a ~52-per-minute rate limit, and quota accounting.

#### `parallel-efficiency`

`npx skills add jpcaparas/skills --skill parallel-efficiency`

<p align="center">
  <img src="skills/research/parallel-efficiency/skill-card.png" alt="16-bit side-scrolling pixel art badge for parallel-efficiency" width="480">
</p>

Production skill for using Parallel (parallel.ai) at the lowest sensible cost: overrides its expensive defaults, picks the cheapest product and processor per job, prices Task, FindAll, and Monitor requests before sending, and explains uncancellable runs and notify-only spend limits.

#### `seo-analysis`

`npx skills add jpcaparas/skills --skill seo-analysis`

<p align="center">
  <img src="skills/research/seo-analysis/skill-card.png" alt="16-bit side-scrolling pixel art badge for seo-analysis" width="480">
</p>

Production skill for framework-agnostic SEO analysis and fixes in real codebases, covering crawlability, rendering, canonicals, robots directives, sitemaps, metadata, OG and social previews, structured data and information architecture, with a handoff brief for another session. It also carries Google's own dated guidance for AI Overviews and AI Mode, ecommerce and local details, and agent browsing, without unsupported AI-search hacks, plus a static page probe.

#### `synthetic-search`

`npx skills add jpcaparas/skills --skill synthetic-search`

<p align="center">
  <img src="skills/research/synthetic-search/skill-card.png" alt="16-bit side-scrolling pixel art badge for synthetic-search" width="480">
</p>

Production skill for Synthetic's zero-data-retention web search API, turning "use Synthetic search to ..." into focused queries with compact, cited results, and documenting live-measured limits: five results per search, a 4,096-character effective query, working `site:` operators, ignored body parameters, and hourly quota accounting.

#### `temporal-awareness`

`npx skills add jpcaparas/skills --skill temporal-awareness`

<p align="center">
  <img src="skills/research/temporal-awareness/skill-card.png" alt="16-bit side-scrolling pixel art badge for temporal-awareness" width="480">
</p>

Production skill for grounding a session in real system time and timezone, triaging whether a prompt needs live verification, converting relative dates into absolute dates, and avoiding stale-memory answers for models, prices, schedules, laws, and other volatile facts.

#### `youtube-transcript-dossier`

`npx skills add jpcaparas/skills --skill youtube-transcript-dossier`

<p align="center">
  <img src="skills/research/youtube-transcript-dossier/skill-card.png" alt="16-bit side-scrolling pixel art badge for youtube-transcript-dossier" width="480">
</p>

Production skill for converting YouTube video transcripts into structured dossiers with timestamped key topics, notable quotes, takeaways, and follow-up items. Fetches metadata via yt-dlp and transcripts via youtube-transcript-api, with language preference, cookie-based auth for restricted videos, and JSON/text/VTT output formats.

#### `zai-search`

`npx skills add jpcaparas/skills --skill zai-search`

<p align="center">
  <img src="skills/research/zai-search/skill-card.png" alt="16-bit side-scrolling pixel art badge for zai-search" width="480">
</p>

Production skill for Z.ai's web search, web reader, and Zread GitHub repository tools, routing "use Z.ai search to ..." through MCP on GLM Coding Plan quota by default, and documenting live-measured behaviour: rewritten queries, `site:` as a ranking hint, ignored domain filters, REST engines and per-call prices, a throttle at eight concurrent calls, and free quota checks.

### Creative

#### `elevenlabs-media`

`npx skills add jpcaparas/skills --skill elevenlabs-media`

<p align="center">
  <img src="skills/creative/elevenlabs-media/skill-card.png" alt="16-bit side-scrolling pixel art badge for elevenlabs-media" width="480">
</p>

ElevenLabs media generation and transformation across speech, dialogue, transcription, dubbing, sound effects, isolation, music, images and video. Includes sourced API contracts, a safe Python HTTP helper, offline regressions and explicit live-verification limits.

#### `fun-supercut`

`npx skills add jpcaparas/skills --skill fun-supercut`

<p align="center">
  <img src="skills/creative/fun-supercut/skill-card.png" alt="16-bit side-scrolling pixel art badge for fun-supercut" width="480">
</p>

Turns phone videos and photos into a shareable supercut from a JSON plan: a teaser hook, tight cuts, speed ramps, punch-in zooms, Ken Burns photos, polaroid piles, chapter cards, transitions, word-timed captions, synthesized sound effects, a royalty-free music bed and a polaroid end card. Scans folders for capture order and duplicates, converts HDR and HEIC locally, and keeps every file on the machine.

#### `interface-design-taste`

`npx skills add jpcaparas/skills --skill interface-design-taste`

<p align="center">
  <img src="skills/creative/interface-design-taste/skill-card.png" alt="16-bit side-scrolling pixel art badge for interface-design-taste" width="480">
</p>

Production skill for shaping web, app, and desktop interfaces with stronger hierarchy, cleaner typography, tighter color and surface systems, platform-aware interaction design, and redesign-first critique workflows that avoid generic AI UI defaults.

#### `modernize-ui`

`npx skills add jpcaparas/skills --skill modernize-ui`

<p align="center">
  <img src="skills/creative/modernize-ui/skill-card.png" alt="16-bit side-scrolling pixel art badge for modernize-ui" width="480">
</p>

Reworks the interface of an existing site or app so it is faster, better looking, accessible and consistent across browsers and viewports, with fallbacks and polyfills for older browsers. Four dials set the job: audit first, a mode (`preserve`, `refresh` or `reimagine`), the pages, and the browser floor. Before it edits anything it builds a catalogue of every planned change beside before and after renders from real browsers, and it rebuilds that catalogue against the finished work to catch regressions.

#### `nanobanana`

`npx skills add jpcaparas/skills --skill nanobanana`

<p align="center">
  <img src="skills/creative/nanobanana/skill-card.png" alt="16-bit side-scrolling pixel art badge for nanobanana" width="480">
</p>

Generates and edits images with Nano Banana 3. Make a sticker with real transparency, change just the masked part of a photo, split a scene into layers, or generate an SVG with editable text and a PNG preview. The helper also supports direct upscaling to 8K, multi-turn refinement, search-grounded visuals and half-price batch jobs.

#### `oneshot-websites`

`npx skills add jpcaparas/skills --skill oneshot-websites`

<p align="center">
  <img src="skills/creative/oneshot-websites/skill-card.png" alt="16-bit side-scrolling pixel art badge for oneshot-websites" width="480">
</p>

Production skill for launching one-shot website experiments through fresh isolated subagents, with a 100-prompt catalogue, same-prompt replicas, prompt provenance, and local-only static handoffs. It asks whether to run the existing gauntlet; declining produces generation-only output explicitly marked UNVERIFIED, without artifact or workspace checks.

#### `preventing-ui-slop`

`npx skills add jpcaparas/skills --skill preventing-ui-slop`

<p align="center">
  <img src="skills/creative/preventing-ui-slop/skill-card.png" alt="16-bit side-scrolling pixel art badge for preventing-ui-slop" width="480">
</p>

Standing guardrails for every UI task that reject decorative defaults, fake status, chat-context leakage, and redundant copy while preserving meaningful state and explicit brand intent. Requires scoped rendered verification.

#### `to-diagram`

`npx skills add jpcaparas/skills --skill to-diagram`

<p align="center">
  <img src="skills/creative/to-diagram/skill-card.png" alt="16-bit side-scrolling pixel art badge for to-diagram" width="480">
</p>

General-purpose process-modeling skill that turns convoluted engineering, scientific, and everyday concepts into one clear Mermaid diagram with matching Markdown source and a verified PNG export.

### Productivity

#### `adhd-friendly`

`npx skills add jpcaparas/skills --skill adhd-friendly`

<p align="center">
  <img src="skills/productivity/adhd-friendly/skill-card.png" alt="16-bit side-scrolling pixel art badge for adhd-friendly" width="480">
</p>

Portable ADHD-friendly communication and task support that reduces activation and working-state friction while preserving completeness, safety, user autonomy, and requested depth.

#### `azure-devops-create-work-item`

`npx skills add jpcaparas/skills --skill azure-devops-create-work-item`

<p align="center">
  <img src="skills/productivity/azure-devops-create-work-item/skill-card.png" alt="16-bit side-scrolling pixel art badge for azure-devops-create-work-item" width="480">
</p>

Production skill for drafting local Azure DevOps work item packets from loose context, using official Azure Boards work item types across the Agile, Scrum, CMMI and Basic processes, with manual QA scenarios.

#### `devils-advocate`

`npx skills add jpcaparas/skills --skill devils-advocate`

<p align="center">
  <img src="skills/productivity/devils-advocate/skill-card.png" alt="16-bit side-scrolling pixel art badge for devils-advocate" width="480">
</p>

Actively invoked devil's-advocate skill that steelmans an idea, argues the strongest honest opposing case, cross-examines assumptions, concedes successful rebuttals, and identifies the evidence that would settle the debate.

#### `product-question`

`npx skills add jpcaparas/skills --skill product-question`

<p align="center">
  <img src="skills/productivity/product-question/skill-card.png" alt="16-bit side-scrolling pixel art badge for product-question" width="480">
</p>

Production skill for answering product, PM, and stakeholder questions about app behavior by inspecting the codebase and returning concise share-ready plain-English responses for email, Teams, Slack, or product docs.

#### `travel-plan-spreadsheet-generator`

`npx skills add jpcaparas/skills --skill travel-plan-spreadsheet-generator`

<p align="center">
  <img src="skills/productivity/travel-plan-spreadsheet-generator/skill-card.png" alt="16-bit side-scrolling pixel art badge for travel-plan-spreadsheet-generator" width="480">
</p>

Production skill for turning messy travel notes, PDFs, screenshots, shopping asks, and fixed commitments into a polished `.xlsx` travel itinerary workbook with bookings, daily plans, prep/compliance tracking, pack and buy lists, source logging, and visible review flags.

### Fun

#### `oneshot-timeline`

`npx skills add jpcaparas/skills --skill oneshot-timeline`

<p align="center">
  <img src="skills/fun/oneshot-timeline/skill-card.png" alt="16-bit side-scrolling pixel art badge for oneshot-timeline" width="480">
</p>

Creates accessible, entertaining timeline websites through source-backed storytelling and topic-led visual design, with optional pastel and editorial-collage starting points. Each topic has one editable workspace and one portable artifact.

## License

[MIT](LICENSE). `adhd-friendly` adapts another MIT project, credited in its [third-party notices](skills/productivity/adhd-friendly/THIRD_PARTY_NOTICES.md).
