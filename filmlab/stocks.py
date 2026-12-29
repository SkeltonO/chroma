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

import copy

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
            speed=-7.820,  # modelled value; no digitised sheet in this repository
        ),
        prt=_prt(),
        print_density=0.82,
        crosstalk=[[1.00, 0.08, 0.03], [0.06, 1.00, 0.06], [0.04, 0.09, 1.00]],
        halation=0.38,
        grain=0.20,
        speed_balance=(-0.1860, 0.0, -0.1920),  # modelled layer balance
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
        label="Kodak 2302",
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
        crosstalk=[[v if i == j else v * n["mix"] for j, v in enumerate(row)]
                   for i, row in enumerate(p["crosstalk"])] if "mix" in n else p["crosstalk"],
        halation=n["halation"],
        grain=n["grain"],
        speed_balance=n["speed_balance"],
        monochrome=mono,
        negative=negative,
        print_stock=print_stock,
        processing=n.get("processing", "negative"),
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

# Freeze the original OFX choice indices. Archive profiles are creative
# approximations, not measured sensitometry or third-party colour transforms.
LEGACY_NEGATIVES = tuple(NEGATIVE)
LEGACY_PRINTS = tuple(PRINT)
# code, label, slope, grain, red/blue speed bias, halation
_ARCHIVE_NEGATIVES = (
    ("5260", "Vision2 5260 500T", .201, .22, -.046, .25),
    ("5201", "Vision2 5201 50D", .194, .095, .008, .16),
    ("5205", "Vision2 5205 250D", .187, .16, .013, .22),
    ("5217", "Vision2 5217 200T", .184, .15, -.034, .20),
    ("5218", "Vision2 5218 500T", .177, .24, -.042, .27),
    ("5229", "Vision2 Expression 5229 500T", .163, .25, -.032, .28),
    ("5298", "EXR 5298 500T", .201, .30, -.05, .30),
    ("5287", "EXR 5287 200T", .176, .21, -.029, .24),
    ("5293_1992", "EXR 5293 250T (1992)", .211, .22, -.036, .25),
    ("5248_100t", "EXR 5248 100T", .193, .16, -.033, .20),
    ("5245", "EXR 5245 50D", .204, .11, .021, .17),
    ("5296", "EXR 5296 500T", .195, .32, -.044, .31),
    ("5263", "Vision 5263 500T", .187, .26, -.052, .29),
    ("5277", "Vision 5277 320T", .172, .22, -.037, .27),
    ("5284", "Vision Expression 5284 500T", .169, .26, -.041, .28),
    ("5620", "Primetime 5620 640T", .164, .33, -.056, .32),
    ("5289", "Vision 5289 800T", .201, .36, -.062, .35),
    ("5274", "Vision 5274 200T", .192, .19, -.032, .22),
    ("5246", "Vision 5246 250D", .199, .20, .018, .24),
    ("5279", "Vision 5279 500T", .209, .26, -.048, .29),
    ("5247_1974", "Eastman 5247 100T (1974)", .202, .23, -.025, .29),
    ("5293_1982", "Eastman 5293 250T (1982)", .196, .28, -.034, .31),
    ("5247_1983", "Eastman 5247 125T (1983)", .194, .21, -.028, .26),
    ("5294", "Ektachrome 100D 5294", .187, .34, -.039, .34),  # reversal/E-6 stock; key preserved for compatibility
    ("5297", "Eastman 5297 250D", .193, .29, .025, .29),
    ("5247_16d", "Eastman 5247 16D", .213, .20, .037, .34),
    ("5248_1952", "Eastman 5248 25T (1952)", .21, .24, -.017, .35),
    ("5250", "Eastman 5250 50D", .204, .23, .032, .32),
    ("5251", "Eastman 5251 50T", .185, .25, -.019, .33),
    ("5254", "Eastman 5254 100T", .191, .28, -.023, .34),
    ("8543", "Eterna Vivid 8543 160T", .208, .14, -.027, .20),
    ("8547", "Eterna Vivid 8547 500T", .212, .23, -.044, .27),
    ("8553", "Eterna 8553 250T", .183, .16, -.019, .22),
    ("8583", "Eterna 8583 400T", .17, .21, -.03, .26),
    ("8592", "Reala 8592 500D", .199, .24, .014, .25),
    ("8518", "Super-F 8518 250T", .189, .19, -.026, .23),
    ("8572", "Super-F 8572 500T", .181, .27, -.031, .29),
    ("8532", "Fujicolor-A 8532 F-125T", .197, .22, -.016, .28),
)
# CHROMA interpretations of relative colour separation and roll-off.
# Lower off-diagonal dye mixing preserves more chroma at the same print aim.
_MIX = {"5217": .47, "5201": .65, "5229": .83, "5293_1992": .42,
        "5248_100t": .72, "5245": .55, "5277": .77, "5284": .8,
        "5620": 1.32, "5289": 1.18, "5279": .61, "5293_1982": .58,
        "5247_16d": .46, "5248_1952": .61, "5251": 1.26, "8543": .38,
        "8547": .59, "8583": .67, "8592": .79, "8572": .72}
