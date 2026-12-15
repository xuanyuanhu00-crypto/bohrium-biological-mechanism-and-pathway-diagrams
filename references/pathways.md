# Biological pathway workbench

## Runtime and interface

`pathway.py` and its SVG composer require Python 3.9+ and use the standard library. Run from the actual case paths. Install one available SVG renderer for previews, preferably Inkscape 1.x or `rsvg-convert` 2.x, or CairoSVG 2.7+ with system Cairo. Use Poppler `pdfinfo`, `pdftotext`, `pdffonts`, and `pdftoppm` for PDF checks if available. Discover installed fonts before selecting a specific face, particularly for Greek characters and CJK labels. Font files should be available in the rendering environment and follow the requested embedding conditions.

```sh
python3 /skills/weekly-skill/scripts/pathway.py /app/work/pathway.json --svg /app/output/pathway.svg --audit /app/output/content-map.json
python3 /skills/weekly-skill/scripts/figure_io.py export /app/output/pathway.svg --png /app/output/pathway.png --pdf /app/output/pathway.pdf --dpi 300 --audit /app/output/export-check.json
python3 /skills/weekly-skill/scripts/figure_io.py diff /app/work/original.svg /app/output/pathway.svg --audit /app/output/edit-record.json
```

The spec takes `title`, `width`, `height`, `width_mm`, `font`, `compartments`, `entities`, `interactions`, and `evidence`. Dimensions `x`, `y`, `w`, `h` use SVG user units and start at the top left. `width_mm` controls physical export size. A region has `id`, `label`, coordinates, and either `kind: compartment` or `kind: membrane`. Give each region source `evidence`. A membrane may be narrower or thinner than the surrounding areas. Arrange evidence-backed regions and directions explicitly.

If a nested region or entity covers a compartment title, the renderer tries clear anchors inside the original compartment. The editable caption stays in that compartment's group. Entity and relationship coordinates stay fixed. When no clear anchor fits, review the reported region and allow more space for its label before final export.

Each entity has a stable `id`, the supplied display `label` (string or list of lines), `kind`, a box, and source `evidence`. Kinds include `gene`, `rna`, `protein`, `complex`, `family`, `ligand`, `metabolite`, `receptor`, `cell`, `process`, `phenotype`, and `other`. Add `location`, `species`, `entity_ref`, `aliases` or `state` where supported. `location` is a compartment ID. An evidenced spanning `protein`, `complex` or `receptor` uses `spans` with two distinct compartment IDs and `membrane` with the boundary ID. The box must overlap all three regions. An optional `typography: italic` records a supported typography choice and italicizes that entity label. Entity fills default to a shared neutral palette. Biological meaning belongs in the labels, arrows, physical placement and legend.

Each interaction has `id`, `source`, `target`, `kind` and `evidence`. Supported kinds include `activation`, `inhibition`, `binding`, `association`, `phosphorylation`, `dephosphorylation`, `ubiquitination`, `modification`, `recruitment`, `translocation`, `expression`, `flow`, and `uncertain`. The program uses undirected strokes for binding and association, a T-bar for inhibition, arrows for directed effects, and labeled variants for modifications and transport. `directness: indirect` uses a dashed edge. Use `kind: uncertain` for a proposed link without an established sign or direction. Translocation endpoints are separate states of the same `entity_ref` with distinct locations. `via`, `source_port`, `target_port` and `label_at` let you route feedback or move a label out of the path. Ports are `left`, `right`, `top` or `bottom`.

Use `condition` for a source-supported qualifier that changes the interpretation of an edge. A plain-text value is drawn next to the edge, joined to any existing label. Cite the condition in the edge's `evidence`. When `condition` is structured metadata, supply a short `condition_label` that preserves its meaning. The audit records the raw condition and the SVG ID of the editable label with its evidence binding. Use `label_at` if the automatic position remains crowded and inspect the actual preview.

If the same two entities share several documented interactions, give each interaction its own ID and evidence. For example, a descriptive plant figure may show activation in an early observation and inhibition in a later one between the same named entities. With automatic routing, those interactions receive distinct positions along the same facing node sides. The arrangement depends on stable interaction IDs, and `visual_encoding.parallel_port_offset` records the offset. Direction, endpoint symbol, stroke style and label still come from each interaction. Routes supplied with a port or with `via` keep their explicit settings. When the facing sides are too small for the number of relations, widen their available edges or specify ports and waypoints, then check the exported figure.

