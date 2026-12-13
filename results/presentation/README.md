# PowerPoint architecture diagram

Insert **architecture.svg** into a 16:9 PowerPoint slide for scalable text and lines. **architecture.png** is the identical 3840 × 2160 raster fallback; **architecture.pdf** is an additional vector export.

- `architecture.mmd`: complete Mermaid workflow, including the simulation/search feedback loop. The exported diagram uses a manual layout of the same graph for slide readability.
- `presentation_notes.md`: five stage explanations, approximately 60-second script, implementation differences and source references.
- `advisor_framework.pdf`: one-page discussion guide, synthesized from existing results; the editable text is in `advisor_framework.md`.
- `winners_vs_hold.csv`: twelve case leaders and dollar/percentage gains over Hold, derived from the saved checkpoint comparison.
- `review_evidence.json`: source checksums and consistency checks for all 36 saved annual ledgers.
- `build_presentation.py`: regenerates these presentation exports without running the model, restoring the archive or modifying existing results. Run with `.venv/bin/python results/presentation/build_presentation.py` from the repository root.

The twelve-case extension uses a finite policy grid plus one annual conversion refinement sweep. “Winner” means best tested policy. Saved sensitivity policies are replayed without reoptimization. The advisor framework is a presentation summary, not a new automated component.