_ROLL = {"5218": (.26, .20), "5229": (.27, .24), "5205": (.15, .14),
         "5298": (.15, .33), "5296": (.15, .31), "5287": (.32, .23),
         "5247_1983": (.22, .30), "5620": (.29, .36), "8583": (.24, .28)}
for code, label, slope, grain, bias, halo in _ARCHIVE_NEGATIVES:
    fuji = code.startswith("8")
    key = ("fuji_" if fuji else "kodak_") + code
    toe, shoulder = _ROLL.get(code, (.15, .20))
    # Keep neutral highlights on soft-toe emulsions as layer speeds diverge.
    bias *= (.15 / toe) ** 2
    processing = "reversal" if code == "5294" else "negative"
    NEGATIVE[key] = dict(mix=_MIX.get(code, 1.), label=("Fuji " if fuji else "Kodak ") + label,
                         neg=_neg(gamma=slope, dmin=.18 + grain*.15, dmax=3.05, toe=toe, shoulder=shoulder),
                         grain=grain, halation=halo, speed_balance=(bias * .65, 0., -bias * .65),
                         processing=processing)
    DEFAULT_PRINT[key] = "fuji_3523xd" if fuji else "kodak_2383"

# Print aim, shoulder and dye overlap vary independently from the negative.
for code, label, slope, base, peak, overlap in (
    ("5386", "Eastman EXR 5386", .81, .05, 3.15, .055),
    ("5384_1992", "Eastman 5384 (1992)", .79, .06, 3.04, .075),
    ("5380", "Eastman LC 5380", .66, .08, 2.80, .09),
    ("5384_1982", "Eastman 5384 (1982)", .77, .07, 2.98, .085),
    ("5381_1972", "Eastman 5381 (1972)", .75, .08, 2.93, .094),
    ("5385_1962", "Eastman 5385 (1962)", .78, .09, 2.88, .105),
    ("5381_1950", "Eastman 5381 (1950)", .73, .11, 2.75, .12),
    ("5382_1952", "Eastman 5382 (1952)", .76, .10, 2.82, .115),
    ("2395", "Kodak Vision Teleprint 2395", .69, .06, 2.85, .065),
    ("5385_1993", "Eastman LC 5385 (1993)", .68, .075, 2.86, .08),
    ("3523xd", "Fuji Eterna-CP 3523XD", .84, .045, 3.22, .035),
    ("3513d", "Fuji Eterna-CP 3513D", .755, .055, 3.01, .062),
):
    key = ("fuji_" if code.startswith("35") else "kodak_") + code
    PRINT[key] = dict(label=label, prt=_prt(gamma=slope, dmin=base, dmax=peak,
                      toe=.24+base, shoulder=.22+overlap), print_density=1.05,
                      crosstalk=[[1., overlap, .02], [.04, 1., overlap], [.025, overlap, 1.]])

# Preserve the entire 1.1 menu before appending new profiles.
_ORIGINAL_NEGATIVES = tuple(NEGATIVE)
_ORIGINAL_STILLS = STILLS.copy()
_ORIGINAL_PRINTS = tuple(PRINT)

