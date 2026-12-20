"""Where every stock number comes from.

The datasheets are the foundation of this project, not a garnish. Every stock
in the engine is either fitted to a published curve or modelled within a family
whose curve was published — and this module records which, per stock, so that
claim can be checked instead of trusted.

`tests/test_provenance.py` fails if a stock exists without an entry here.

Status vocabulary:

  measured   the curve was fitted to the manufacturer's plotted characteristic
             curve. The publication is named and the fit residual is recorded
             in reference/SOURCES.md.
  modelled   numbers are inside the published family's range but no curve was
             digitised for this exact stock. Still a data change to replace.
  print      a print stock, defined by its own sheet where one exists.
"""

PUBLICATIONS = {
    "E-4050": "Kodak Professional Portra 400, Jan 2025",
    "E-4051": "Kodak Professional Portra 160",
    "E-4046": "Kodak Professional Ektar 100",
    "H-1-5219t": "Kodak Vision3 500T 5219/7219",
    "H-1-5207t": "Kodak Vision3 250D 5207/7207",
    "H-1-5213t": "Kodak Vision3 200T 5213/7213",
    "H-1-5203t": "Kodak Vision3 50D 5203/7203",
    "H-1-2383t": "Kodak Vision Color Print Film 2383/3383",
    "H-1-2393t": "Kodak Vision Premier 2393",
    "KB-0707E": "Fujifilm Motion Picture Film Manual",
    "FUJI-400H": "Fujicolor Pro 400H datasheet",
    "ILFORD-HP5": "Ilford HP5 Plus technical information",
}

NEGATIVE_SOURCE = {
    "vision3_50d": ("modelled", "H-1-5203t"),
    "vision3_200t": ("modelled", "H-1-5213t"),
    "vision3_250d": ("modelled", "H-1-5207t"),
    "vision3_500t": ("modelled", "H-1-5219t"),
    "eterna_250d": ("modelled", "KB-0707E"),
    "eterna_500t": ("modelled", "KB-0707E"),
    "eterna_vivid_250d": ("modelled", "KB-0707E"),
    # Creative approximations. No measured manufacturer curves.
    "kodak_5260": ("modelled", None),
    "kodak_5201": ("modelled", None),
    "kodak_5205": ("modelled", None),
    "kodak_5217": ("modelled", None),
    "kodak_5218": ("modelled", None),
    "kodak_5229": ("modelled", None),
    "kodak_5298": ("modelled", None),
    "kodak_5287": ("modelled", None),
    "kodak_5293_1992": ("modelled", None),
    "kodak_5248_100t": ("modelled", None),
    "kodak_5245": ("modelled", None),
    "kodak_5296": ("modelled", None),
    "kodak_5263": ("modelled", None),
    "kodak_5277": ("modelled", None),
    "kodak_5284": ("modelled", None),
    "kodak_5620": ("modelled", None),
    "kodak_5289": ("modelled", None),
    "kodak_5274": ("modelled", None),
    "kodak_5246": ("modelled", None),
    "kodak_5279": ("modelled", None),
    "kodak_5247_1974": ("modelled", None),
    "kodak_5293_1982": ("modelled", None),
    "kodak_5247_1983": ("modelled", None),
    "kodak_5294": ("modelled", None),
    "kodak_5297": ("modelled", None),
    "kodak_5247_16d": ("modelled", None),
    "kodak_5248_1952": ("modelled", None),
    "kodak_5250": ("modelled", None),
    "kodak_5251": ("modelled", None),
    "kodak_5254": ("modelled", None),
    "fuji_8543": ("modelled", None),
    "fuji_8547": ("modelled", None),
    "fuji_8553": ("modelled", None),
    "fuji_8583": ("modelled", None),
    "fuji_8592": ("modelled", None),
    "fuji_8518": ("modelled", None),
    "fuji_8572": ("modelled", None),
    "fuji_8532": ("modelled", None),
    "kodak_5222": ("modelled", None),
    "kodak_7266": ("modelled", None),
    "kodak_ektachrome_ecn2": ("modelled", None),
}

PRINT_SOURCE = {
    "kodak_2383": ("modelled", "H-1-2383t"),
    "kodak_2393": ("modelled", "H-1-2393t"),
    "fuji_3510": ("modelled", "KB-0707E"),
    "fuji_3513di": ("modelled", "KB-0707E"),
    "kodak_2302": ("modelled", None),
    # Creative approximations. No measured manufacturer curves.
    "kodak_5386": ("modelled", None),
    "kodak_5384_1992": ("modelled", None),
    "kodak_5380": ("modelled", None),
    "kodak_5384_1982": ("modelled", None),
    "kodak_5381_1972": ("modelled", None),
    "kodak_5385_1962": ("modelled", None),
    "kodak_5381_1950": ("modelled", None),
    "kodak_5382_1952": ("modelled", None),
    "kodak_2395": ("modelled", None),
    "kodak_5385_1993": ("modelled", None),
    "fuji_3523xd": ("modelled", None),
    "fuji_3513d": ("modelled", None),
}

STILL_SOURCE = {
    "portra400": ("measured", "E-4050"),
    "portra160": ("measured", "E-4051"),
    "ektar100": ("measured", "E-4046"),
    "gold200": ("modelled", None),
    "pro400h": ("modelled", "FUJI-400H"),
    "superia400": ("modelled", None),
    "hp5": ("modelled", "ILFORD-HP5"),
}

# The two numbers that do most of the work, and where they come from.
CALIBRATION = {
    "print_density_stills": (
        0.82,
        "E-4050/E-4051: the grey card reads 0.77-0.87 on a reflection print",
    ),
    "print_density_cinema": (
        1.06,
        "H-1-2383t: the LAD patch prints to a neutral 1.0 visual density",
    ),
}


def source_for(kind, name):
    """(status, publication) for one stock, negative or print."""
    table = {"still": STILL_SOURCE, "negative": NEGATIVE_SOURCE, "print": PRINT_SOURCE}[kind]
    if name not in table:
        raise KeyError(f"no provenance recorded for {kind} {name!r}")
    return table[name]


def summary():
    """Counts by status, for reporting."""
    counts = {}
    for table in (STILL_SOURCE, NEGATIVE_SOURCE, PRINT_SOURCE):
        for status, _pub in table.values():
            counts[status] = counts.get(status, 0) + 1
    return counts
