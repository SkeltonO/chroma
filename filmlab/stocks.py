"""Stock models.

These are modelled from published characteristic curves and published printer
points, not measured from your scans. They are the starting point for a fit;
every number here is a knob the pipeline reads, so replacing them with values
fitted from real scans or from the manufacturer datasheets is a data change,
not a code change.

Two families:

  STILLS   a film and the minilab that printed it, as one fixed look. That is
           how the reference presets and LUTs are made: the photographer picks
           the film, the lab does the rest.
  CINEMA   a camera negative and a print stock are separate decisions, so they
           are stored separately and composed on demand. Vision3 500T on 2383
           and 500T on 3513 are two different looks from one negative.

Units: density is log10, exposure is stops from mid-grey (18%). gamma is
density per stop. A negative's gamma is therefore roughly a third of the
density-per-log-E contrast figure the datasheets quote.
"""

NEG = dict(speed=-5.00, gamma=0.18, dmin=0.20, dmax=2.60, toe=0.15, shoulder=0.20)
PRT = dict(gamma=0.72, dmin=0.06, dmax=3.00, toe=0.30, shoulder=0.25)

DYE = [[1.00, 0.06, 0.02], [0.04, 1.00, 0.05], [0.02, 0.07, 1.00]]


def _neg(**kw):
    return {**NEG, **kw}


def _prt(**kw):
    return {**PRT, **kw}


# ---------------------------------------------------------------- stills

