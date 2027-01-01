"""Fetch public references for inspection. Persist receipts only, never source payloads."""
import csv
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1] / "research"
SNAPSHOT = ROOT / "2026-12-26"
EXTRA = {
    "E4040": "https://www.kodakprofessional.com/sites/default/files/wysiwyg/pro/resources/e4040_portra_800.pdf",
    "E4000": "https://kodakprofessional.com/sites/default/files/wysiwyg/pro/resources/e4000_ektachrome_100.pdf",
    "HP200": "https://www.harmanphoto.co.uk/amfile/file/download/file/1963/product/2157/",
    "K5222": "https://www.kodak.com/en/motion/product/camera-films/eastman-double-x-black-white-5222-7222/",
    "K2302": "https://www.kodak.com/content/products-brochures/Film/KODAK-Black-and-White-Print-Film-2302-3302-technical-data.pdf",
    "F400H": "https://asset.fujifilm.com/master/emea/files/2020-10/a6cb96275e4957ddc7b3ca932b7755e5/films_pro-400h_datasheet_01.pdf",
    "E4050": "https://kodakprofessional.com/sites/default/files/2025-07/e4050.pdf",
    "E4051": "https://kodakprofessional.com/sites/default/files/2025-07/e4051.pdf",
    "E4046": "https://kodakprofessional.com/sites/default/files/2025-07/e4046.pdf",
    "K5203": "https://www.kodak.com/content/pdfs/motion/KODAK-VISION3-50D-5203-7203-technical-information.pdf",
    "K5213": "https://www.kodak.com/content/pdfs/motion/KODAK-VISION3-200T-5213-7213-technical-information.pdf",
    "K5207": "https://www.kodak.com/content/pdfs/motion/KODAK-VISION3-250D-5207-7207-technical-information.pdf",
    "K5219": "https://www.kodak.com/content/pdfs/motion/KODAK-VISION3-500T-5219-7219-technical-information.pdf",

    "K7266": "https://www.kodak.com/content/products-brochures/Film/TRI-X-7266-Technical-Data-EN.pdf",
    "K5294": "https://www.kodak.com/content/products-brochures/motion-picture/KODAK-EKTACHROME-100D-5294-7294-technical-information.pdf",
    "F8552": "https://www.cinematography.net/Files/F-250.pdf",
}


def acquire():
    receipts = ROOT / "receipts.jsonl"
    seen = set()
    if receipts.exists():
        for row in receipts.read_text().splitlines():
            record = json.loads(row)
            if record.get("sha256"):
                seen.add(record["url"])
    with (SNAPSHOT / "source_registry.csv").open() as stream:
        urls = {r["source_id"]: r["url"] for r in csv.DictReader(stream)}
    for key, url in {**EXTRA, **{k: urls[k] for k in ("K01","K08","K10","K12","K13","K09","K03","K05","K14","K15","C01",
                                                    "K02","K04","K06","K11","A05","A11","F01","F02","I03","D01")}}.items():
        if url in seen:
            continue
        row = dict(source_id=key, url=url, fetched=datetime.now(timezone.utc).isoformat(),
                   method="GET", rights="citation only, redistribution unreviewed")
        try:
            with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
                path = Path(tmp) / "response"
                result = subprocess.run(["curl", "--silent", "--show-error", "--location",
                    "--proto", "=https", "--max-time", "25", "--max-filesize", "25000000",
                    "--output", str(path), "--write-out", "%{http_code}\n%{url_effective}\n%{content_type}",
                    url], capture_output=True, text=True)
                status, final, mime = result.stdout.split("\n", 2)
                row.update(status=int(status), final_url=final, content_type=mime, version=None)
                if result.returncode or status != "200":
                    raise ValueError(result.stderr.strip() or "HTTP "+status)
                data = path.read_bytes()
                if not data or (url.endswith(".pdf") and not data.startswith(b"%PDF")):
                    raise ValueError("unexpected payload")
                row.update(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
        except (OSError, ValueError) as exc:
            row["error"] = str(exc)
        with receipts.open("a") as stream:
            print(json.dumps(row, sort_keys=True), file=stream)
        time.sleep(1)


def check_leads():
    """Check outstanding public P0 links without downloading their assets."""
    receipts = ROOT / "receipts.jsonl"
    checked = {r["source_id"] for r in map(json.loads, receipts.read_text().splitlines())
               if r.get("sha256") or (r["method"] == "HEAD" and r["status"] == 200)}
    with (SNAPSHOT / "stock_registry.csv").open() as stream:
        leads = {k for r in csv.DictReader(stream) if r["priority"] == "P0"
                 for k in r["evidence_source_ids"].split(";")}
    with (SNAPSHOT / "source_registry.csv").open() as stream:
        sources = list(csv.DictReader(stream))
    for item in sources:
        key = item["source_id"]
        if key not in leads or key in checked:
            continue
        url = item["url"]
        result = subprocess.run(["curl","--proto","=https","-sSIL","--max-time","12",
                                 "-o","/dev/null","-w","%{http_code}",url],
                                capture_output=True,text=True)
        row = dict(source_id=key, url=url, method="HEAD", status=int(result.stdout or 0),
                   fetched=datetime.now(timezone.utc).isoformat(), rights=item["rights_and_handling"])
        if result.returncode or row["status"] != 200:
            row["error"] = result.stderr.strip() or "HTTP "+result.stdout
        with receipts.open("a") as stream:
            print(json.dumps(row, sort_keys=True), file=stream)
        time.sleep(1)


if __name__ == "__main__":
    acquire()
    check_leads()