# Modeled print and paper responses. No vendor profile data is embedded.
for key, label, slope, base, peak, overlap in (
    ("kodak_5383", "Eastman Color Print 5383", .765, .08, 2.94, .087),
    ("supra_endura", "Kodak Supra Endura", .73, .06, 2.43, .075),
    ("portrait_endura", "Kodak Portrait Endura", .67, .07, 2.36, .09),
    ("premier_endura", "Kodak Professional Endura Premier", .78, .05, 2.53, .06),
    ("kodak_edge", "Kodak Edge", .71, .075, 2.34, .083),
    ("ultra_endura", "Kodak Ultra Endura", .81, .045, 2.58, .05),
    ("crystal_archive_ii", "Fuji Crystal Archive II", .74, .055, 2.47, .066),
    ("kodak_2383_b", "Kodak 2383 B", .78, .055, 3.14, .064),
    ("kodak_3_2383", "Kodak 3.0 2383", .795, .05, 3.18, .058),
):
    PRINT[key] = dict(label=label, prt=_prt(gamma=slope, dmin=base, dmax=peak),
                      print_density=.82 if peak < 2.7 else 1.05,
                      crosstalk=[[1., overlap, .02], [.04, 1., overlap], [.025, overlap, 1.]])


# CHROMA approximations. Each row specifies slope, grain and red speed bias.
for key, label, slope, grain, bias in (
    ("kodak_5212", "Kodak Vision2 5212 100T", .192, .13, .012),
    ("vision3_200d", "Vision3 200D", .188, .15, .007),
    ("kodak_3_250d", "Kodak 3.0 250D", .19, .145, .011),
    ("kodak_5299", "Kodak Vision2 HD Scan 5299", .166, .25, .009),
    ("kodak_5230", "Kodak Vision2 Indie 5230", .184, .28, .015),
    ("kodak_5231", "Kodak Plus-X 5231", .22, .16, 0),
    ("kodak_5222", "Kodak Double-X 5222", .215, .30, 0),
    ("kodak_7266", "Kodak Tri-X 7266", .23, .38, 0),
    ("ektachrome_ecn2", "Ektachrome 100D (ECN-2)", .225, .14, -.018),
    ("fuji_8552", "Fuji Super-F 8552 250D", .19, .18, -.018),
    ("fuji_8624", "Fuji Super-F 8624 250D", .186, .20, -.024),
    ("fuji_8621", "Fuji Super-F 8621 64D", .194, .11, -.012),
    ("fuji_8622", "Fuji Super-F 8622 64D", .198, .13, -.019),
    ("fuji_8672", "Fuji Super-F 8672 500T", .18, .28, -.028),
):
    mono = key in {"kodak_5231", "kodak_5222", "kodak_7266"}
    NEGATIVE[key] = dict(label=label, neg=_neg(gamma=slope, dmax=3.05),
                         grain=grain, halation=.14 + grain * .5, monochrome=mono,
                         speed_balance=(bias, 0., -bias), processing="negative")
    DEFAULT_PRINT[key] = "kodak_2302" if mono else (
        "fuji_3523xd" if key.startswith("fuji") else "kodak_2383")

