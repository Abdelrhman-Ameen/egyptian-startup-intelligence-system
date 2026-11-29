# Project notebooks

Start with `01_spain_technology_ventures_eda.ipynb`. It contains executed outputs for the first dataset in the project handout, including data quality, missingness, imbalance, descriptive comparisons and a small ML benchmark.

Use a Python 3.12 environment with the dependencies in `../scripts/requirements-spain-eda.txt`. The notebook locates the project root from its current folder and imports the shared analysis code from `../scripts/`.

The notebook reads saved model results by default. Set `RETRAIN = True` in its model section to repeat the same cross-validation experiment. To regenerate every result and report, follow the commands in `../scripts/README.md`.

The source and processed data are in `../research/2026-10-23/spain_technology_ventures/`. The shareable report is `../reports/spain_technology_ventures/spain_ventures_eda_report.html`.

`02_datasets_simulation_review.ipynb` compares all ten acquired dataset families. It includes Arabic findings, data-quality audits, controlled financial benchmarks, a retrospective funding timeline experiment, and a question-by-question assessment of simulation feasibility. Its saved results are in `../reports/dataset_review/`; the notebook verifies the original local source checksums before displaying them.

`03_simulation_readiness_deep_dive.ipynb` is the second-pass review dated 6 November 2026. It reviews saved notebook outputs, diagnoses calibration and missingness subgroups from existing predictions, audits funding-time availability, and defines the proposed simulation questions, inputs and model choices. Its monthly scenarios are explicitly synthetic design examples. No additional classifiers are fitted. The Arabic report is `../reports/phase2_review/simulation_readiness_deep_dive_ar.html`.

The public review includes notebook outputs, reports and redistributable source data. A full rerun needs some third-party source snapshots and row-level audit files obtained separately. See the [source catalog](../research/2026-10-08/source_catalogue.csv) and [data attribution](../research/2026-10-08/OPEN_DATA_README.txt).
