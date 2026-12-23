"""Offline monthly planning model. All defaults are illustrative USD assumptions."""
import argparse
import json
import math

# cash setup or monthly fee, cost per collected row, labor hours, usable share
SCENARIOS = {
    "public_context": (0, 0, 2, .9),
    "authorized_merchant": (0, 0, 8, .70),
    "first_party_survey": (0, 0, 12, .80),
    "pollfish": (0, 2, 3, .75),
    "prolific": (0, .96, 4, .60),
    "licensed_feed_placeholder": (1500, 0, 3, .65),
}


def estimate(fixed, unit, hours, yield_rate, *, rows=1000, wage=25, price=99,
             customers=20, delivery=9, overhead=100):
    if not all(math.isfinite(x) and x >= 0 for x in
               (fixed, unit, hours, yield_rate, rows, wage, price, customers, delivery, overhead)):
        raise ValueError("Use nonnegative finite inputs")
    if yield_rate > 1 or type(rows) is not int or type(customers) is not int:
        raise ValueError("Expected whole counts and yield between zero and one")
    usable = math.floor(rows * yield_rate)
    cash = fixed + rows * unit
    cost = cash + wage * hours
    revenue = customers * price
    contribution = customers * (price - delivery) - cost
    return dict(usable=usable, acquisition_cash=round(cash, 2), loaded_cost=round(cost, 2),
                usd_per_usable=round(cost / usable, 4) if usable else None,
                gross_margin_pct=round(100 * contribution / revenue, 2) if revenue else None,
                operating_result=round(contribution - overhead, 2),
                break_even_customers=math.ceil((cost + overhead) / (price - delivery))
                if price > delivery and usable else None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key, default in dict(rows=1000, customers=20, price=99., wage=25.,
                             overhead=100., delivery=9.).items():
        parser.add_argument("--" + key, type=type(default), default=default)
    parser.add_argument("--license-fee", type=float, default=1500)
    params = vars(parser.parse_args())
    fee = params.pop("license_fee")
    SCENARIOS["licensed_feed_placeholder"] = (fee, 0, 3, .65)
    print(json.dumps({k: estimate(*v, **params) for k, v in SCENARIOS.items()}, indent=2))
