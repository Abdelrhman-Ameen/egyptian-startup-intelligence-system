# Analysis scripts

These scripts download and analyze the Spain Technology Ventures dataset. They resolve paths relative to this project, so they can be run from any working directory. They leave the original SAV file unchanged.

Use Python 3.12 and install the pinned dependencies into a virtual environment:

```powershell
python -m venv .venv-eda
.venv-eda/Scripts/python.exe -m pip install -r scripts/requirements-spain-eda.txt
```

Run from the project root in this order:

```powershell
.venv-eda/Scripts/python.exe scripts/download_spain_ventures.py
.venv-eda/Scripts/python.exe scripts/inspect_spain_source.py
.venv-eda/Scripts/python.exe scripts/analyze_spain_ventures.py
.venv-eda/Scripts/python.exe scripts/supplement_spain_analysis.py
.venv-eda/Scripts/python.exe scripts/build_spain_eda_deliverables.py
.venv-eda/Scripts/python.exe scripts/verify_spain_eda.py
```

- `download_spain_ventures.py`: original public Zenodo record and SAV, checksum verification and download manifest. The snapshot date is fixed at 23 October 2026; change it and the output directory when starting a new dated research snapshot.
- `inspect_spain_source.py`: original coded-value export and SPSS definitions. It also attempts the related public research-paper downloads and reports unavailable sources without treating them as evidence.
- `analyze_spain_ventures.py`: metadata-based cleaning, descriptive tables, figures, fixed cross-validation, sensitivity checks and a label-permutation test. No deployed model is produced.
- `supplement_spain_analysis.py`: calibration, conditional bootstrap diagnostics, score distributions and reproducibility manifest.
- `build_spain_eda_deliverables.py`: standalone HTML report and executed notebook. Run it after the analysis scripts, because it reads their saved results.
- `verify_spain_eda.py`: data lineage, target counts, fold coverage, saved metrics and notebook execution checks.

Outputs are in `reports/spain_technology_ventures/`; the notebook is in `notebooks/`; original and processed data are in `research/2026-10-23/spain_technology_ventures/`. The initial experiment uses 150 known outcomes, with non-survival as the positive class. It is a historical Spanish cohort experiment, not a validated Egyptian risk model.

Dataset attribution: Garcia-Cabrera, A. M., and Garcia-Soto, M. G. (2024), *Technology-based entrepreneurs database*, [Zenodo](https://doi.org/10.5281/zenodo.10607031), CC BY 4.0. Cleaning, derived fields and analysis outputs are documented transformations of that source.

## Ten-dataset review

The comparative review uses the existing local sources under `research/2026-10-08/`, plus the verified Spain snapshot. It does not download newer versions or merge incompatible targets. Use the same Python environment as above. In PowerShell, keep numerical thread counts bounded and run:

```powershell
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
.venv-eda/Scripts/python.exe scripts/audit_all_datasets.py
.venv-eda/Scripts/python.exe scripts/benchmark_dataset_candidates.py
.venv-eda/Scripts/python.exe scripts/audit_dataset_controls.py
.venv-eda/Scripts/python.exe scripts/audit_funding_timeline.py
.venv-eda/Scripts/python.exe scripts/build_dataset_review.py
.venv-eda/Scripts/python.exe scripts/verify_dataset_review.py
```

- `audit_all_datasets.py` checks full files, source overlap, missingness, labels, dates, correlations, financial definitions and funding-event feasibility. Raw files are unchanged.
- `benchmark_dataset_candidates.py` evaluates fixed logistic and histogram gradient-boosting models. Exact duplicate financial vectors share folds; repeated startup company IDs share folds. The models remain exploratory.
- `audit_dataset_controls.py` measures the predictive power of missingness alone, checks ratio identities, and records three primary-source checks of IdeaProof events.
- `audit_funding_timeline.py` tests the next recorded round question on later event years. Historical backfilling and incomplete coverage prevent treating this as a real-time deployment backtest.
- `build_dataset_review.py` builds the Arabic HTML report and executes the comparative notebook using saved results. Illustrative cash scenarios are explicitly separate from observed data.
- `verify_dataset_review.py` recomputes reported metrics, checks fold isolation, source/script checksums, notebook outputs and scenario arithmetic.
- `render_dataset_review.mjs` checks report layout using Playwright and Edge; it is optional for running the analysis.

Results: `reports/dataset_review/dataset_simulation_review_ar.html` and `notebooks/02_datasets_simulation_review.ipynb`. Local availability of Crunchbase mirrors and YC profiles is not evidence of an unrestricted data reuse license. Their source files were not published with this review.

## Second-pass simulation review

The second pass reads saved predictions and original data. It does not repeat model fitting. Keep the original result files available and run:

```powershell
.venv-eda/Scripts/python.exe scripts/review_notebook_outputs.py
.venv-eda/Scripts/python.exe scripts/analyze_phase2_readiness.py
.venv-eda/Scripts/python.exe scripts/analyze_scenario_requirements.py
.venv-eda/Scripts/python.exe scripts/refresh_review_missingness_chart.py
.venv-eda/Scripts/python.exe scripts/build_phase2_review.py
.venv-eda/Scripts/python.exe scripts/verify_phase2_review.py
```

The first command captures the notebook outputs present when it runs. Preserve the initial `reports/phase2_review/evidence/` review if comparing before and after a rendering correction. The refresh command fixes the original missingness plot from verified scores; it does not change prediction tables. `render_phase2_review.mjs` is the optional headless Edge layout check.

If Windows blocks local socket binding for Jupyter, use `build_phase2_review.py --in-process`. This executes every code cell sequentially through IPython and saves the real rich outputs without a TCP kernel; it does not fabricate or reuse execution results.

Results are in `reports/phase2_review/` and `notebooks/03_simulation_readiness_deep_dive.ipynb`. Bootstrap intervals condition on saved predictions, subgroup analyses are exploratory, and all `synthetic_*` tables contain invented design examples. Proposed model selection and deployment remain future work to agree with the team.

The complete PDF is `output/pdf/simulation_readiness_deep_dive_ar.pdf`. Run `export_phase2_review_pdf.mjs` with Node, Playwright and Edge to rebuild it from the HTML. Set `EDA_NODE_MODULES` to the bundled Node package directory when needed. The export opens every collapsed table, preserves all paragraphs and cell values, repeats row identifiers when splitting wide tables, and adds page numbers and PDF bookmarks. It does not rerun the analysis or modify the source report. `verify_phase2_pdf.py` uses Poppler and pdfplumber to render every page and check content bounds, images and links; its temporary previews are for visual review.
