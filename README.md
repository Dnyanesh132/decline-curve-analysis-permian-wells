
#PLEASE NOTE I USED AI TO CREATE THIS, I simply just debugged and put in same equations as before from the manual excel DCA which I did myself, the point of this project was to see a python implementation of DCA and the different functions I would use##

# Decline Curve Analysis on Permian Basin Wells

Python implementation of Arps decline curve analysis (DCA), applied
to real production data from a Chevron-operated (now Diamondback-operated) lease
in the Spraberry Trend Area, Midland County, TX. Built as a rebuild/cross-check
of an initial Excel + Solver version of the same analysis.


## What this does

1. Loads and cleans monthly oil production data pulled from the [Texas Railroad
   Commission (RRC)](https://www.rrc.texas.gov/) public production database
2. Fits both **exponential** and **hyperbolic** Arps decline models to a clean
   production segment using `scipy.optimize.curve_fit` (nonlinear least squares)
3. Calculates **EUR (Estimated Ultimate Recovery)**, applying a terminal decline
   cutoff so the hyperbolic forecast doesn't imply an unrealistically long well life
4. Generates comparison plots of the fits against actual production data

## Background

This well has a 20+ year production history and was reworked (re-perforated/
stimulated) multiple times, visible as sudden rate increases in the raw data.
For a clean decline fit, a single continuous decline segment (month 14 to month
150, post-workover to pre-next-workover) was isolated rather than fitting the
entire noisy 250-month history.

## Key results

| Model | qi (bbl/mo) | di (monthly) | b | R² |
|---|---|---|---|---|
| Exponential | ~3,084 | 0.00745 | 0 (fixed) | 0.705 |
| Hyperbolic (capped) | ~3,601 | 0.01311 | 0.70 (capped) | 0.749 |

**b-factor note:** an unconstrained fit pushed b toward 0.85-1.36 depending on
the tool used (Excel Solver vs. a commercial auto-fit add-in), which is outside
or at the edge of the physically meaningful 0-1 range for Arps decline. This is
a known failure mode of unconstrained curve fitting on noisy real-world data --
the optimizer chases noise rather than the true underlying decline shape. **b
was deliberately capped at 0.7** here, a defensible value for this well type,
which cost negligible fit accuracy (~0.25% higher error) versus the unconstrained
result.

**EUR: ~491,500 bbl**, using an economic limit of 200 bbl/month and a terminal
decline cutoff of 6%/year (i.e., switching from hyperbolic to a fixed exponential
decline once the hyperbolic curve's own decline rate drops that low). Without this
cutoff, pure hyperbolic decline implies an unrealistic ~60-year remaining well
life; with the cutoff, remaining life is a more defensible ~39 years (still long,
consistent with this well's low late-life decline rate).

This result is consistent with an independent manual Excel/Solver-based
calculation of the same well (~493,500 bbl), which used the same fitting
methodology without the terminal decline correction.

![Decline curve analysis charts](decline_curve_analysis.png)

## Project structure

```
├── data/
│   └── chevron_23_midland_county.csv   # Raw RRC lease production export
├── load_data.py                         # CSV parsing/cleaning
├── arps_fit.py                          # Exponential & hyperbolic curve fitting
├── eur_calc.py                          # EUR calculation w/ terminal decline cutoff
├── main.py                              # Runs the full pipeline + generates plots
└── decline_curve_analysis.png           # Output charts
```

## Running it

```bash
pip install -r requirements.txt
python main.py
```

## Limitations / what I'd improve next

- The fit window (month 14-150) was chosen visually; a more rigorous approach
  would use a changepoint detection method to identify workover events automatically
- Only one well is analyzed here; a stronger version would fit a type curve
  across multiple analogous wells in the same field
- The terminal decline rate (6%/year) is a reasonable industry-typical
  assumption, not something derived from this specific well's data
- Arps decline curve analysis is empirical, not physics-based -- it fits
  patterns in past behavior and does not model actual reservoir physics
  (pressure, flow regime, etc.). It is known to over-predict EUR in early-time
  transient flow (particularly relevant for unconventional/shale wells, less so
  for this conventional vertical well already in boundary-dominated flow)

## Data source

Texas Railroad Commission, Oil & Gas Division, Lease Production and Disposition
query. Data covers April 2005 - January 2026.
