---
name: pruning-dependencies
description: Audits direct and transitive dependencies for removal. Runs on additions, upgrades and dependency upkeep.
---

# Pruning dependencies

Make each third-party package earn its place. Find the smallest piece of behaviour the application needs, then show which dependencies would actually disappear if the application owned that behaviour. A single import can hide a protocol. A hundred calls can all go through one trivial wrapper.

## Check additions and maintenance in passing

Apply this check automatically when proposing, introducing or reviewing a new dependency, upgrading packages or doing dependency housekeeping. Include changes made by automation and new transitive packages in lockfile diffs. Stay within the affected packages, their callers and the paths that keep them installed. General dependency housekeeping covers the maintained set even if no versions change.

- **Before adding:** name the needed behaviour. If the choice is yours, use an existing capability or a small, demonstrably simpler local implementation unless a package buys something concrete. If the user required a particular package, honour that choice and flag a better alternative separately.
- **During maintenance:** compare the old and new graphs. Look for newly pulled trees, now-redundant polyfills and wrappers, overlapping utilities and optional features the app never uses. Check what the supported runtime or upgraded framework now provides. Don't delay a security fix to attempt a rewrite.
- **When reporting:** surface a worthwhile cut briefly with the caller, alternative, actual or projected impact and one risk or check. Explain the deciding reason for a new package you chose. Otherwise skip the routine audit report. Leave unrequested removals and rewrites as suggestions.

For a dedicated audit, give the full findings below. A request to find, audit or rank is read-only. A request to implement covers the named scope, not every opportunity discovered along the way.

## Account for the whole request

For “all”, reconcile the first-party manifests and workspace members with the resolved graphs. Account for every direct declaration by owner and scope, even if grouped by a common verdict. Cover transitive packages through the paths that bring them in. Identify missing graphs, targets, dynamic consumers and unreviewed areas; give coverage counts and the next unchecked area if partial. For a named package, follow its consumers and parents without widening the audit.

Separate production, development/build and optional or platform-specific installations. Use the project's pinned tools, lockfiles and supported targets. A lock entry, an installed instance and code in a deployed artefact answer different questions. For system packages in a build or image, check invoked binaries, linked libraries, runtime data and the final image separately. Never uninstall from the host to test a hypothesis.

Trace the **actual use** from entrypoint to symbol, options, inputs and observable result. Check wrappers, aliases, re-exports, public types, config-loaded plugins, scripts, code generation, side-effect registration and peer requirements before calling anything unused. Look for application imports of undeclared transitives that only work because another package installs them. An unused-dependency scanner supplies leads, not verdicts.

## Count only what loses its last path

For each proposed change, compare reachability from **all remaining roots** with the baseline in the same scope. Keep distinct resolved versions, sources, targets and peer contexts separate. Count each lost instance once, even through diamonds or cycles. Separate dropped declarations, vanished instances and package names gone entirely. Exclude already unreachable entries. Account for new dependencies and version changes separately.

For example, `web → badges → colour@1` and `worker → labels → colour@1` share one instance. Dropping `badges` alone saves one instance; dropping both parents saves three in total. If another tool keeps `colour@2`, the name survives. Look for joint wins even when each individual cut looks poor. Recalculate after each change.

When shared paths make the count uncertain, run the bundled [root ownership tool](scripts/root_owners.py) with `python3 scripts/root_owners.py graph.json` from the skill directory. It takes a **resolved** graph for one scope, not a raw lockfile. Export it programmatically from the project's resolver; don't reconstruct missing edges from package names. Example input:

```json
{
  "roots": {"web:badges": "badges@3", "worker:labels": "labels@2"},
  "edges": {"badges@3": ["colour@1"], "labels@2": ["colour@1"], "colour@1": []}
}
```

Give each direct declaration a unique label, including retained declarations. Use exact instance IDs and list every leaf explicitly. Each output group lists the roots that must **all** go to lose its instances if other edges stay fixed. For a proposed set, include every group whose roots are a subset of that set. `unreachable` is outside the baseline. Missing roots or omitted edges can make shared packages look exclusive. Check the export against the resolver. If it cannot represent the target, use native before/after graphs instead.

A transitive dependency needs a change at an edge you control. Trace it back to each introducing parent. Look for an unnecessary feature, extra, adapter or default enabled upstream, even when the parent must stay. Show the supported switch or parent change that cuts that path. Writing a local version of the leaf does nothing for a third-party caller. Never delete lock entries by hand, force an incompatible override or rely on a hoisted copy. Graph projections cannot predict re-resolution, feature unification or peer changes.

## Decide what to own

Try deletion first, then an existing project primitive or supported platform API, then a small domain function. Check the **oldest supported target**, not just the installed runtime. For a proposed function, give its home, inputs, outputs, failure behaviour and enough of the implementation to judge the work. Write it from the caller's contract. Don't copy upstream code, vendor a package under a new name or recreate unused generality.

Look for a narrower contract the application already enforces. For example, a label formatter that receives validated non-negative integers and a fixed English suffix may need only a branch for `1`. Find the validator and the language boundary. If it also formats arbitrary translated counts, the team would take on locale rules and updates. Find the counterexample that breaks the obvious rewrite before recommending it.

For each **keep**, identify the concrete obligation the package handles here and why the platform or local code falls short. Maintained security boundaries, hostile-input parsing, changing standards or data sets, accessibility interactions and cross-platform quirks can justify a one-call dependency. Use vetted implementations for cryptography, authentication and sanitisation. A thin wrapper around a suitable platform primitive may still be removable. If evidence is missing, state what would settle it rather than guessing either way.

Rank by cost actually avoided versus code, tests, future updates and failure risk the team inherits. Include supply-chain exposure such as install hooks or native builds, even when bundle impact is zero. Don't infer bytes, speed or security improvements from package counts. Measure claimed gains on comparable builds, workloads or artefacts.

In a dedicated audit, lead with the strongest reversible change or the reason none qualifies. For each proposal link the declaration, caller and relevant dependency paths, show the replacement, what leaves and what stays, and name a check that could disprove it. Distinguish projected savings from measured results. Group shared cuts once. Separate decisions ready to implement from those needing evidence or a change to the product contract.

## Prove an authorised removal

Capture the baseline before changing the dependency. In a disposable environment, compare old and new behaviour through the same application boundary. Use real input shapes and the discriminating edge cases: for example, order and duplicates, Unicode, mutation, rounding, error types or cancellation. Derive expectations from callers and requirements too; matching an old bug isn't a requirement. Get agreement before narrowing public behaviour, dropping platform support or changing persisted or wire formats.

Change one independently reversible unit at a time. Update the owning manifest and regenerate the lock with the project's package manager. Inspect unrelated churn. Treat package hooks and build plugins as code execution: inspect and isolate them from credentials, shared data and real effects. If a required hook cannot run safely, report that gap.

Verify from a clean locked install without stale modules, global tools masking missing dependencies or cached build output. Exercise the affected application paths, including configured or downstream consumers, then run the relevant project gates. Recheck the resolved graph and any claimed artefact delta. Report regressions, skipped targets, residual paths and how to revert code, manifests and lock together. A green test against the old install proves no removal.

If a tool or API behaves differently, check its installed version and version-matched official documentation. Report the discrepancy and propose a sourced correction to the canonical skill rather than changing an installed copy.
