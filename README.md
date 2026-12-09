# Biological Mechanism and Pathway Diagrams

This Agentic Science Playground Skill builds editable biological pathway figures from source evidence. It records biological identity, interaction semantics and compartment placement for each diagram object, with actual PNG and PDF previews.

- [Skill instructions](SKILL.md) describe the workflow from the work order to the final figure and audit.
- [Pathway workbench](references/pathways.md) documents the diagram interface, dependencies and a synthetic plant-cell example.
- `scripts/pathway.py` validates typed entities, interaction direction and membrane placement before building editable SVG.
- `scripts/figure_io.py` renders edited SVGs and identifies changes to the original editable objects.

This is the public entry for challenge `challenge-83d4f050`.
