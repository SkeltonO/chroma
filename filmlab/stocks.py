"""Stock models.

These are modelled from published characteristic curves and published printer
points, not measured from your scans. They are the starting point for a fit;
every number here is a knob the pipeline reads, so replacing them with values
fitted from real scans is a data change, not a code change.

Units: density is log10, exposure is stops from mid-grey (18%). gamma is
density per stop. Values below are typical ranges for the stock family, tuned
so a neutral 18% grey stays neutral after the print stage.
"""

NEG = dict(speed=-5.00, gamma=0.18, dmin=0.20, dmax=2.60, toe=0.15, shoulder=0.20)
PRT = dict(gamma=0.72, dmin=0.06, dmax=3.00, toe=0.30, shoulder=0.25)


def _neg(**kw):
    return {**NEG, **kw}


def _prt(**kw):
    return {**PRT, **kw}


STOCKS = {
    # --- colour negative ---
    "portra400": dict(
        label="Kodak Portra 400",
        neg=_neg(gamma=0.17, dmax=2.45),
        prt=_prt(),
        print_density=0.78,
        crosstalk=[[1.00, 0.06, 0.02], [0.04, 1.00, 0.05], [0.02, 0.07, 1.00]],
        halation=0.35,
        grain=0.22,
        speed_balance=(0.02, 0.00, 0.06),
    ),
    "portra160": dict(
        label="Kodak Portra 160",
        neg=_neg(gamma=0.185, dmax=2.50),
        prt=_prt(),
        print_density=0.76,
        crosstalk=[[1.00, 0.05, 0.02], [0.04, 1.00, 0.04], [0.02, 0.05, 1.00]],
        halation=0.28,
        grain=0.13,
        speed_balance=(0.02, 0.00, 0.05),
    ),
    "ektar100": dict(
        label="Kodak Ektar 100",
        neg=_neg(gamma=0.21, dmax=2.70),
        prt=_prt(),
        print_density=0.74,
        crosstalk=[[1.00, 0.07, 0.03], [0.05, 1.00, 0.05], [0.03, 0.08, 1.00]],
        halation=0.30,
        grain=0.10,
        speed_balance=(0.00, 0.00, 0.10),
    ),
    "gold200": dict(
        label="Kodak Gold 200",
        neg=_neg(gamma=0.19, dmax=2.55),
        prt=_prt(),
        print_density=0.80,
        crosstalk=[[1.00, 0.08, 0.03], [0.06, 1.00, 0.06], [0.04, 0.09, 1.00]],
        halation=0.38,
        grain=0.20,
        speed_balance=(0.03, 0.00, 0.10),
    ),
    "pro400h": dict(
        label="Fuji Pro 400H",
        neg=_neg(gamma=0.17, dmax=2.40),
        prt=_prt(),
        print_density=0.82,
        crosstalk=[[1.00, 0.05, 0.04], [0.05, 1.00, 0.05], [0.04, 0.06, 1.00]],
        halation=0.32,
        grain=0.24,
        speed_balance=(0.00, 0.02, 0.08),
    ),
    "superia400": dict(
        label="Fuji Superia 400",
        neg=_neg(gamma=0.20, dmax=2.60),
        prt=_prt(),
        print_density=0.80,
        crosstalk=[[1.00, 0.09, 0.03], [0.07, 1.00, 0.07], [0.05, 0.10, 1.00]],
        halation=0.36,
        grain=0.30,
        speed_balance=(0.00, 0.03, 0.12),
    ),
    # --- motion picture negative + print ---
    "vision3_250d": dict(
        label="Kodak Vision3 250D / 2383",
        neg=_neg(gamma=0.185, dmin=0.18, dmax=2.55),
        prt=_prt(gamma=0.78, dmax=3.10),
        print_density=0.76,
        crosstalk=[[1.00, 0.05, 0.02], [0.03, 1.00, 0.04], [0.02, 0.05, 1.00]],
        halation=0.22,
        grain=0.14,
        speed_balance=(0.00, 0.00, 0.02),
    ),
    "vision3_500t": dict(
        label="Kodak Vision3 500T / 2383",
        neg=_neg(gamma=0.19, dmin=0.20, dmax=2.60),
        prt=_prt(gamma=0.78, dmax=3.10),
        print_density=0.78,
        crosstalk=[[1.00, 0.06, 0.02], [0.04, 1.00, 0.05], [0.02, 0.06, 1.00]],
        halation=0.26,
        grain=0.20,
        speed_balance=(-0.04, 0.00, 0.06),
    ),
    # --- B&W (colour channels driven by one dye layer) ---
    "hp5": dict(
        label="Ilford HP5 Plus",
        neg=_neg(gamma=0.24, dmin=0.10, dmax=2.70),
        prt=_prt(gamma=0.75, dmin=0.08, dmax=3.00),
        print_density=0.72,
        crosstalk=[[1.00, 0.00, 0.00], [0.00, 1.00, 0.00], [0.00, 0.00, 1.00]],
        halation=0.15,
        grain=0.42,
        speed_balance=(0.00, 0.00, 0.00),
        monochrome=True,
    ),
}


def get(name):
    key = name.lower().replace(" ", "").replace("-", "").replace("_", "")
    for k, v in STOCKS.items():
        if k.replace("_", "") == key:
            return v
    raise KeyError(f"unknown stock {name!r}; have {sorted(STOCKS)}")