STILLS = {
    # --- colour negative ---
    "portra400": dict(
        label="Kodak Portra 400",
        neg=_neg(
            gamma=0.1688, dmin=0.651, dmax=3.937, toe=0.068, shoulder=0.523,
            speed=-8.100,  # fitted to E-4050
        ),
        prt=_prt(),
        print_density=0.82,  # E-4050: grey card reads 0.77-0.87
        crosstalk=DYE,
        halation=0.35,
        grain=0.22,
        speed_balance=(-0.2630, 0.0, +0.0930),  # measured layer speeds
    ),
    "portra160": dict(
        label="Kodak Portra 160",
        neg=_neg(
            gamma=0.1649, dmin=0.618, dmax=2.706, toe=0.060, shoulder=0.200,
            speed=-7.900,  # fitted to E-4051
        ),
        prt=_prt(),
        print_density=0.82,  # E-4051 carries the same grey-card aim
        crosstalk=[[1.00, 0.05, 0.02], [0.04, 1.00, 0.04], [0.02, 0.05, 1.00]],
        halation=0.28,
        grain=0.13,
        speed_balance=(+0.1730, 0.0, -0.0910),  # measured layer speeds
    ),
    "ektar100": dict(
        label="Kodak Ektar 100",
        neg=_neg(
            gamma=0.2018, dmin=0.635, dmax=3.429, toe=0.096, shoulder=1.000,
            speed=-7.500,  # fitted to E-4046
        ),
        prt=_prt(),
        print_density=0.80,
        crosstalk=[[1.00, 0.07, 0.03], [0.05, 1.00, 0.05], [0.03, 0.08, 1.00]],
        halation=0.30,
        grain=0.10,
        speed_balance=(-0.0020, 0.0, -0.0770),  # measured layer speeds
    ),
    "gold200": dict(
        label="Kodak Gold 200",
        neg=_neg(
            gamma=0.1774, dmin=0.646, dmax=2.341, toe=0.129, shoulder=0.205,
            speed=-7.820,  # fitted to E-7022
        ),
        prt=_prt(),
        print_density=0.82,
        crosstalk=[[1.00, 0.08, 0.03], [0.06, 1.00, 0.06], [0.04, 0.09, 1.00]],
        halation=0.38,
        grain=0.20,
        speed_balance=(-0.1860, 0.0, -0.1920),  # measured layer speeds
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


# ---------------------------------------------------------------- cinema parts

# Camera negatives. Values are modelled within each family; fit against a real
# scan (or a digitised datasheet curve) before treating them as measured.
NEGATIVE = {
    "vision3_50d": dict(
        label="Kodak Vision3 50D",
        neg=_neg(gamma=0.190, dmin=0.19, dmax=3.05),
        halation=0.18,
        grain=0.08,
        speed_balance=(0.00, 0.00, 0.01),
    ),
    "vision3_200t": dict(
        label="Kodak Vision3 200T",
        neg=_neg(gamma=0.190, dmin=0.22, dmax=3.10),
        halation=0.22,
        grain=0.15,
        speed_balance=(-0.01, 0.00, 0.05),
    ),
    "vision3_250d": dict(
        label="Kodak Vision3 250D",
        neg=_neg(gamma=0.185, dmin=0.18, dmax=3.15),
        halation=0.22,
        grain=0.14,
        speed_balance=(0.00, 0.00, 0.02),
    ),
    "vision3_500t": dict(
        label="Kodak Vision3 500T",
        neg=_neg(gamma=0.190, dmin=0.20, dmax=3.10),
        halation=0.26,
        grain=0.20,
        speed_balance=(-0.04, 0.00, 0.06),
    ),
    "eterna_250d": dict(
        label="Fuji Eterna 250D",
        neg=_neg(gamma=0.180, dmin=0.20, dmax=3.00),
        halation=0.24,
        grain=0.15,
        speed_balance=(0.00, 0.01, 0.04),
    ),
    "eterna_500t": dict(
        label="Fuji Eterna 500T",
        neg=_neg(gamma=0.185, dmin=0.22, dmax=3.05),
        halation=0.28,
        grain=0.22,
        speed_balance=(-0.02, 0.00, 0.07),
    ),
    "eterna_vivid_250d": dict(
        label="Fuji Eterna Vivid 250D",
        neg=_neg(gamma=0.200, dmin=0.20, dmax=3.10),
        halation=0.24,
        grain=0.16,
        speed_balance=(0.02, 0.00, 0.05),
    ),
}

# Print stocks. print_density is the density the print carries at mid-grey:
# Kodak publishes a LAD aim of about 1.06 Status A for 2383, which is a
# projected print, not the ~0.82 of a reflection paper print.
PRINT = {
    "kodak_2383": dict(
        label="Kodak 2383",
        prt=_prt(gamma=0.780, dmin=0.06, dmax=3.10, toe=0.30, shoulder=0.28),
        print_density=1.06,
        crosstalk=DYE,
    ),
    "kodak_2393": dict(
        label="Kodak Vision Premier 2393",
        prt=_prt(gamma=0.860, dmin=0.04, dmax=3.30, toe=0.26, shoulder=0.24),
        print_density=1.10,
        crosstalk=[[1.00, 0.07, 0.02], [0.04, 1.00, 0.05], [0.02, 0.08, 1.00]],
    ),
    "fuji_3510": dict(
        label="Fuji 3510",
        prt=_prt(gamma=0.740, dmin=0.06, dmax=2.95, toe=0.32, shoulder=0.30),
        print_density=1.04,
        crosstalk=[[1.00, 0.06, 0.03], [0.05, 1.00, 0.06], [0.03, 0.07, 1.00]],
    ),
    "fuji_3513di": dict(
        label="Fuji Eterna-CP 3513DI",
        prt=_prt(gamma=0.760, dmin=0.05, dmax=3.00, toe=0.30, shoulder=0.28),
        print_density=1.05,
        crosstalk=[[1.00, 0.06, 0.03], [0.05, 1.00, 0.05], [0.03, 0.07, 1.00]],
    ),
    "kodak_2302": dict(
        label="Kodak 2302 (B&W print)",
        prt=_prt(gamma=0.850, dmin=0.04, dmax=2.90, toe=0.24, shoulder=0.26),
        print_density=0.95,
        crosstalk=[[1.00, 0.00, 0.00], [0.00, 1.00, 0.00], [0.00, 0.00, 1.00]],
        monochrome=True,
    ),
}


def compose(negative, print_stock):
    """One camera negative on one print stock."""
    n = NEGATIVE[negative]
    p = PRINT[print_stock]
    mono = bool(n.get("monochrome") or p.get("monochrome"))
    return dict(
        label=f"{n['label']} / {p['label']}",
        neg=dict(n["neg"]),
        prt=dict(p["prt"]),
        print_density=p["print_density"],
        crosstalk=p["crosstalk"],
        halation=n["halation"],
        grain=n["grain"],
        speed_balance=n["speed_balance"],
        monochrome=mono,
        negative=negative,
        print_stock=print_stock,
    )


# Default pairings, so `--stock vision3_500t` does the obvious thing.
DEFAULT_PRINT = {
    "vision3_50d": "kodak_2383",
    "vision3_200t": "kodak_2383",
    "vision3_250d": "kodak_2383",
    "vision3_500t": "kodak_2383",
    "eterna_250d": "fuji_3513di",
    "eterna_500t": "fuji_3513di",
    "eterna_vivid_250d": "fuji_3513di",
}

STOCKS = {k: compose(k, DEFAULT_PRINT[k]) for k in NEGATIVE}
STOCKS.update(STILLS)


def all_stocks():
    """Every still film, plus every negative on every print stock.

    The plugin menu lists this; the CLI accepts the same keys. Pairing is a
    first-class choice because a negative is not a look until it is printed.
    """
    out = dict(STOCKS)
    for neg in NEGATIVE:
        for prt in PRINT:
            out[f"{neg}@{prt}"] = compose(neg, prt)
    return out


def _key(name):
    return name.lower().replace(" ", "").replace("-", "").replace("_", "")


_NEG_KEY = {_key(k): k for k in NEGATIVE}
_PRT_KEY = {_key(k): k for k in PRINT}


def get(name):
    """Look up a stock.

    Accepts `vision3_500t` (default print) or `vision3_500t@fuji_3510` for an
    explicit pair. Still stocks take no print argument.
    """
    if "@" in name:
        negative, print_stock = name.split("@", 1)
        nk, pk = _key(negative), _key(print_stock)
        if nk not in _NEG_KEY:
            raise KeyError(f"unknown camera negative {negative!r}; have {sorted(NEGATIVE)}")
        if pk not in _PRT_KEY:
            raise KeyError(f"unknown print stock {print_stock!r}; have {sorted(PRINT)}")
        return compose(_NEG_KEY[nk], _PRT_KEY[pk])

    key = _key(name)
    for k, v in STOCKS.items():
        if _key(k) == key:
            return v
    raise KeyError(f"unknown stock {name!r}; have {sorted(STOCKS)}")
