"""Fit sensitometric strips without changing any production stock."""
import hashlib
from pathlib import Path

import numpy as np

from .characteristic import hd_curve

NAMES = ("speed", "gamma", "dmin", "dmax", "toe", "shoulder")


def fit_strip(path):
    """CSV columns stops,density,holdout. One row per exposure, 1 marks held-out data."""
    from scipy.optimize import least_squares
    raw = Path(path).read_bytes()
    if raw.splitlines()[:1] != [b"stops,density,holdout"]:
        raise ValueError("expected stops,density,holdout")
    data = np.loadtxt(raw.splitlines()[1:], delimiter=",", ndmin=2)
    if data.shape[1] != 3 or not np.isfinite(data).all():
        raise ValueError("expected three finite columns")
    x, y, split = data.T
    if not np.isin(split, [0,1]).all() or np.any(y < 0) or len(np.unique(x)) != len(x):
        raise ValueError("need unique exposures, nonnegative density and binary holdout")
    train = split == 0
    if train.sum() < 12 or (~train).sum() < 3:
        raise ValueError("need 12 training and 3 held-out exposures")

    def residual(params, mask):
        return hd_curve(x[mask], **dict(zip(NAMES, params))) - y[mask]

    fit = least_squares(residual, [-2,.3,.1,2,.1,.1], args=(train,), loss="soft_l1",
                        f_scale=.01, bounds=([-16,.001,0,1,.0001,.0001], [16,3,.99,6,1,1]))
    if not fit.success:
        raise RuntimeError(fit.message)
    singular = np.linalg.svd(fit.jac, compute_uv=False)
    return dict(schema=1, source_sha256=hashlib.sha256(raw).hexdigest(),
                candidate=dict(zip(NAMES, fit.x.tolist())), applied=False,
                train_rms=float(np.sqrt(np.mean(residual(fit.x, train)**2))),
                holdout_rms=float(np.sqrt(np.mean(residual(fit.x, ~train)**2))),
                train_count=int(train.sum()), holdout_count=int((~train).sum()),
                singular_values=singular.tolist(), rank=int(np.linalg.matrix_rank(fit.jac)),
                active_bounds=fit.active_mask.tolist())