For each evidence key give `source`, `locator`, `statement` and optional `version` or `sha256`. Prefer the original file and exact page, panel, table row or line. Local file checksums are populated if the source resolves relative to the spec. The audit lists the typed entities, interaction semantics, applied visual marks, edge evidence and geometry warnings. Validate scientific interpretation against the source manually. For specialized graphs, publication templates, or numerical color overlays, use the same evidence structure with a custom renderer if these defaults do not fit.

## Minimal synthetic example

The example invents a benign plant-cell signaling diagram. Save a synthetic note `note.txt` beside `pathway.json`.

```text
The fictional Plant receptor R spans the plasma membrane between the apoplast and the cytosol.
When activated in this illustrative model, the receptor activates cytosolic Regulator G.
```

```json
{
  "title":"Plant cell signaling (synthetic example)","width":620,"height":410,"width_mm":145,
  "evidence":{
    "n1":{"source":"note.txt","locator":"line 1","statement":"The receptor spans the membrane between apoplast and cytosol."},
    "n2":{"source":"note.txt","locator":"line 2","statement":"In this illustration the receptor activates cytosolic Regulator G."}
  },
  "compartments":[
    {"id":"outside","label":"Apoplast","kind":"compartment","x":20,"y":65,"w":580,"h":95,"evidence":["n1"]},
    {"id":"pm","label":"Plasma membrane","kind":"membrane","x":20,"y":160,"w":580,"h":29,"evidence":["n1"]},
    {"id":"cyt","label":"Cytosol","kind":"compartment","x":20,"y":189,"w":580,"h":165,"evidence":["n1","n2"]}
  ],
  "entities":[
    {"id":"r","label":"Plant receptor R","kind":"receptor","x":223,"y":145,"w":193,"h":62,"spans":["outside","cyt"],"membrane":"pm","evidence":["n1"]},
    {"id":"g","label":"Regulator G","kind":"protein","x":241,"y":265,"w":156,"h":58,"location":"cyt","evidence":["n2"]}
  ],
  "interactions":[{"id":"r-to-g","source":"r","target":"g","kind":"activation","evidence":["n2"]}]
}
```

Run the first two commands with the example paths. The SVG has editable labels and a receptor spanning the pictured membrane. The arrow targets `g`. The `r-to-g` audit record is linked to line 2. To verify source-preserving editing, revise only the Regulator G label, rerun with the same coordinates, then compare the original and revised SVGs. Expect the `g` object to be the only modified ID.

## Rendered edit check

When two entity kinds share one displayed symbol, inspect the source and add a short, sourced `display_qualifier` to each affected entity if needed. It occupies a second editable line. Enlarge the box if flagged. Keep distinct IDs even if source labels coincide. A caption correction must preserve location, association direction and relationship markers.

Before touching the source, record the requested object IDs and tight allowed regions on the original preview. Use fractions of the full canvas from its top left in the order left, top, right, bottom. Include room for the new label. For a single live text run, this example illustrates the interface on a synthetic drawing with the given ID and wording. Replace the ID, content, region and evidence locator with the actual work order.

```sh
python3 /skills/weekly-skill/scripts/edit_proof.py original.svg --id a --replace "Leaf marker A" "Marker A" --region 0.08 0.27 0.27 0.42 --evidence "work order, local correction" --out /app/work/rev-01
```

For an existing revised copy, use `--candidate revised.svg` in place of `--replace OLD NEW`. Repeat `--id` for each expected modified object and `--region` for each approved area. The verifier expects exactly those modified IDs with unchanged surrounding structure. Intentional additions, removals and hierarchy changes need a separate structural review. One text correction must occur once inside a single editable run owned by the given ID. Use the nearest named child for nested labels.

Use a fresh output directory. Example checked output includes `edited.svg`, both versions of the PDF and PNG, and `revision.json` with the source digests, edited IDs, pixel bounds and outside-pixel count. Record the replacement in the content map and use the requested delivery filenames. Exit 2 means inspect the report or error first. Hidden changes, shared definitions affecting a distant object and unexpected structure require review. Do not expand an allowed region just to pass. Check the actual legend and any overlap inside the region.

The renderer dependencies are those of `figure_io.py export`. For visual comparison, Poppler pdftoppm compares PDF rasterizations. With no working Poppler, the script checks exported PNGs using Pillow or its built-in reader for non-interlaced 8-bit RGB/RGBA up to 12 million pixels. The report identifies the route used. Images with linked external resources require a self-contained working copy. Inspect any renderer warnings and separately check font embedding and the other delivery format.
