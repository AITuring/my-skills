---
name: exhibit-label-photo-renaming
description: Rename museum object RAW/JPEG photos from exhibit labels, neighboring frames, catalogs, and official collection records. Use for museum photo batches that need evidence-backed descriptive filenames.
---

# Museum object photo renaming

Rename only objects that can be matched to dependable evidence. A label may cover several artifacts; a photo may include only part of a label. Match the pictured object, not merely the nearest text or a similar catalog title.

## Naming contract

Follow the user's specified pattern. Unless the user specifies otherwise, use `时代-名称-出土地-馆藏-原图片名`; omit any unknown field, including provenance or collection. Keep the original camera number, extension, and suffix such as `_1`. Do not treat the exhibition venue as the holding institution. Prefer the exhibit label's Chinese wording for the object name; use an official collection record to resolve ambiguity or correct an evident mismatch.

## Evidence workflow

1. Inventory source RAW files, finished images, label photos, and already-renamed files. Match finished images to RAW by camera number when available, then verify visually. Record each candidate source, proposed target, and evidence before changing names.
2. Make numbered contact sheets to locate object groups and sequence transitions. Inspect full images for labels within the frame, including small corner fragments. Inspect neighboring frames on both sides; shot order narrows candidates but does not prove identity.
3. For RAW, extract a usable embedded JPEG with `exiftool -b -JpgFromRaw "$RAW" > "$PREVIEW"` when available. Enlarge or crop label text and distinctive object details before OCR or visual comparison. Do not rely on a low-resolution `PreviewImage` alone. If Swift Vision fails on its module cache, use `CLANG_MODULE_CACHE_PATH=/tmp/codex-swift-cache` for the focused OCR run.
4. Associate each label entry with the exact object by shape, construction, decoration, orientation, color, damage, attachments, and display position. A shared card can have multiple titles and accession numbers; map them individually. Check other views of the same object, and distinguish a different artifact at a sequence boundary.
5. Where a label gives an accession number, search the holding museum's official collection page by that number. Compare its image and record with the photo, including unique details rather than the general type. If an official page lacks a usable image, the label and object details must still make the match clear. Use catalogs or institutional sources for other collections. Similar online objects are not sufficient evidence.
6. Capture the supported era, object name, findspot, and holding institution. Do not infer a findspot or owner from nearby objects, a venue, or a photo folder name. If a source conflicts with the label, investigate the accession number and object image; leave the name unchanged if the conflict remains.

## Apply and verify

- Group confirmed photos by object and prepare a source-to-target table with a short evidence note or official URL. Separate uncertain candidates; do not rename them.
- Before each move, verify that the original exists, the target does not exist, and the file was not already renamed in an earlier run. Check hidden sidecars such as `._*` only as filesystem artifacts, never as original photos.
- For a batch, validate every target and collision before starting. Rename in place only when the user's request authorizes it and the filesystem permits it. Preserve a durable success log or manifest so an interrupted run can resume safely; record each completed move immediately.
- Re-inventory original and renamed names after the run. Confirm the intended count, unchanged uncertain files, and representative images in every named object group. Report what changed, the decisive evidence, and what remains uncertain without calling a partial run a missing-file failure.

Stop on an ambiguous match. Ask the user about a specific unresolved image only when their answer would distinguish plausible candidates; otherwise leave its original filename.

For interrupted batch recovery, collision checks, and full post-rename reconciliation, see [extended workflow](references/extended-workflow.md).
