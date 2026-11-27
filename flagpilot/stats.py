# FlagPilot statistics: Bayesian win probability for two variants.
# Every line below carries a plain-English comment (Scott's rule for contest code).
# Uses only the Python standard library, so the demo runs anywhere.

# Import the math module for logarithms and factorials used in the Beta math.
import math
# Import the random module so we can draw Monte Carlo samples.
import random


# Compute the log of the Beta function, needed for the Beta-Binomial maths.
def _log_beta(a, b):
    # The Beta function is Gamma(a) * Gamma(b) / Gamma(a + b).
    # Take logs so large numbers do not overflow.
    return math.lgamma(a) + math.lgamma(b) - math.lgamma(a + b)


# Draw one sample from a Beta distribution using two Gamma draws.
def _beta_sample(rng, alpha, beta):
    # A Beta sample is Gamma(alpha) divided by Gamma(alpha) + Gamma(beta).
    x = rng.gammavariate(alpha, 1.0)
    # Draw the second Gamma variate for the beta denominator.
    y = rng.gammavariate(beta, 1.0)
    # If both draws are zero (vanishingly rare), return a neutral 0.5.
    if x + y == 0:
        return 0.5
    # Return the ratio, which is a valid conversion-rate sample between 0 and 1.
    return x / (x + y)


# Estimate the probability that variant B beats variant A, given their results.
# Each variant is described by (conversions, exposures) and a uniform prior.
def win_probability(a_conv, a_total, b_conv, b_total, draws=20000, seed=42):
    # Guard against nonsense inputs: exposures cannot be negative.
    if a_total < 0 or b_total < 0:
        raise ValueError("Exposures cannot be negative.")
    # Guard against nonsense inputs: conversions cannot exceed exposures.
    if a_conv > a_total or b_conv > b_total:
        raise ValueError("Conversions cannot exceed exposures.")
    # With no data at all for either side, the answer is a coin flip.
    if a_total == 0 and b_total == 0:
        return 0.5
    # Create a seeded random generator so results are reproducible.
    rng = random.Random(seed)
    # Start the win counter at zero; it counts how often B beats A.
    wins = 0
    # The posterior for A is Beta(1 + conversions, 1 + non-conversions).
    a_alpha = 1 + a_conv
    # The second Beta parameter counts exposures that did not convert.
    a_beta = 1 + (a_total - a_conv)
    # The posterior for B uses the same uniform-prior rule.
    b_alpha = 1 + b_conv
    # Count B's non-conversions for its Beta parameter.
    b_beta = 1 + (b_total - b_conv)
    # Draw many paired samples from the two posteriors.
    for _ in range(draws):
        # Draw one plausible true conversion rate for A.
        a_rate = _beta_sample(rng, a_alpha, a_beta)
        # Draw one plausible true conversion rate for B.
        b_rate = _beta_sample(rng, b_alpha, b_beta)
        # Count this draw as a B win if B's sampled rate beats A's.
        if b_rate > a_rate:
            wins += 1
    # The win probability is the share of draws where B beat A.
    return wins / draws


# Estimate the expected percentage lift of B over A, from the same posteriors.
def expected_lift(a_conv, a_total, b_conv, b_total, draws=20000, seed=42):
    # With no data for A, there is no baseline to measure lift against.
    if a_total == 0:
        return 0.0
    # Use the same seeded generator so lift and win probability agree.
    rng = random.Random(seed)
    # Accumulate the sampled lift values so we can average them.
    total_lift = 0.0
    # Rebuild the Beta parameters for A exactly as in win_probability.
    a_alpha = 1 + a_conv
    # Count A's non-conversions for the Beta denominator parameter.
    a_beta = 1 + (a_total - a_conv)
    # Rebuild the Beta parameters for B the same way.
    b_alpha = 1 + b_conv
    # Count B's non-conversions for its Beta parameter.
    b_beta = 1 + (b_total - b_conv)
    # Draw many paired samples, as before.
    for _ in range(draws):
        # Draw one plausible true rate for A.
        a_rate = _beta_sample(rng, a_alpha, a_beta)
        # Draw one plausible true rate for B.
        b_rate = _beta_sample(rng, b_alpha, b_beta)
        # Skip draws where A's rate is zero, since lift would divide by zero.
        if a_rate == 0:
            continue
        # Lift is the relative improvement of B over A, as a fraction.
        total_lift += (b_rate - a_rate) / a_rate
    # Return the average lift across draws, as a fraction (0.1 means +10%).
    return total_lift / draws


# Summarise one variant's results: rate, and a 95% credible interval.
def variant_summary(conversions, exposures, draws=20000, seed=42):
    # With no exposures, report zeros and an empty interval.
    if exposures == 0:
        return {"rate": 0.0, "ci_low": 0.0, "ci_high": 0.0}
    # Use a seeded generator so the summary is reproducible.
    rng = random.Random(seed)
    # Build the Beta posterior parameters for this variant.
    alpha = 1 + conversions
    # Count non-conversions for the second Beta parameter.
    beta = 1 + (exposures - conversions)
    # Collect many samples of the true conversion rate.
    samples = [_beta_sample(rng, alpha, beta) for _ in range(draws)]
    # Sort the samples so we can read off percentiles.
    samples.sort()
    # The point estimate is the plain observed conversion rate.
    rate = conversions / exposures
    # The low end of the 95% credible interval is the 2.5th percentile.
    ci_low = samples[int(0.025 * draws)]
    # The high end is the 97.5th percentile.
    ci_high = samples[int(0.975 * draws)]
    # Return the rate and interval as a small dict.
    return {"rate": rate, "ci_low": ci_low, "ci_high": ci_high}
