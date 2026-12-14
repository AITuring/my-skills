---
name: artwork-mosaic-validation
description: Validate raw-editor artwork focus stacks and mosaics, including native quality gates, visual comparisons, and framing regressions.
argument-hint: "[dataset path]"
allowed-tools: Read, Grep, Glob, Bash
---

# Artwork Mosaic Validation

## When to use

Use for artwork focus-stack acceptance in a raw-editor checkout or comparison with Photoshop. Locate the project root from the current workspace or the supplied repository path. Do not infer full-material acceptance from a generated TIFF, unit tests, or a resource pass.

## Inputs / context

Check the current branch, task and acceptance reports, fixture identity, input digests, quality thresholds, and any frozen work. Treat prior fixture results as checkout-specific.

## Procedure

1. Read the relevant task and report records; distinguish implemented features, real-material acceptance, and gates that did not run.
2. Run input preflight before native processing; reject missing, non-file, or zero-byte sources unless explicitly listed in `expectedSkipped`.
3. Preserve existing quality thresholds and run expensive native trials in their required exclusive slot. Inspect closure, density, registration, and Quality Gate separately; record output, resource use, and failure states.
4. For determinism, compare repeated output hashes across the requested thread counts. A Quality Gate pass does not establish determinism.
5. Inspect a whole preview and relevant detailed crops when visual acceptance is requested.

## Efficiency plan

Start with reports and preflight before costly runs. Use bounded hypotheses and stop when their stated gate rejects them; do not expand searches or relax thresholds merely to manufacture a pass.

## Pitfalls and fixes

- Output SHA differs despite Quality Gate pass -> retain determinism failure and investigate the drift.

## Verification checklist

- Input preflight and fixture scope recorded.
- Relevant tests and real report fields checked; blocked or skipped gates explicitly identified.
- Output hashes compared when determinism is requested.
- Whole preview and relevant crops reviewed where visual acceptance is requested.
- Final acceptance status matches the available evidence.
