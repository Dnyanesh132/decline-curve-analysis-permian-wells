"""
eur_calc.py
EUR (Estimated Ultimate Recovery) calculation with a terminal decline
cutoff -- the "Modified Hyperbolic" upgrade over the plain Excel version,
where pure hyperbolic decline implies an unrealistically long well life.

Concept: hyperbolic decline naturally slows its own decline rate over
time without limit. Real wells don't -- eventually the decline rate
settles into a constant (exponential) rate. So we switch from
hyperbolic to exponential once the hyperbolic curve's *instantaneous*
decline rate drops to some realistic floor (commonly 5-8%/year).
"""

import numpy as np


def hyperbolic_decline_rate_at_time(di, b, t):
    """
    Instantaneous nominal decline rate of a hyperbolic curve at time t.
    D(t) = di / (1 + b*di*t)
    """
    return di / (1 + b * di * t)


def find_transition_time(di, b, terminal_decline_annual=0.06):
    """
    Find the month at which the hyperbolic decline rate drops to the
    terminal (annual) decline rate floor. Returns that time in months.
    """
    # Convert terminal annual effective decline to nominal monthly decline
    terminal_decline_monthly_nominal = -np.log(1 - terminal_decline_annual) / 12

    # Solve D(t) = terminal_decline_monthly_nominal for t
    # di / (1 + b*di*t) = Dterm  =>  t = (di/Dterm - 1) / (b*di)
    if terminal_decline_monthly_nominal >= di:
        # Well is already at/below terminal decline right at the fit start
        return 0.0

    t_transition = (di / terminal_decline_monthly_nominal - 1) / (b * di)
    return t_transition


def cumulative_hyperbolic(qi, di, b, t):
    """Cumulative production from t=0 to time t under pure hyperbolic decline."""
    if b == 1.0:
        return (qi / di) * np.log(1 + di * t)
    return (qi / ((1 - b) * di)) * (1 - (1 + b * di * t) ** (1 - 1 / b))


def rate_hyperbolic(qi, di, b, t):
    return qi / (1 + b * di * t) ** (1 / b)


def cumulative_production_at_time(qi, di, b, t, terminal_decline_annual=0.06):
    """
    Cumulative production from fit-start (t=0) to time t, correctly
    applying the terminal decline cutoff if t falls after the
    hyperbolic-to-exponential transition point.
    """
    t_transition = find_transition_time(di, b, terminal_decline_annual)

    if t <= t_transition:
        # Still in the hyperbolic phase
        return cumulative_hyperbolic(qi, di, b, t)

    # Passed the transition: hyperbolic phase in full, plus exponential
    # phase from the transition point to t
    np_hyperbolic_phase = cumulative_hyperbolic(qi, di, b, t_transition)
    q_at_transition = rate_hyperbolic(qi, di, b, t_transition)

    d_term = -np.log(1 - terminal_decline_annual) / 12
    time_into_terminal_phase = t - t_transition
    q_at_t = q_at_transition * np.exp(-d_term * time_into_terminal_phase)
    np_terminal_phase = (q_at_transition - q_at_t) / d_term

    return np_hyperbolic_phase + np_terminal_phase


