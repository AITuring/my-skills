
# Exhibit-label photo renaming

## When to use

Use for external-volume museum-photo batches when the user wants descriptive filenames supported by nearby exhibit labels, in-frame labels, sequence context, and reliable institutional sources. Typical cues: “按展牌命名”, “还有几张可以继续命名”, or a folder of `DSC` RAW/JPEG files. Do not use when the task merely asks to inspect metadata, or when evidence is too weak to identify the pictured object.

## Inputs and preflight

1. Confirm the exact input/output directories, whether source files may be renamed in place, the required naming order, and required preservation of `DSC` numbers or suffixes such as `_1`.
2. Inventory files and create a read-only mapping from finished images to their candidate RAW/label sequence. Treat filename order as a lead, not proof.
3. Extract full embedded previews when needed, then make inspectable reduced copies/contact sheets:

   ```sh
   exiftool -b -JpgFromRaw "$RAW" > preview.jpg
   sips -Z 1600 preview.jpg --out preview-1600.jpg
   ```

   Do not use low-resolution `PreviewImage` as the sole OCR evidence.
4. Check every candidate image for in-frame labels, then inspect its preceding/following frames and object form. A single label may describe several objects.

## Procedure

1. Build a proposed rename table: source path, target path, evidence (label / in-frame label / sequence / institutional source), and confidence. Only write confirmed fields; do not convert an exhibition venue into a collection or invent missing provenance.
2. Refresh the live inventory; for each tentative target, assert the source exists, target does not, and filename byte length is valid. Record source size and mtime. Also search for already-renamed target-prefix files so a prior partial run is not reported as missing.
3. Present or record the full plan count before mutation. Leave weak matches unchanged; “不可靠就跳过” is the default.
4. Rename with a script that appends source, target, and evidence to a success log immediately after each completed move. On macOS use `renamex_np` with `RENAME_EXCL` when available; fallback checks target absence. Preflight alone is not an atomic no-overwrite guarantee.
5. Re-inventory both original `DSCxxxxx` names and new target-prefix files. Reopen a sample across each object group to confirm the label/object association and filename fields. Compare expected and actual directory membership and verify original size/mtime; reconcile the log, command-reported total, and filesystem counts before reporting completion.

## Efficiency plan

- Start with `exiftool -b -JpgFromRaw`, contact sheets, and in-frame labels; these are more reliable than repeatedly trying low-resolution previews.
- Work by contiguous sequence groups, but never apply a label to a complete run without visual object confirmation.
- Cache the proposed rename table and append-only success log. On restart, classify each source as unprocessed, renamed, collision, or uncertain before doing more work.
- Stop naming a group when the label/object association becomes ambiguous; return the retained original names and evidence boundary instead of searching indefinitely.

## Pitfalls and fixes

- `PreviewImage` OCR is blank or inaccurate -> extract `JpgFromRaw`, enlarge/rotate/crop with `sips`, then inspect again.
- A second run says images are missing -> the first run may have partly renamed them -> check planned target-prefix names and success log before treating it as failure.
- A venue is known but collection is not -> omit the collection field; do not write “馆藏” without evidence. Apply a user-provided collection rule only within its stated range, preserving existing collection fields.
- Snapshot a fresh inventory and reconcile paths, sizes, modification times and flags; log completed renames and retain uncertain files. Metadata preservation does not prove identification.
- User transcription can resolve an unreadable label: verify its exact sequence, then update names and records. Rename sidecars only with verified same-directory basename correspondence.
- OCR is garbled or merges labels -> use brightness-enhanced previews and contact sheets; compare object shape, adjacent labels and frame order, and retain originals where association is not reliable.
- The displayed batch totals and final count disagree -> trust neither total alone; count the append-only log and remaining generic `DSC*.ARW` files, then report the reconciliation boundary.

## Verification checklist

- [ ] User naming contract and in-place rename authority are confirmed.
- [ ] Every changed file has source/target existence and collision checks.
- [ ] Each name is supported by label/in-frame-label evidence plus sequence/object validation.
- [ ] Unknown fields and uncertain objects were left out rather than guessed.
- [ ] A durable success log distinguishes renamed items from unprocessed originals.
- [ ] Post-run inventory checks both source names and renamed targets.
- [ ] Reported rename count reconciles with the log, command outputs, and remaining generic sources.
