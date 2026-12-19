#!/bin/sh
# Download the manufacturer datasheets this project is calibrated against.
#
# The PDFs are copyrighted and are NOT committed to the repository. Run this
# to put them back, then `python3 -m filmlab.pdftext` them if you want to read
# the numbers yourself.
#
# Verified 2026-11. Sites move; if a URL 404s, search the publication number
# (e.g. "KODAK publication E-4050") and update the line.

set -e
cd "$(dirname "$0")/datasheets"

get() {
    printf '%-34s ' "$1"
    curl -sSL --max-time 90 -A "Mozilla/5.0" -o "$1" "$2"
    if head -c4 "$1" | grep -q '%PDF'; then
        echo "ok ($(wc -c < "$1" | tr -d ' ') bytes)"
    else
        echo "FAILED — not a PDF"
        rm -f "$1"
    fi
}

# --- Kodak still film -------------------------------------------------------
get e4050.pdf \
    "https://kodakprofessional.com/sites/default/files/2025-07/e4050.pdf"
get kodak-portra-160-e4051.pdf \
    "https://kodakprofessional.com/sites/default/files/2025-07/e4051.pdf"
get kodak-ektar-100-e4046.pdf \
    "https://kodakprofessional.com/sites/default/files/2025-07/e4046.pdf"

# --- Kodak motion picture ---------------------------------------------------
get kodak-vision3-50d-5203.pdf \
    "https://www.kodak.com/content/pdfs/motion/KODAK-VISION3-50D-5203-7203-technical-information.pdf"
get kodak-vision3-200t-5213.pdf \
    "https://www.kodak.com/content/pdfs/motion/KODAK-VISION3-200T-5213-7213-technical-information.pdf"
get kodak-vision3-250d-5207.pdf \
    "https://www.kodak.com/content/pdfs/motion/KODAK-VISION3-250D-5207-7207-technical-information.pdf"
get kodak-vision3-500t-5219.pdf \
    "https://www.kodak.com/content/pdfs/motion/KODAK-VISION3-500T-5219-7219-technical-information.pdf"
get kodak-2383-print.pdf \
    "https://www.kodak.com/content/products-brochures/Film/KODAK-VISION-Color-Print-Film-2383-3383-data-sheet.pdf"

# --- Fujifilm ---------------------------------------------------------------
get fuji-pro-400h.pdf \
    "https://asset.fujifilm.com/master/emea/files/2020-10/a6cb96275e4957ddc7b3ca932b7755e5/films_pro-400h_datasheet_01.pdf"

# --- Ilford -----------------------------------------------------------------
# ilfordphoto.com blocks scripted downloads (403). This mirror works and the
# text is outlined, so pdftext returns almost nothing; the curves are vector
# paths and need a path extractor, not a text extractor.
get ilford-hp5-plus.pdf \
    "https://m.media-amazon.com/images/I/618dFLK+cxL.pdf"

echo
echo "Done. Expected sha256 values are listed in ../SOURCES.md."