# Photo interpretations use a fixed built-in finish like the original stills.
# Label, relative contrast and grain, colour bias (None for silver images).
for label, contrast, texture, warmth in (
    ("Kodak Krome 64", 1.31, .56, .041), ("Fuji 400", 1.06, 1.13, -.023),
    ("CineStill 800T", .96, 1.4, -.05), ("CineStill 400D", 1.02, 1., .02),
    ("CineStill 50D", 1.08, .55, .01), ("Portra 800", .95, 1.3, .03),
    ("Vista 400", 1.06, 1.2, .035), ("ProImage 100", .98, .7, .02),
    ("ColorPlus 200", 1.05, .9, .05), ("UltraMax 400", 1.09, 1.1, .04),
    ("UltraMax 800", 1.04, 1.5, .045), ("Fujicolor 200", 1.03, .9, -.025),
    ("Ilfocolor 400", 1.04, 1.18, .014), ("DCF 100", 1.1, .76, -.01),
    ("Lomo Color 100", 1.12, .8, .05), ("Aerocolor 100", 1.14, .62, .06),
    ("Phoenix", 1.32, 1.35, .12), ("Prestige 200", 1.02, .88, -.01),
    ("Centuria 200", 1.04, .94, .018), ("Vista 200", 1.07, .89, .03),
    ("Venus 800", .98, 1.48, -.03), ("Color92", .93, 1.12, .052),
    ("Ektachrome C41", 1.3, .74, -.06), ("Purple XR", 1.16, 1.1, -.09),
    ("Redscale XR", 1.12, 1.14, .35), ("Delight Art 100", 1.13, .8, .09),
    ("Metropolis XR", .93, 1.3, -.04), ("XP2 400", .90, .65, None),
    ("Ektachrome E6", 1.25, .63, -.015), ("Velvia 100", 1.35, .58, .03),
    ("Velvia 50", 1.4, .49, .04), ("Provia 100F", 1.21, .6, -.012),
    ("Elite Chrome 100 Expired", 1.15, .9, .069), ("Instax Color", 1.16, .84, -.04),
    ("Instax Monochrome", 1.14, .74, None), ("Delta 400", .98, .78, None),
    ("T-MAX 400", 1.04, .72, None), ("Tri-X 400", 1.08, 1.05, None),
    ("Arista Ultra 400", 1.05, 1.1, None), ("Pan 400", 1.02, .97, None),
    ("Fomapan 400", 1.11, 1.16, None), ("Retro 400S", 1.18, .9, None),
    ("StreetPan 400", 1.2, .95, None), ("Holga 400", 1.09, 1.24, None),
    ("T-MAX 3200", .96, 1.6, None), ("Delta 3200", .91, 1.72, None),
    ("Acros 100II", 1.02, .43, None), ("FP4 125", 1.06, .58, None),
    ("T-MAX 100", 1.1, .46, None), ("PanF 50", 1.16, .4, None),
    ("SFX 200", 1.12, .87, None), ("CineStill XX 250", 1.07, .93, None),
    ("Delta 100", 1.13, .48, None), ("Ortho 80", 1.24, .52, None),
    ("Fomapan 100", 1.19, .68, None), ("Monolit 64", 1.28, .47, None),
):
    profile = copy.deepcopy(STILLS["hp5" if warmth is None else "portra400"])
    profile["label"] = label
    profile["grain"] *= texture
    profile["prt"]["gamma"] *= contrast
    if warmth is not None:
        profile["speed_balance"] = (warmth, 0., -warmth)
    if label.startswith("CineStill") and warmth is not None:
        profile["halation"] = .7
    key = label.lower().replace(" ", "").replace("-", "")
    if label in ("Ektachrome E6", "Velvia 100", "Velvia 50", "Provia 100F"):
        profile["processing"] = "reversal"
    STILLS[key] = profile
STILLS["portra800"]["label"] = "Kodak Portra 800"
STILLS["kodakkrome64"]["label"] = "Kodak Kodachrome 64"

# Missing reference catalogue profiles. Appended after the frozen legacy menu.
NEGATIVE["fuji_8563"] = dict(
    label="Fuji Eterna 8563 250D",
    neg=_neg(gamma=0.182, dmin=0.20, dmax=3.02, toe=0.15, shoulder=0.22),
    grain=0.16, halation=0.24, speed_balance=(-0.01, 0.0, 0.03),
)
DEFAULT_PRINT["fuji_8563"] = "fuji_3513di"

_PRINT_NEW = (
    ("ilfobrom_galerie_fb1k", "Ilford Ilfobrom Galerie FB 1K", .82, .06, 2.55, .04),
)
for key, label, slope, base, peak, overlap in _PRINT_NEW:
    PRINT[key] = dict(label=label, prt=_prt(gamma=slope, dmin=base, dmax=peak),
                      print_density=.82,
                      crosstalk=[[1., 0., 0.], [0., 1., 0.], [0., 0., 1.]],
                      monochrome=True)