def fit_observations(path):
    """Private RGB negative wedge pair. Raw JSON is never copied to production."""
    import json
    from filmlab import fit
    from .registry import reconcile
    from .acquire import SNAPSHOT
    required = json.loads((SNAPSHOT / "evidence_schema.json").read_text())["required"]
    raw = Path(path).read_bytes()
    records = json.loads(raw)
    if len(records) != 2 or {r.get("split") for r in records} != {"train", "validation"}:
        raise ValueError("need one training and one independent validation strip")
    a, b = sorted(records, key=lambda r: r["split"])
    for r in records:
        if any(not r.get(k) for k in required) or not r.get("split_group"):
            raise ValueError("missing evidence or split group")
        if (r["stage"] != "negative" or r["measurement_type"] != "density_log_exposure"
                or r["units"] != "stops,D" or r.get("review_status") != "verified"
                or r["rights"]["status"] != "authorized" or not r["rights"].get("permission_reference")
                or r["uncertainty"]["status"] != "quantified" or not r["uncertainty"].get("method")
                or not 0 < float(r["uncertainty"]["sigma"]) < np.inf):
            raise ValueError("need reviewed, authorized negative measurements with uncertainty")
        if not isinstance(r["source_lineage"], list) or not all(r["source_lineage"]):
            raise ValueError("missing upstream source identifiers")
        values = json.dumps(r["values"], sort_keys=True, separators=(",", ":"), allow_nan=False)
        if hashlib.sha256(values.encode()).hexdigest() != r["payload_sha256"]:
            raise ValueError("values digest mismatch")
    for k in ("stock_id", "emulsion_revision"):
        if not a.get(k) or a[k] != b.get(k):
            raise ValueError("stock or revision mismatch")
    known = {r["key"] for r in reconcile()["stocks"] if r["stage"] == "negative" and r["live"]
             and r["identity"] and r["identity"][1] == "camera negative"}
    if a["stock_id"] not in known:
        raise ValueError("unsupported or unresolved negative identity")
    if set(a["source_lineage"]) & set(b["source_lineage"]) or any(
            a[k] == b[k] for k in ("source_id", "source_url", "payload_sha256", "split_group", "observation_id")):
        raise ValueError("non-independent measurements")
    for k in ("gauge","processing","exposure_reference","densitometry_status","illuminant_spd_id"):
        if not a["conditions"].get(k) or a["conditions"][k] != b["conditions"].get(k):
            raise ValueError("incompatible measurement condition " + k)
    for k in ("batch", "roll", "lab", "instrument"):
        if not all(r["conditions"].get(k) for r in records) or a["conditions"][k] == b["conditions"][k]:
            raise ValueError("incomplete or shared " + k)

    def strip(r):
        v = r["values"]
        x = np.asarray(v["stops"], float)
        if x.ndim != 1 or len(x) < 12 or not np.isfinite(x).all() or not np.all(np.diff(x)>0):
            raise ValueError("invalid exposure wedge")
        channels = {}
        for ch in fit.CHANNELS:
            d = np.asarray(v[ch], float)
            if d.shape != x.shape or not np.all(np.isfinite(d) & (d >= 0)) or d[-1] <= d[0]:
                raise ValueError("invalid negative density")
            channels[ch] = (x, d)
        return {"tone": channels}

    training, validation = strip(a), strip(b)
    packed, params, errors = fit.fit_negative(training)
    from filmlab import stocks
    baseline = stocks.get(a["stock_id"])
    comparison = compare_negative(validation, baseline, packed, params,
                                  float(b["uncertainty"]["sigma"]))
    provenance = [{key: r[key] for key in ("observation_id", "source_id", "source_version",
                   "source_lineage", "split", "split_group", "payload_sha256")} for r in (a, b)]
    # Metadata is supplied by the caller. Even a verified flag cannot authenticate a strip.
    origins = [r.get("evidence_origin", "unspecified") for r in (a, b)]
    return dict(schema=2, stock=a["stock_id"], revision=a["emulsion_revision"],
                input_sha256=hashlib.sha256(raw).hexdigest(), provenance=provenance,
                declared_origins=origins, independent_physical_evidence_verified=False,
                candidate=packed, train_rms=errors, validation_rms=comparison["candidate_rms"],
                comparison=comparison, applied=False, release_approved=False)


def compare_negative(validation, baseline, packed, params, sigma):
    """Compare absolute layer densities before dye coupling, never fitted print RGB."""
    from filmlab import curve, fit, pipeline

    def render(stock, stops):
        exposure = stops[:, None] + np.asarray(stock["speed_balance"])
        return curve.curve(exposure, **pipeline.neg_vectors(stock))

    x = validation["tone"]["red"][0]
    measured = np.column_stack([validation["tone"][c][1] for c in fit.CHANNELS])
    original = render(baseline, x)
    candidate = render(fit.apply_spec(baseline, packed), x)
    oracle = np.column_stack([hd_curve(x, **params[c]) for c in fit.CHANNELS])
    if not np.isfinite([original, candidate, oracle]).all():
        raise ValueError("non-finite density prediction")
    if not np.allclose(candidate, oracle, atol=1e-9, rtol=1e-9):
        raise ValueError("packed negative disagrees with independent H&D implementation")

    def channels(values):
        return dict(zip(fit.CHANNELS, values.tolist()))

    def rms(values):
        return np.sqrt(np.mean(values**2, axis=0))

    residual = candidate - measured
    before, after = rms(original - measured), rms(residual)
    return dict(stage="negative_layer_density", units="D", count=len(x),
                baseline_rms=channels(before), candidate_rms=channels(after),
                bias=channels(residual.mean(axis=0)), peak_abs=channels(np.max(abs(residual), axis=0)),
                rms_in_sigma=channels(after / sigma), improved_all_channels=bool(np.all(after < before)),
                oracle_max_abs=float(np.max(abs(candidate - oracle))))
