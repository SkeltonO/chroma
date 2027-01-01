"""Test interpolation on omitted manufacturer graph points, never independent film evidence."""
import hashlib
import json
from pathlib import Path

import numpy as np

from filmlab import curve, fit, pipeline, stocks
from .characteristic import hd_curve


def evaluate(folder, sheets):
    reports = {}
    for key, metadata in sheets.items():
        training, test = {}, {}
        for channel in fit.CHANNELS:
            source = folder/key/f'sensitometric-{channel}.csv'
            x, y = np.loadtxt(source, delimiter=',').T
            x = (x-metadata['logH_ref'])/np.log10(2)
            withheld = np.arange(len(x)) % 5 == 2
            if not withheld.any() or not np.isfinite([x,y]).all():
                raise ValueError(str(source))
            training[channel] = x[~withheld], y[~withheld]
            test[channel] = x[withheld], y[withheld], hashlib.sha256(source.read_bytes()).hexdigest()
        packed, params, _ = fit.fit_negative({'tone':training})
        original = stocks.get(key)
        candidate = fit.apply_spec(original,packed)
        results = {}
        for i, channel in enumerate(fit.CHANNELS):
            x,y,digest = test[channel]
            def predict(stock):
                return curve.curve(x[:,None]+np.asarray(stock['speed_balance']),
                                   **pipeline.neg_vectors(stock))[:,i]
            before, after = predict(original), predict(candidate)
            oracle = hd_curve(x,**params[channel])
            if not np.isfinite([before,after,oracle]).all() or not np.allclose(after,oracle,rtol=1e-9,atol=1e-9):
                raise ValueError(f'{key}/{channel} packed model disagreement')
            results[channel] = dict(csv_sha256=digest,n=len(x),baseline_rms=float(np.mean((before-y)**2)**.5),
                                    candidate_rms=float(np.mean((after-y)**2)**.5),
                                    bias=float(np.mean(after-y)),max_error=float(np.max(abs(after-y))))
        reports[key] = dict(source=metadata['source'],pdf_sha256=metadata['sha256'],channels=results,
                            applied=False,independent_physical_validation=False)
    return dict(units='negative layer density',split='same graph, zero-based rows 2,7,12,... held out',stocks=reports)


if __name__ == '__main__':
    print(json.dumps(evaluate(Path('build/omega-private'),json.loads(Path('build/omega/sheets.json').read_text())),
                     indent=2,allow_nan=False))
