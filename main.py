"""
main.py
Decline Curve Analysis on a Permian Basin Well (Midland County, TX)
Data source: Texas Railroad Commission (RRC) Lease Production & Disposition query

Runs the full pipeline: load data -> fit exponential & hyperbolic Arps
decline curves -> calculate EUR with a terminal decline cutoff -> plot results.
"""

import numpy as np
import matplotlib.pyplot as plt

from load_data import load_rrc_production_csv
from arps_fit import fit_exponential, fit_hyperbolic, exponential_rate, hyperbolic_rate
from eur_calc import (
    calculate_eur_with_terminal_decline,
    cumulative_production_at_time,
    find_transition_time,
    rate_hyperbolic,
)

DATA_PATH = "data/chevron_23_midland_county.csv"
FIT_START_MONTH = 14   # true peak, after the 2005-2006 workover ramp-up
FIT_END_MONTH = 150    # right before the second workover spike
ECONOMIC_LIMIT_RATE = 200      # bbl/month
TERMINAL_DECLINE_ANNUAL = 0.06  # 6%/year floor


def main():
    df = load_rrc_production_csv(DATA_PATH)

    # --- Isolate the clean decline segment (same window chosen in Excel) ---
    segment = df[(df["Month"] >= FIT_START_MONTH) & (df["Month"] <= FIT_END_MONTH)]
    t_fit = (segment["Month"] - FIT_START_MONTH).values.astype(float)
    q_fit = segment["Oil_Production"].values.astype(float)

    # --- Fit both models ---
    qi_e, di_e, r2_e = fit_exponential(t_fit, q_fit)
    qi_h, di_h, b_h, r2_h, errs_h = fit_hyperbolic(t_fit, q_fit, b_max=0.7)

    print("=== Exponential fit ===")
    print(f"qi={qi_e:.2f} bbl/mo, di={di_e:.5f} (monthly), R^2={r2_e:.4f}\n")

    print("=== Hyperbolic fit (b capped at 0.7) ===")
    print(f"qi={qi_h:.2f} bbl/mo, di={di_h:.5f} (monthly), b={b_h:.4f}, R^2={r2_h:.4f}\n")

    # --- EUR with terminal decline cutoff ---
    result = calculate_eur_with_terminal_decline(
        qi_h, di_h, b_h, 0, ECONOMIC_LIMIT_RATE, TERMINAL_DECLINE_ANNUAL
    )
    actual_cumulative = df["Oil_Production"].sum()
    last_actual_t = df["Month"].max() - FIT_START_MONTH
    np_to_last_actual = cumulative_production_at_time(
        qi_h, di_h, b_h, last_actual_t, TERMINAL_DECLINE_ANNUAL
    )
    remaining_forecast = result["total_np_from_fit_start"] - np_to_last_actual
    eur = actual_cumulative + remaining_forecast

    print("=== EUR (with terminal decline cutoff) ===")
    print(f"Transition to terminal exponential decline: "
          f"{result['t_transition_months_from_fit_start']:.0f} months after peak "
          f"(~{result['t_transition_months_from_fit_start']/12:.1f} years)")
    print(f"Actual cumulative production to date: {actual_cumulative:,.0f} bbl")
    print(f"Remaining forecasted production: {remaining_forecast:,.0f} bbl")
    print(f"EUR: {eur:,.0f} bbl\n")

    # --- Plots ---
    fig, axes = plt.subplots(2, 2, figsize=(13, 9))

    # Full well life, rate vs time
    axes[0, 0].scatter(df["Month"], df["Oil_Production"], s=10, alpha=0.6)
    axes[0, 0].set_title("Full Well History: Rate vs Month")
    axes[0, 0].set_xlabel("Month #")
    axes[0, 0].set_ylabel("Oil Rate (bbl/month)")

    # Clean fit segment with both curves overlaid
    t_plot = np.linspace(0, FIT_END_MONTH - FIT_START_MONTH, 300)
    axes[0, 1].scatter(t_fit, q_fit, s=15, alpha=0.6, label="Actual data")
    axes[0, 1].plot(t_plot, exponential_rate(t_plot, qi_e, di_e), "r-", label="Exponential fit")
    axes[0, 1].plot(t_plot, hyperbolic_rate(t_plot, qi_h, di_h, b_h), "g-", label="Hyperbolic fit (b=0.7)")
    axes[0, 1].set_title("Fit Segment: Model Comparison")
    axes[0, 1].set_xlabel("Months since peak")
    axes[0, 1].set_ylabel("Oil Rate (bbl/month)")
    axes[0, 1].legend()

    # ln(rate) vs time -- linearization check
    axes[1, 0].scatter(t_fit, np.log(q_fit), s=15, alpha=0.6, label="Actual ln(rate)")
    axes[1, 0].plot(t_plot, np.log(exponential_rate(t_plot, qi_e, di_e)), "r-", label="Exponential fit")
    axes[1, 0].set_title("ln(Rate) vs Month (linearization check)")
    axes[1, 0].set_xlabel("Months since peak")
    axes[1, 0].set_ylabel("ln(Oil Rate)")
    axes[1, 0].legend()

    # Forecast to economic limit, showing terminal decline transition
    t_forecast = np.linspace(0, result["total_well_life_months_from_fit_start"], 500)
    q_forecast = [
        rate_hyperbolic(qi_h, di_h, b_h, tt)
        if tt <= result["t_transition_months_from_fit_start"]
        else result["q_at_transition"] * np.exp(
            -(-np.log(1 - TERMINAL_DECLINE_ANNUAL) / 12) * (tt - result["t_transition_months_from_fit_start"])
        )
        for tt in t_forecast
    ]
    axes[1, 1].scatter(t_fit, q_fit, s=10, alpha=0.5, label="Actual data")
    axes[1, 1].plot(t_forecast, q_forecast, "purple", label="Hyperbolic + terminal decline forecast")
    axes[1, 1].axvline(result["t_transition_months_from_fit_start"], color="gray",
                        linestyle="--", label="Transition to terminal decline")
    axes[1, 1].axhline(ECONOMIC_LIMIT_RATE, color="black", linestyle=":", label="Economic limit")
    axes[1, 1].set_title("Full Forecast to Economic Limit")
    axes[1, 1].set_xlabel("Months since peak")
    axes[1, 1].set_ylabel("Oil Rate (bbl/month)")
    axes[1, 1].legend(fontsize=8)

    plt.tight_layout()
    plt.savefig("decline_curve_analysis.png", dpi=150)
    print("Saved chart to decline_curve_analysis.png")


if __name__ == "__main__":
    main()