# Filtered variants keep the original curve and adapt channel speeds.
for source, label in (("vision3_200t", "Vision3 200T"), ("vision3_500t", "Vision3 500T"),
                      ("kodak_5247_1974", "Eastman 47"), ("kodak_5293_1982", "Eastman 93")):
    original = NEGATIVE[source]
    r, g, b = original["speed_balance"]
    NEGATIVE[source + "_85"] = dict(original, label=label + " + 85", speed_balance=(r + .045, g, b - .08))
    DEFAULT_PRINT[source + "_85"] = DEFAULT_PRINT[source]

# Additional reference catalogue stills, appended after existing menus.
for source, key, label, contrast, texture, balance in (
    ("portra800", "portra800_push1", "Kodak Portra 800 Push 1", 1.08, 1.12, (0.03, 0.0, -0.03)),
    ("portra800", "portra800_push2", "Kodak Portra 800 Push 2", 1.16, 1.24, (0.05, 0.0, -0.05)),
    ("portra400", "verita200d", "Kodak Verita 200D", 1.02, 0.86, (0.01, 0.0, -0.02)),
    ("fujicolor200", "fujifilmc200", "Fujifilm C200", 1.0, 0.92, (-0.02, 0.0, 0.02)),
    ("superia400", "fujifilmxtra400", "Fujifilm X-Tra 400", 1.03, 1.05, (0.0, 0.0, 0.03)),
    ("ektachromee6", "kodakektachrome100", "Kodak Ektachrome 100", 1.04, 0.90, (-0.01, 0.0, 0.01)),
    ("purplexr", "violetshift", "Violet Shift (Lomography)", 1.0, 1.0, (-0.03, 0.02, 0.01)),
    ("ektachromee6", "kodakchrome100", "Kodak Kodachrome 100", 1.03, 0.88, (0.0, 0.0, 0.0)),
    ("velvia100", "fujivelvet100", "Fuji Velvet 100", 1.0, 0.94, (-0.01, 0.0, 0.01)),
    ("provia100f", "fujichrome100f", "Fuji Chrome 100F", 1.0, 0.92, (0.01, 0.0, 0.0)),
    ("hp5", "eastmanxx2302", "Eastman XX / Kodak 2302", 1.06, 1.08, (0.0, 0.0, 0.0)),
):
    profile = copy.deepcopy(STILLS[source])
    profile["label"] = label
    profile["grain"] *= texture
    profile["prt"]["gamma"] *= contrast
    if profile.get("monochrome"):
        profile["monochrome"] = True
    else:
        profile["speed_balance"] = balance
    STILLS[key] = profile

# 5294 was reused for Ektachrome. Preserve the reversal key and original
# OFX positions. The 1980s EI 400 negative is a labelled family approximation.
# Log-speed interpolation between our 250T and 500T models is not a curve fit.
import math
APPENDED_NEGATIVES = ("eastman_5294_400t",)
def _eastman_high_speed():
    a, b = NEGATIVE["kodak_5293_1982"], NEGATIVE["kodak_5296"]
    weight = math.log2(400 / 250)
    def blend(x, y):
        return x + weight * (y - x)
    return dict(label="Eastman 5294 400T (1983, modelled)", processing="negative",
                neg={k: blend(v, b["neg"][k]) for k, v in a["neg"].items()},
                speed_balance=tuple(map(blend, a["speed_balance"], b["speed_balance"])),
                **{k: blend(a[k], b[k]) for k in ("mix", "halation", "grain")})


NEGATIVE["eastman_5294_400t"] = _eastman_high_speed()
DEFAULT_PRINT["eastman_5294_400t"] = "kodak_2383"
# Fujifilm Professional Film Data Guide (A11) identifies the materials and
# tonal intent. These relative contrast and grain trims are creative estimates.
# Keep new fixed finishes after the previously appended Eastman menu slot.
APPENDED_STILLS = {
    "pro160s": ("Fujicolor Pro 160S", "pro400h", .94, .66),
    "pro160c": ("Fujicolor Pro 160C", "pro400h", 1.12, .69),
    "pro800z": ("Fujicolor Pro 800Z", "pro400h", 1.04, 1.36),
    "reala100": ("Fujicolor Superia Reala 100", "pro400h", 1.01, .59),
    "astia100f": ("Fujichrome Astia 100F RAP100F", "provia100f", .88, .92),
    "velvia100f": ("Fujichrome Velvia 100F RVP100F", "velvia100", .96, 1.0),
}
for key, (label, base, slope, grain_scale) in APPENDED_STILLS.items():
    profile = copy.deepcopy(STILLS[base])
    profile["label"] = label + " (interpretive)"
    profile["prt"]["gamma"] *= slope
    profile["grain"] *= grain_scale
    STILLS[key] = profile