def calculate_eur_with_terminal_decline(

    qi, di, b, t_start, q_limit, terminal_decline_annual=0.06
):
    """
    Calculate EUR (from t_start forward) applying a terminal decline
    cutoff, instead of trusting pure hyperbolic all the way to q_limit.

    t_start: the month index the fit begins at (e.g. 14, your peak)
    q_limit: economic limit rate (bbl/month)
    terminal_decline_annual: the annual decline rate floor to switch to
                             exponential at (default 6%/year)

    Returns a dict with the transition point, forecast volumes, and EUR.
    """
    t_transition = find_transition_time(di, b, terminal_decline_annual)

    q_at_transition = rate_hyperbolic(qi, di, b, t_transition)
    np_to_transition = cumulative_hyperbolic(qi, di, b, t_transition)

    # After transition: exponential decline at the fixed terminal rate
    terminal_decline_monthly_nominal = -np.log(1 - terminal_decline_annual) / 12
    d_term = terminal_decline_monthly_nominal

    if q_at_transition > q_limit:
        # time (from transition point) to reach economic limit under
        # the fixed terminal exponential decline
        t_to_limit_from_transition = np.log(q_at_transition / q_limit) / d_term
        np_terminal_phase = (q_at_transition - q_limit) / d_term
    else:
        t_to_limit_from_transition = 0.0
        np_terminal_phase = 0.0

    total_np_from_fit_start = np_to_transition + np_terminal_phase
    total_time_months = t_transition + t_to_limit_from_transition

    return {
        "t_transition_months_from_fit_start": t_transition,
        "q_at_transition": q_at_transition,
        "np_hyperbolic_phase": np_to_transition,
        "np_terminal_phase": np_terminal_phase,
        "total_np_from_fit_start": total_np_from_fit_start,
        "total_well_life_months_from_fit_start": total_time_months,
    }


if __name__ == "__main__":
    from load_data import load_rrc_production_csv
    from arps_fit import fit_hyperbolic

    df = load_rrc_production_csv("data/chevron_23_midland_county.csv")
    segment = df[(df["Month"] >= 14) & (df["Month"] <= 150)]
    t = segment["Month"].values - segment["Month"].values[0]  # re-zero to fit start
    q = segment["Oil_Production"].values

    qi, di, b, r2, errs = fit_hyperbolic(t, q, b_max=0.7)
    print(f"Fitted: qi={qi:.2f}, di={di:.5f}, b={b:.4f}")

    q_limit = 200  # bbl/month economic limit

    # --- Without terminal decline cutoff (pure hyperbolic, like your Excel version) ---
    t_lim_pure = (1 / (b * di)) * ((qi / q_limit) ** b - 1)
    np_pure = cumulative_hyperbolic(qi, di, b, t_lim_pure)
    print(f"\nPure hyperbolic (no terminal cutoff):")
    print(f"  Time to economic limit: {t_lim_pure:.0f} months (~{t_lim_pure/12:.0f} years)")
    print(f"  Forecasted Np from fit start: {np_pure:,.0f} bbl")

    # --- With terminal decline cutoff (the upgrade) ---
    result = calculate_eur_with_terminal_decline(qi, di, b, t[0], q_limit, terminal_decline_annual=0.06)
    print(f"\nWith terminal decline cutoff (6%/year floor):")
    print(f"  Transition to exponential at: {result['t_transition_months_from_fit_start']:.0f} months"
          f" (~{result['t_transition_months_from_fit_start']/12:.1f} years)")
    print(f"  Rate at transition: {result['q_at_transition']:.0f} bbl/month")
    print(f"  Np during hyperbolic phase: {result['np_hyperbolic_phase']:,.0f} bbl")
    print(f"  Np during terminal exponential phase: {result['np_terminal_phase']:,.0f} bbl")
    print(f"  Total forecasted Np from fit start: {result['total_np_from_fit_start']:,.0f} bbl")
    print(f"  Total well life from fit start: {result['total_well_life_months_from_fit_start']:.0f} months"
          f" (~{result['total_well_life_months_from_fit_start']/12:.0f} years)")

    # --- Final EUR ---
    actual_cumulative = df["Oil_Production"].sum()
    # Np above is measured from the FIT START, but we already have real
    # data up to today -- so only add the portion beyond today's last actual point
    last_actual_month = df["Month"].max() - segment["Month"].values[0]
    np_to_last_actual = cumulative_production_at_time(qi, di, b, last_actual_month, terminal_decline_annual=0.06)

    remaining_forecast = result['total_np_from_fit_start'] - np_to_last_actual
    eur = actual_cumulative + remaining_forecast

    print(f"\n=== FINAL EUR ===")
    print(f"Actual cumulative production to date: {actual_cumulative:,.0f} bbl")
    print(f"Remaining forecasted production: {remaining_forecast:,.0f} bbl")
    print(f"EUR: {eur:,.0f} bbl")
