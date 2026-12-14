---
name: raw-editor-focus-stack-diagnosis
description: Diagnose a raw-editor real-image focus-stack failure, disconnected graph, crop, blur, or missing-source complaint without wasting time on premature full-stack runs.
argument-hint: "[source directory or RAW_EDITOR_FOCUS_STACK_PATHS]"
user-invocable: false
allowed-tools: Read, Grep, Bash
---

# Raw-editor real-image focus-stack diagnosis

## When to use

Use for `raw-editor` when a supplied focus stack visibly fails, a user says individual characters are sharp but registration fails, or a large stack has crop/coverage/blank-edge problems. Do not use as a general photo-editing workflow or to claim a fix without real-image acceptance.

## Inputs and preflight

1. Read the reported source directory or `$ARGUMENTS`; freeze a manifest before testing. Confirm source count, dimensions, formats, AppleDouble files, and any user-deleted/bad-frame exclusions. For external volumes, record file SHA256 values when practical and confirm the mount can remain available for the full acceptance run.
2. Record the exact reported visual defect and any user-named neighboring/overlap pairs. Treat “每一个字都至少有一张图里面是实的” as sharpness coverage, not proof of geometric overlap.
3. Inspect `git status` and the relevant files: `src-tauri/src/panorama_stitching.rs` and `src-tauri/src/panorama_utils/stitching.rs` before patching.

## Procedure

1. Locate the stage first: `match_image_pair` / graph construction and `build_focus_stack_stitching_order` for disconnected registration; `focus_stack_stitcher`, `detail_preserving_mosaic`, global canvas bounds, and `fill_focus_canvas_margins` for coverage/crop.
2. Run the smallest user-relevant pairwise registration check before any exhaustive run. Confirm whether the named pair gets a stable model, spatial support, residual, and enough inliers; for repeated brushwork, reject concentrated false matches.
3. If the small check supports expanding, run the real acceptance fixture with the frozen manifest:

   ```sh
   ORT_SKIP_DOWNLOAD=1 RAW_EDITOR_FOCUS_STACK_PATHS="..." cargo test --locked --manifest-path src-tauri/Cargo.toml --lib panorama_stitching::acceptance_tests::real_focus_stack_fixture_from_env -- --ignored --nocapture
   ```

4. For focused Rust gates, use `ORT_SKIP_DOWNLOAD=1` when the test intentionally avoids ONNX runtime download.
5. Inspect output and generated crops: count/report disconnected components for graph failures; check transformed source bounds, all source-backed content, heads/text/brushwork, local color, crop, blank-edge texture, fan-like rotation, and rectangular seams. Use `sips` downscaling if original large files cannot be previewed. For a fast diagnostic preview, use `RAW_EDITOR_STACK_ACCEPTANCE_RENDER_SCALE`, `RAW_EDITOR_STACK_ACCEPTANCE_PREVIEW_ONLY=1`, and `RAW_EDITOR_STACK_ACCEPTANCE_PREVIEW_EDGE`.
6. When strict matching leaves a few large components, cache preparations/alignment with `RAW_EDITOR_STACK_ALIGNMENT_CACHE` and inspect the exact component boundary before rerunning the whole stack. A coarse or filename-adjacent candidate is only a lead: require multi-layer feature/RANSAC geometry and visually validate any complete render.
7. Only edit after the failure stage is established. Make small patches, compile immediately, then repeat the frozen real-fixture check.

## Efficiency plan

- Cache the frozen manifest and the user-named overlap pairs in the working notes; do not regenerate paths from a stale directory listing.
- Start with two to a few targeted pairs. A 92-image bounded-memory/exhaustive candidate run can spend minutes before producing a useful diagnosis.
- If a retry shrinks but does not close the graph, stop broad relaxation. Cache the preparation data and test the remaining component boundary; reduced disconnected counts are not acceptance.
- Stop immediately if the user interrupts or corrects the relevant path/pairs. Do not continue an old experiment.

## Pitfalls and fixes

- `Failed to read image ... Invalid file` for a deleted frame: remove it from the manifest after confirming the deletion is intentional; do not label it an algorithm failure. If the path is on an external volume and the mount disappeared or hashing reports `No such file or directory`, restore stable storage and rerun against the frozen manifest before diagnosing a regression.
- Pairwise successes but no whole-stack result: require a connected-component report plus output/visual acceptance; pairwise logs alone are insufficient.
- A coarse NCC or filename-adjacent bridge appears plausible: repeated seals/brushwork can create false geometry. Do not admit it as final scan-position evidence; require consistent multi-layer geometry.
- Scope errors after a patch: check the function boundary and compile after each small patch.

## Verification checklist

- Manifest reflects real remaining sources and intentional exclusions.
- External source media remained mounted for the full run, or any mount failure is reported as an environment boundary rather than an algorithm result.
- User-named overlap pairs were checked before a full run.
- Graph diagnosis includes connected/disconnected evidence, not only feature counts.
- Output/crops were visually checked for full source coverage, detail ownership, tone, crop, and texture fill.
- Any claim of a fix is backed by a completed real-source run and visual acceptance; otherwise report the unresolved boundary.
