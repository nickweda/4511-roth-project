# Detailed technical architecture

Open [technical_architecture.pptx](technical_architecture.pptx) for four 16:9 slides built from native editable shapes, text boxes and arrows. Each diagram also has an editable-text SVG, 3840 × 2160 PNG and Mermaid source.

| Diagram | Editable SVG | High-resolution PNG | Mermaid |
|---|---|---|---|
| A — Mathematical architecture | [SVG](A_mathematical_architecture.svg) | [PNG](A_mathematical_architecture.png) | [Source](A_mathematical_architecture.mmd) |
| B — Annual simulation | [SVG](B_annual_simulation.svg) | [PNG](B_annual_simulation.png) | [Source](B_annual_simulation.mmd) |
| C — Search algorithm | [SVG](C_search_algorithm.svg) | [PNG](C_search_algorithm.png) | [Source](C_search_algorithm.mmd) |
| D — Tax and inheritance | [SVG](D_tax_inheritance.svg) | [PNG](D_tax_inheritance.png) | [Source](D_tax_inheritance.mmd) |

[Technical documentation](technical_notes.md) defines notation, equations, exact search loops and cost, constraints, tax logic, validation boundaries, assumptions and implementation sources. `source_map.json` provides function line locations for navigation. `build_checks.json` records source hashes and slide checks; `validation_report.json` records independent presentation checks.

The diagrams document the twelve-case runner, not the historical V1 LP or broader Household A differential-evolution experiment. The strategy search uses a 46-policy grid plus one annual conversion sweep. SciPy `brentq` solves scalar funding/bracket equations inside the simulator. No global optimum is claimed.

Regenerate only these presentation artifacts with `.venv/bin/python results/presentation/technical/build_technical.py`. Required local packages are matplotlib and python-pptx. The script never calls financial simulation or optimization and writes only to this directory. No model source, existing result, or prior high-level diagram was modified.
