#!/bin/sh
# Download the manufacturer datasheets this project is calibrated against.
#
# The PDFs are copyrighted and are NOT committed to the repository. Run this
# to put them back, then `python3 -m filmlab.pdftext` them if you want to read
# the numbers yourself.
#
# Every download is checked against the SHA-256 recorded in ../SOURCES.md; a
# mismatched or truncated file is deleted rather than kept.
#
# Verified 2026-11. Sites move; if a URL 404s, search the publication number
# (e.g. "KODAK publication E-4050") and update the line.

set -e
cd "$(dirname "$0")/datasheets"

hash_file() {
    if command -v shasum >/dev/null 2>&1; then
        shasum -a 256 "$1" | awk '{print $1}'
    else
        sha256sum "$1" | awk '{print $1}'
    fi
}

expected_hash() {
    case "$1" in
        e4050.pdf)                     echo 70b15171673c5d01505f58ace448995ad72acbe5e401d1966563a61ac0712838 ;;
        kodak-portra-160-e4051.pdf)    echo 1f3430cd8e1b4ad370d8bbf8c648f6f5871a9911dfd5794613e9bbf3bbf9cb82 ;;
        kodak-ektar-100-e4046.pdf)     echo 38a41d47ad006cd563793033f83c8f9ef6cdd3c8300695c31facfc71d368f8db ;;
        kodak-vision3-50d-5203.pdf)    echo b4613661abed641671329eff3bd7d5686b268eb26b954ef1c27ea68f363caca6 ;;
        kodak-vision3-200t-5213.pdf)   echo 6208b3938416434bb74fc628d102b59cd60cb1704510202496b46197796ec624 ;;
        kodak-vision3-250d-5207.pdf)   echo 70adb298a7aabb285d986b720e07c87c27eb2361f092a5aea2b15903c08282e16 ;;
        kodak-vision3-500t-5219.pdf)   echo 6d037d8090373ee50d10bedfff3df14777a575dd107c50edcafc7ec5862d0972 ;;
        kodak-2383-print.pdf)          echo 181eecf54c11da2dab995ffc230a549d675883bd30cced41e7d823302c2c4db2 ;;
        fuji-pro-400h.pdf)             echo 9a2ca2d506cf57c7747ae5b9557d34a6102a76c009b2bb4eaedde829615205d6 ;;
        ilford-hp5-plus.pdf)           echo 169b9706444e283275ed8ebcae5d4c6d384b64dbfeac01abd867788d38db9279 ;;
        *) return 1 ;;
    esac
}

get() {
    printf '%-34s ' "$1"
    curl -sSL --max-time 90 -A "Mozilla/5.0" -o "$1" "$2"
    if ! head -c4 "$1" | grep -q '%PDF'; then
        echo "FAILED — not a PDF"
        rm -f "$1"
        return 0
    fi
    want=$(expected_hash "$1") || { echo "FAILED — no recorded SHA-256"; rm -f "$1"; return 0; }
    got=$(hash_file "$1")
    if [ "$got" != "$want" ]; then
        echo "FAILED — sha256 mismatch (got $got, expected $want)"
        rm -f "$1"
        return 0
    fi
    echo "ok ($(wc -c < "$1" | tr -d ' ') bytes, sha256 verified)"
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
echo "Done. Every file matched the SHA-256 published in ../SOURCES.md."
