"""
arps_fit.py
Arps exponential and hyperbolic decline curve fitting using scipy.

This is the Python equivalent of what you did with Excel Solver:
scipy.optimize.curve_fit does the same nonlinear least-squares
minimization Solver did, just faster and with uncertainty estimates
included for free.
"""

import numpy as np
from scipy.optimize import curve_fit


def exponential_rate(t, qi, di):
    """Arps exponential decline: q(t) = qi * exp(-di * t)"""
    return qi * np.exp(-di * t)


def hyperbolic_rate(t, qi, di, b):
    """Arps hyperbolic decline: q(t) = qi / (1 + b*di*t)^(1/b)"""
    return qi / (1 + b * di * t) ** (1 / b)


def fit_exponential(t, q):
    """
    Fit exponential decline. Returns (qi, di, r_squared).
    Uses the same linearization trick as your Excel SLOPE/INTERCEPT:
    ln(q) = ln(qi) - di*t is a straight line, so we fit a line to
    ln(q) vs t and back out qi and di. This is more numerically
    stable than curve_fit for pure exponential.
    """
    ln_q = np.log(q)
    slope, intercept = np.polyfit(t, ln_q, 1)
    di = -slope
    qi = np.exp(intercept)

    predicted = exponential_rate(t, qi, di)
    r_squared = _r_squared(q, predicted)
    return qi, di, r_squared


def fit_hyperbolic(t, q, b_max=1.0, initial_guess=None):
    """
    Fit hyperbolic decline via nonlinear least squares (like Excel Solver).
    b_max caps the b-factor (e.g. 0.7, matching your Excel constraint)
    to avoid the same overfitting-to-noise problem you ran into with
    unconstrained fits (b=0.85 in Solver, b=1.36 in PetroleumOffice).

    Returns (qi, di, b, r_squared, param_std_errors)
    """
    if initial_guess is None:
        # Use the exponential fit as a starting guess, same approach
        # you used seeding Solver
        qi0, di0, _ = fit_exponential(t, q)
        initial_guess = [qi0, di0, 0.3]

    bounds = ([0, 0, 0], [np.inf, np.inf, b_max])

    popt, pcov = curve_fit(
        hyperbolic_rate, t, q,
        p0=initial_guess,
        bounds=bounds,
        maxfev=10000,
    )
    qi, di, b = popt
    param_std_errors = np.sqrt(np.diag(pcov))  # uncertainty on each parameter

    predicted = hyperbolic_rate(t, qi, di, b)
    r_squared = _r_squared(q, predicted)

    return qi, di, b, r_squared, param_std_errors


def _r_squared(actual, predicted):
    ss_res = np.sum((actual - predicted) ** 2)
    ss_tot = np.sum((actual - np.mean(actual)) ** 2)
    return 1 - ss_res / ss_tot


if __name__ == "__main__":
    from load_data import load_rrc_production_csv

    df = load_rrc_production_csv("data/chevron_23_midland_county.csv")

    # Same clean decline segment you picked in Excel: month 14 to month 150
    segment = df[(df["Month"] >= 14) & (df["Month"] <= 150)]
    t = segment["Month"].values
    q = segment["Oil_Production"].values

    print("=== Exponential fit ===")
    qi_e, di_e, r2_e = fit_exponential(t, q)
    print(f"qi = {qi_e:.2f}, di (monthly) = {di_e:.5f}, R^2 = {r2_e:.4f}")

    print("\n=== Hyperbolic fit (b capped at 0.7, matching your Excel Solver) ===")
    qi_h, di_h, b_h, r2_h, errs = fit_hyperbolic(t, q, b_max=0.7)
    print(f"qi = {qi_h:.2f}, di (monthly) = {di_h:.5f}, b = {b_h:.4f}, R^2 = {r2_h:.4f}")
    print(f"Parameter std errors: qi ± {errs[0]:.2f}, di ± {errs[1]:.6f}, b ± {errs[2]:.4f}")

    print("\n=== Hyperbolic fit (unconstrained, for comparison) ===")
    qi_u, di_u, b_u, r2_u, errs_u = fit_hyperbolic(t, q, b_max=5.0)
    print(f"qi = {qi_u:.2f}, di (monthly) = {di_u:.5f}, b = {b_u:.4f}, R^2 = {r2_u:.4f}")
