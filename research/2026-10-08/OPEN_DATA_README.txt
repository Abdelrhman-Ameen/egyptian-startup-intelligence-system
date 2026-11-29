OPEN DATA STARTER — 2026-10-08

Purpose: immediate, no-payment/no-application research inputs.
Prefer fit-for-purpose regional data; give suitable European/international
data equal acquisition priority when a regional equivalent is unavailable.
Do not force equal training weights or mix incompatible targets.

Included datasets and attribution:

1. Garcia-Cabrera, Antonia Mercedes; Garcia-Soto, Maria Gracia (2024).
   Technology-based entrepreneurs database. Zenodo.
   https://doi.org/10.5281/zenodo.10607031
   Publisher-declared license: CC BY 4.0.
   Original SAV converted to CSV using pyreadstat 1.3.6. Original variable
   names, labels and missing values retained; a dictionary is included.
   175 rows / 47 columns. Survival_2014: 110 Yes, 40 No, 25 missing.
   2008/2014 financial observations are not 12-month growth. Financial unit
   and definition verification is still required; Operating income is the
   supplied label, not an assumed synonym for revenue. No exit dates.

2. Tomczak, Sebastian (2016). Polish Companies Bankruptcy. UCI.
   https://doi.org/10.24432/C5F600
   Publisher-declared license: CC BY 4.0.
   Five ARFF files converted to five CSV files; 43,405 statement rows in total.
   Files may share underlying firms. Raw '?' missing tokens are preserved.
   Forecast horizon by file: 1year=5 years, 2year=4, 3year=3, 4year=2, 5year=1.
   These are accounting-based bankruptcy observations, not startup failures.

3. Taiwanese Bankruptcy Prediction (2020). UCI.
   https://doi.org/10.24432/C5004D
   Publisher-declared license: CC BY 4.0.
   data.csv copied unchanged: 6,819 records, 95 predictors and binary target.
   220 bankrupt / 6,599 non-bankrupt labels. Accounting context differs from
   Poland; do not concatenate solely because both target names say bankruptcy.

4. World Bank, World Development Indicators. Retrieved 2026-10-08.
   https://data.worldbank.org/
   https://www.worldbank.org/en/about/legal/terms-of-use-for-datasets
   Follow World Bank dataset and indicator-specific attribution/terms.
   Includes country scope metadata, Egypt 12-series extract and 138-economy
   four-series extract; do not duplicate Egyptian observations across files.
   Preserve missing values, release dates and source vintage. Annual FX is
   not daily spot FX; commercial lending rate is not a central-bank policy rate.

CC BY 4.0: https://creativecommons.org/licenses/by/4.0/
Please retain attribution and describe modifications in any further releases.

Every included file has a SHA-256 checksum in included_files.json.
Downloaded source URLs and raw checksums appear in raw_source_manifest.json.
This is a research starter, not a validated or merged training dataset.
Paid/application-gated sources and free mirrors with unresolved original
rights are not included in this archive. No Crunchbase or YC data included.
