"""Private, reproducible vector-graph extraction. No stock writes or distribution."""
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np

from filmlab import fit, specdig
from .acquire import ROOT
from .characteristic import hd_curve


def extract(folder):
    receipts = {r["source_id"]:r for r in map(json.loads,(ROOT/"receipts.jsonl").read_text().splitlines())
                if r.get("sha256")}
    folder.mkdir(exist_ok=True,parents=True)
    reports = {}
    for key, source in (("portra400","E4050"),("portra160","E4051"),("ektar100","E4046"),("portra800","E4040")):
        receipt = receipts[source]
        pdf = folder/(source+".pdf")
        if not pdf.exists():
            data = subprocess.check_output(["curl","-fsSL","--proto","=https","--max-time","40",receipt["url"]])
            if hashlib.sha256(data).hexdigest() != receipt["sha256"]:
                raise ValueError("edition changed: "+source)
            pdf.write_bytes(data)
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != receipt["sha256"]:
            raise ValueError("unrecognized sheet: "+source)
        graph = specdig.read_curves(pdf)
        dest = folder/key
        dest.mkdir(exist_ok=True)
        tone = {}
        for channel, points in graph["curves"].items():
            logh,density = np.asarray(points).T
            np.savetxt(dest/("sensitometric-"+channel+".csv"),points,delimiter=",",header="logH,density")
            tone[channel] = ((logh-graph["logh_ref"])/np.log10(2),density)
        packed,params,errors = fit.fit_negative({"tone":tone})
        audit = {}
        for name,(x,y) in tone.items():
            delta = hd_curve(x,**params[name])-y
            audit[name] = dict(n=len(x),rms=float(np.sqrt(np.mean(delta**2))),
                               max_abs=float(np.max(np.abs(delta))))
        reports[key] = dict(source=source,sha256=receipt["sha256"],logH_ref=graph["logh_ref"],
                            frame=graph["frame"][:4],training=audit,holdout=None,
                            review="pending independent digitization and physical measurements",applied=False)
        (dest/"candidate.json").write_text(json.dumps(dict(parameters=packed,report=reports[key]),
                                                     indent=2,allow_nan=False))
    return reports


if __name__ == "__main__":
    print(json.dumps(extract(Path("build/omega-private")),indent=2,allow_nan=False))
