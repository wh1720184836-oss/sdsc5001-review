# What Determines Apartment Rents?

Team 100019 studied historical monthly asking rents using grouped validation, linear models, a natural-spline GAM, and tree ensembles.

## Deliverables

| File | Description |
| --- | --- |
| [Report and appendix](report-and-appendix.pdf) | Final report, model comparisons, methodology and supplementary results |
| [Proposal](proposal.pdf) | Research questions and analysis plan |
| [GAM analysis](gam-analysis.pdf) | Nonlinear floor-area effects and standardized rent per square foot |
| [Data preparation](prepare_data.py) | Cleaning, feature preparation, and property-group split |
| [GAM analysis code](gam_analysis.py) | Grouped CV, spline fitting, bootstrap intervals and holdout evaluation |
| [CV summary](cv-summary.csv) and [holdout metrics](holdout-metrics.csv) | Aggregate results for the GAM and matched linear-area comparator |

The public report and proposal preserve project-team attribution. Student numbers have been removed from the cover pages.

## Reproduce the GAM analysis

1. Download the 100K CSV archive from [UCI's Apartment for Rent Classified dataset](https://doi.org/10.24432/C5X623). Extract the CSV to `apartment+for+rent+classified/apartments_for_rent_classified_100K.csv` under this directory.
2. Use Python 3.12. Install the [GAM dependencies](requirements.txt) and the data preparation script's additional packages.

   ```sh
   python -m pip install -r requirements.txt seaborn ipython
   ```

3. Run from this directory. The preparation script writes the cleaned CSV and its adjacent feature manifest to `eda_outputs/`.

   ```sh
   python prepare_data.py
   python gam_analysis.py --data eda_outputs/apartments_100K_clean.csv --out outputs --bootstrap 400
   ```

Dataset citation: Apartment for Rent Classified (2019), UCI Machine Learning Repository, CC BY 4.0. [DOI](https://doi.org/10.24432/C5X623)
