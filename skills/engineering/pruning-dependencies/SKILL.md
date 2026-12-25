---
name: pruning-dependencies
description: Audits direct and transitive dependencies for removal. Runs on additions, upgrades and dependency upkeep.
---

# Pruning dependencies

Make each third-party package earn its place. Try deletion, then existing code or a built-in on the oldest supported target, then a small local function. Write only the behaviour the caller needs. Don't copy upstream code or recreate unused generality.

Find, audit and review requests are read-only. With a summary or partial export, answer from that evidence. Don't search parent directories for missing projects. Say which workspaces, graphs, targets and builds are missing.

**Unknown savings are not zero.** Without comparable before/after builds, say “byte savings unknown” once and omit per-package sizes, even for retained packages. A smaller dependency graph doesn't establish a smaller bundle or faster build.

## Pair every proposed cut with its acceptance check

Even in a short review, finish each recommendation with **“Verify:”** and the specific comparison that could rule it out. Propose the check in reviews. Report actual results for changes you made.

- **Library or feature:** Include both checks: which other parent could still pull it in, and which caller output must match on a real input and an edge case. A replacement drops one path. It only removes the package if the new resolution shows no other paths.
- **Undeclared import:** Replace the use or declare it directly before dropping its parent. A stale install can hide a broken import. Example: “Verify: from a clean install without the parent, run `reports/build` and compare the generated report.” Name the actual importing entrypoint.
- **OS package:** Identify the stage, invoked binaries, linked libraries and runtime data. A builder-only change doesn't imply a smaller final image. Never uninstall from the host to test a hypothesis. For a command replacement, specify a success and a failure: “Verify: compare quoted output, stderr and exit status for a valid value and a missing field.”

## Check additions and upgrades in passing

Check the affected packages when adding or reviewing dependencies, during upgrades and during housekeeping even if versions don't change. Include bot and lockfile changes. Compare resolutions for new transitive trees, overlapping utilities, unused features and polyfills the supported runtime has outgrown. Don't delay security fixes.

Honour an explicitly required package. If choosing one, name the obligation that justifies it. Keep unrequested cuts advisory and brief. Example: “Ship the patch. The importer only reads plain text, so consider the core build separately. Verify: check for other parents of the archive library before counting it as gone, and compare UTF-8 output and decoding errors.” Skip the report if there's no worthwhile finding.

## Follow the callers

For “all”, reconcile manifests and workspace members with the resolved graphs. Account for each direct declaration by owner and scope and its transitive paths. Give coverage counts and remaining gaps. For a named package, stay with its consumers and parents.

Trace entrypoint, symbol, options, inputs and observable results. Check wrappers, aliases, public types, re-exports, config-loaded plugins, scripts, code generation, side effects and peer requirements before calling anything unused. A transitive package needs a change at an edge you control: identify every introducing parent and the supported feature switch, extra or parent change. A local rewrite of a leaf doesn't change third-party callers.

For a **keep**, cite the file or symbol, input and obligation a replacement would inherit. Use vetted implementations for cryptography, authentication and sanitisation. A parser alone doesn't enforce a security policy. Changing standards or data sets, accessibility interactions and cross-platform quirks can justify a one-call dependency.

Rank cuts by maintenance and supply-chain cost avoided versus code, tests, future updates and failure risk inherited. Lead with the strongest reversible change or why none qualifies. Show where the replacement belongs and enough code to judge it.

## Count only what loses its last path

Compare reachable instances from all roots before and after each cut, alone and together. Exclude stale records, deduplicate cycles and shared paths, and separate additions from removals. Keep production, full installs and target-specific configurations separate.

Report **versioned instances** by default. Skip name totals unless asked. A name disappears only if no version survives in that scope. For example, dropping `colour@1` while a dev tool keeps `colour@2` removes one instance and zero names from the full install.

For a complete resolved graph with shared paths, run the [root ownership tool](scripts/root_owners.py) with `python3 scripts/root_owners.py graph.json` from the skill directory. It takes a file for one scope, not stdin or a raw lockfile. Use a supplied graph or export one from the resolver. For partial evidence or a change to a feature rather than a whole root, trace the known paths directly. Example input:

```json
{
  "roots": {"web:badges": "badges@3", "worker:labels": "labels@2"},
  "edges": {"badges@3": ["colour@1"], "labels@2": ["colour@1"], "colour@1": []}
}
```

Label each direct declaration, including retained ones. Preserve version, source, target and peer context in instance IDs and list every leaf explicitly. A group disappears only if **all** its roots go and other edges stay fixed. `unreachable` is outside the baseline. Check the export against the resolver: missing edges can make shared packages look exclusive.

## Prove an authorised removal

Remove the dependency from the caller, manifest and resolved install. **Leave local package sources (such as `vendor/`) intact** unless the user separately requests their deletion. Let the package manager clean the install. If a tool asks for confirmation, stop that operation. Changing flags, scripts or tools to get past the prompt still requires approval.

In an isolated copy, inspect hooks and keep credentials and shared services out. When the project has a lock, **run its clean locked install twice**: once before editing and once after regenerating the lock. For example, in an offline npm project with hooks disabled:

1. Run `npm ci --offline --ignore-scripts` and exercise the unchanged caller on a success and a discriminating edge or error. A missing module is a setup failure, not a baseline.
2. Update the caller and manifest in one reversible change. Regenerate the lock with `npm install --package-lock-only --offline --ignore-scripts`. Inspect unrelated churn. Don't hand-edit locks, force incompatible overrides or create links manually.
3. Run `npm ci --offline --ignore-scripts` **again**, then replay the same cases and check configured and downstream consumers. An incremental install, prune or green test alone doesn't count. Recheck resolution and run the relevant project gates.

Get agreement before changing public behaviour, supported targets or stored or wire formats. Report both installs, actual outcomes, remaining gaps and how to revert the code, manifest and lock together.

Use the project's pinned tools. The npm example was checked on 2026-12-25 with npm 11.21.3 ([clean install](https://docs.npmjs.com/cli/v11/commands/npm-ci), [install](https://docs.npmjs.com/cli/v11/commands/npm-install)). If a command differs, check local help and version-matched official docs and propose a sourced correction to the canonical skill.