# QA4 expansion candidates supported by existing fixed-finish modelling.
# Strictly append-only after APPENDED_STILLS so prior OFX/menu indices stay fixed.
# Every entry is an interpretive estimate (no new measured sensitometry).
# tuple: (label, base, print_gamma_scale, grain_scale, overrides_dict)
QA4_APPENDED_STILLS = {
    "kodachrome25": ("Kodak Kodachrome 25", "kodakkrome64", 1.06, 0.72, {"processing": "reversal"}),
    "kodachrome200": ("Kodak Kodachrome 200", "kodakkrome64", 0.94, 1.45, {"processing": "reversal"}),
    "ektachrome64t_7280": ("Kodak Ektachrome 64T 7280", "ektachromee6", 1.02, 0.90, {"processing": "reversal"}),
    "kodak_5285": ("Kodak Ektachrome 100D 5285", "ektachromee6", 1.04, 0.96, {"processing": "reversal"}),
    "plusx7265": ("Kodak Plus-X Reversal 7265", "hp5", 1.08, 0.78, {"processing": "reversal", "monochrome": True}),
    "bw400cn": ("Kodak BW400CN", "xp2400", 0.98, 0.92, {"monochrome": True}),
    "kodak_t400cn": ("Kodak T400CN", "xp2400", 1.02, 0.95, {"monochrome": True}),
    "portra160nc": ("Kodak Portra 160NC", "portra160", 0.92, 0.96, {}),
    "portra160vc": ("Kodak Portra 160VC", "portra160", 1.08, 1.02, {}),
    "portra400nc": ("Kodak Portra 400NC", "portra400", 0.93, 0.97, {}),
    "portra400vc": ("Kodak Portra 400VC", "portra400", 1.08, 1.04, {}),
    "vericolor_iii": ("Kodak Vericolor III VPS", "portra160", 0.95, 1.08, {}),
    "trix320": ("Kodak Tri-X 320", "trix400", 0.93, 0.88, {"monochrome": True}),
    "natura1600": ("Fujicolor Natura 1600", "pro800z", 0.94, 1.38, {}),
    "provia400x": ("Fujichrome Provia 400X RXP", "provia100f", 0.97, 1.38, {"processing": "reversal"}),
    "sensia100": ("Fujichrome Sensia 100", "provia100f", 0.94, 0.96, {"processing": "reversal"}),
    "neopan400": ("Fujifilm Neopan 400 Presto", "hp5", 1.05, 0.94, {"monochrome": True}),
    "neopan1600": ("Fujifilm Neopan 1600 Super Presto", "delta3200", 1.08, 0.96, {"monochrome": True}),
    "fp100c": ("Fujifilm FP-100C", "instaxcolor", 0.95, 0.82, {}),
    "agfa_scala_200x": ("Agfa Scala 200X", "hp5", 1.12, 0.80, {"processing": "reversal", "monochrome": True}),
    "agfa_vista_100": ("Agfa Vista 100", "vista200", 1.03, 0.78, {}),
    "fomapan200": ("Foma Fomapan Creative 200", "fomapan100", 0.96, 1.24, {"monochrome": True}),
}
for key, (label, base, slope, grain_scale, overrides) in QA4_APPENDED_STILLS.items():
    profile = copy.deepcopy(STILLS[base])
    profile["label"] = label + " (interpretive)"
    profile["prt"]["gamma"] *= slope
    profile["grain"] *= grain_scale
    profile.update(overrides)
    STILLS[key] = profile


