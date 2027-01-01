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
             This includes every print stock unless and until one is fitted.
"""

PUBLICATIONS = {
    "A01": "Kodak motion picture archive lead (identity only; no measured curve in repo)",
    "A03": "Kodak photographic archive lead (identity only; no measured curve in repo)",
    "A04": "Fujifilm photographic archive lead (identity only; no measured curve in repo)",
    "A11": "Fujifilm Professional Film Data Guide (identity and qualitative intent only)",
    "D05": "Comparative stock discovery index (identity only; no measured curve in repo)",
    "H01": "Historical film process index (identity only; no measured curve in repo)",
    "H03": "Historical reversal film lead (identity only; no measured curve in repo)",
    "K02": "Kodak historical motion picture catalog (identity only; no measured curve in repo)",
    "M5285": "Kodak Ektachrome 100D 5285 lead (identity only; no measured curve in repo)",
    "X01": "External photographic stock lead (identity only; no measured curve in repo)",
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
    "eastman_5294_400t": ("modelled", None),
    # Creative approximations from the expanded catalog.
    "kodak_5212": ("modelled", None),
    "vision3_200d": ("modelled", None),
    "kodak_3_250d": ("modelled", None),
    "kodak_5299": ("modelled", None),
    "kodak_5230": ("modelled", None),
    "kodak_5231": ("modelled", None),
    "kodak_5222": ("modelled", None),
    "kodak_7266": ("modelled", None),
    "ektachrome_ecn2": ("modelled", None),
    "fuji_8552": ("modelled", None),
    "fuji_8624": ("modelled", None),
    "fuji_8621": ("modelled", None),
    "fuji_8622": ("modelled", None),
    "fuji_8672": ("modelled", None),
    "vision3_200t_85": ("modelled", None),
    "vision3_500t_85": ("modelled", None),
    "kodak_5247_1974_85": ("modelled", None),
    "kodak_5293_1982_85": ("modelled", None),

    "vision3_50d": ("modelled", "H-1-5203t"),
    "vision3_200t": ("modelled", "H-1-5213t"),
    "vision3_250d": ("modelled", "H-1-5207t"),
    "vision3_500t": ("modelled", "H-1-5219t"),
    "eterna_250d": ("modelled", "KB-0707E"),
    "eterna_500t": ("modelled", "KB-0707E"),
    "eterna_vivid_250d": ("modelled", "KB-0707E"),
    # Creative approximations. No measured manufacturer curves.
    "fuji_8563": ("modelled", "KB-0707E"),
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
    "kodak_5294": ("modelled", None),  # E-6 reversal identity; no publication in repo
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
}

PRINT_SOURCE = {
    # Creative approximations from the expanded catalog.
    "kodak_5383": ("modelled", None),
    "supra_endura": ("modelled", None),
    "portrait_endura": ("modelled", None),
    "premier_endura": ("modelled", None),
    "kodak_edge": ("modelled", None),
    "ultra_endura": ("modelled", None),
    "crystal_archive_ii": ("modelled", None),
    "kodak_2383_b": ("modelled", None),
    "kodak_3_2383": ("modelled", None),

    "kodak_2383": ("modelled", "H-1-2383t"),
    "kodak_2393": ("modelled", "H-1-2393t"),
    "fuji_3510": ("modelled", "KB-0707E"),
    "fuji_3513di": ("modelled", "KB-0707E"),
    "kodak_2302": ("modelled", None),
    # Creative approximations. No measured manufacturer curves.
    "ilfobrom_galerie_fb1k": ("modelled", None),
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
    **dict.fromkeys(("pro160s", "pro160c", "pro800z", "reala100", "astia100f", "velvia100f"),
                    ("modelled", "A11")),
    # QA4 interpretive fixed finishes (no measured curves; identity leads only).
    "kodachrome25": ("modelled", "A03"),
    "kodachrome200": ("modelled", "A03"),
    "ektachrome64t_7280": ("modelled", "A01"),
    "kodak_5285": ("modelled", "M5285"),
    "plusx7265": ("modelled", "A01"),
    "bw400cn": ("modelled", "A03"),
    "kodak_t400cn": ("modelled", "X01"),
    "portra160nc": ("modelled", "A03"),
    "portra160vc": ("modelled", "A03"),
    "portra400nc": ("modelled", "A03"),
    "portra400vc": ("modelled", "A03"),
    "vericolor_iii": ("modelled", "D05"),
    "trix320": ("modelled", "A03"),
    "natura1600": ("modelled", "A04"),
    "provia400x": ("modelled", "A04"),
    "sensia100": ("modelled", "A04"),
    "neopan400": ("modelled", "A04"),
    "neopan1600": ("modelled", "A04"),
    "fp100c": ("modelled", "D05"),
    "agfa_scala_200x": ("modelled", "H03"),
    "agfa_vista_100": ("modelled", "D05"),
    "fomapan200": ("modelled", "X01"),
    # Creative approximations from the expanded catalog.
    "kodakkrome64": ("modelled", None),
    "fuji400": ("modelled", None),
    "cinestill800t": ("modelled", None),
    "cinestill400d": ("modelled", None),
    "cinestill50d": ("modelled", None),
    "portra800": ("modelled", None),
    "vista400": ("modelled", None),
    "proimage100": ("modelled", None),
    "colorplus200": ("modelled", None),
    "ultramax400": ("modelled", None),
    "ultramax800": ("modelled", None),
    "fujicolor200": ("modelled", None),
    "ilfocolor400": ("modelled", None),
    "dcf100": ("modelled", None),
    "lomocolor100": ("modelled", None),
    "aerocolor100": ("modelled", None),
    "phoenix": ("modelled", None),
    "prestige200": ("modelled", None),
    "centuria200": ("modelled", None),
    "vista200": ("modelled", None),
    "venus800": ("modelled", None),
    "color92": ("modelled", None),
    "ektachromec41": ("modelled", None),
    "purplexr": ("modelled", None),
    "redscalexr": ("modelled", None),
    "delightart100": ("modelled", None),
    "metropolisxr": ("modelled", None),
    "xp2400": ("modelled", None),
    "ektachromee6": ("modelled", None),
    "velvia100": ("modelled", None),
    "velvia50": ("modelled", None),
    "provia100f": ("modelled", None),
    "elitechrome100expired": ("modelled", None),
    "instaxcolor": ("modelled", None),
    "instaxmonochrome": ("modelled", None),
    "delta400": ("modelled", None),
    "tmax400": ("modelled", None),
    "trix400": ("modelled", None),
    "aristaultra400": ("modelled", None),
    "pan400": ("modelled", None),
    "fomapan400": ("modelled", None),
    "retro400s": ("modelled", None),
    "streetpan400": ("modelled", None),
    "holga400": ("modelled", None),
    "tmax3200": ("modelled", None),
    "delta3200": ("modelled", None),
    "acros100ii": ("modelled", None),
    "fp4125": ("modelled", None),
    "tmax100": ("modelled", None),
    "panf50": ("modelled", None),
    "sfx200": ("modelled", None),
    "cinestillxx250": ("modelled", None),
    "delta100": ("modelled", None),
    "ortho80": ("modelled", None),
    "fomapan100": ("modelled", None),
    "monolit64": ("modelled", None),
    "portra800_push1": ("modelled", None),
    "portra800_push2": ("modelled", None),
    "verita200d": ("modelled", None),
    "fujifilmc200": ("modelled", None),
    "fujifilmxtra400": ("modelled", None),
    "kodakektachrome100": ("modelled", None),
    "violetshift": ("modelled", None),
    "kodakchrome100": ("modelled", None),
    "fujivelvet100": ("modelled", None),
    "fujichrome100f": ("modelled", None),
    "eastmanxx2302": ("modelled", None),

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


# Alternate gauge codes from research/identities.json. They describe stock
# identity only. They do not change the calibration status or grade key.
STOCK_ALIASES = {"fuji_8547": "8647", "eterna_500t": "8573 8673",
           "eterna_vivid_250d": "8546 8646", "eterna_250d": "8563 8663",
           "fuji_8563": "8663", "fuji_8592": "8692", "kodak_5293_1992": "7293",
           "kodak_5218": "7218", "kodak_2302": "3302", "kodak_5222": "7222"}