def film_menu():
    """Append-only OFX selector shared by table generation and preset tools."""
    return ([k for k in NEGATIVE if k not in APPENDED_NEGATIVES]
            + [k for k in STILLS if k not in APPENDED_STILLS and k not in QA4_APPENDED_STILLS]
            + list(APPENDED_NEGATIVES) + list(APPENDED_STILLS) + list(QA4_APPENDED_STILLS))


STOCKS = {k: compose(k, DEFAULT_PRINT[k]) for k in NEGATIVE}
STOCKS.update(STILLS)


def all_stocks():
    """Every still film, plus every negative on every print stock.

    The plugin menu lists this; the CLI accepts the same keys. Pairing is a
    first-class choice because a negative is not a look until it is printed.
    """
    out = {k: STOCKS[k] for k in LEGACY_NEGATIVES}
    out.update(_ORIGINAL_STILLS)
    for neg in LEGACY_NEGATIVES:
        for prt in LEGACY_PRINTS:
            out[f"{neg}@{prt}"] = compose(neg, prt)
    out.update({k: STOCKS[k] for k in _ORIGINAL_NEGATIVES})
    for neg in _ORIGINAL_NEGATIVES:
        for prt in _ORIGINAL_PRINTS:
            out[f"{neg}@{prt}"] = compose(neg, prt)
    out.update({k: v for k,v in STOCKS.items() if k not in APPENDED_NEGATIVES and k not in APPENDED_STILLS and k not in QA4_APPENDED_STILLS})
    for neg in NEGATIVE:
        if neg in APPENDED_NEGATIVES:
            continue
        for prt in PRINT:
            out[f"{neg}@{prt}"] = compose(neg, prt)
    for neg in APPENDED_NEGATIVES:
        out[neg] = STOCKS[neg]
        for prt in PRINT:
            out[f"{neg}@{prt}"] = compose(neg, prt)
    out.update({k: STOCKS[k] for k in APPENDED_STILLS})
    out.update({k: STOCKS[k] for k in QA4_APPENDED_STILLS})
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


PHOTO_PRINTS = {
    "supra_endura", "portrait_endura", "premier_endura", "kodak_edge",
    "ultra_endura", "crystal_archive_ii", "ilfobrom_galerie_fb1k",
}

ARCHIVE_NEGATIVES = set(APPENDED_NEGATIVES) | {
    "kodak_5212", "kodak_5299", "kodak_5230", "kodak_5247_1974_85",
    "kodak_5293_1982_85", "fuji_8563",
} | {
    ("fuji_" if code.startswith("8") else "kodak_") + code
    for code, *_ in _ARCHIVE_NEGATIVES
}


CATEGORY_ORDER = ("Cine", "Reversal", "Photo", "B&W", "Old Cine")


def stock_category(key):
    """Browse by capture stock, or by paper/positive for a print-only key.

    Composed keys (`negative@print`) follow the negative unless either part is
    monochrome, in which case the result is B&W. Unknown keys raise.
    """
    if not isinstance(key, str) or not key:
        raise KeyError(f"unknown stock {key!r}")
    if "@" in key:
        negative, _print_stock = key.split("@", 1)
        profile = get(key)
        if profile.get("monochrome"):
            return "B&W"
        neg = NEGATIVE[_NEG_KEY[_key(negative)]]
        if neg.get("processing") == "reversal":
            return "Reversal"
        if negative in ARCHIVE_NEGATIVES or (
                negative in _ORIGINAL_NEGATIVES and negative not in LEGACY_NEGATIVES):
            return "Old Cine"
        return "Cine"
    if key in STOCKS:
        profile = STOCKS[key]
        if profile.get("monochrome"):
            return "B&W"
        if profile.get("processing") == "reversal":
            return "Reversal"
        if key in STILLS:
            return "Photo"
        if key in ARCHIVE_NEGATIVES or (
                key in _ORIGINAL_NEGATIVES and key not in LEGACY_NEGATIVES):
            return "Old Cine"
        return "Cine"
    if key in PRINT:
        profile = PRINT[key]
        if profile.get("monochrome"):
            return "B&W"
        return "Photo" if key in PHOTO_PRINTS else "Cine"
    raise KeyError(f"unknown stock {key!r}")
