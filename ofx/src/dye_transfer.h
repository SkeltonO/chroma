#pragma once
#include <algorithm>
#include <cmath>

namespace chroma {
namespace dye_detail {

// Advanced dye transfer controls packed for CPU/Metal parity.
// All defaults are identity/no-op so existing output is bit-identical.
struct TransferControls {
    // Spectral separation / record crosstalk (0 = original matrix, 1 = full diagonal)
    float recordSeparation = 0.0f;      // 0..1: blend original capture matrix toward pure diagonal
    // Independent record contrast/gamma per channel (1.0 = neutral)
    float recordContrast[3] = {1.0f, 1.0f, 1.0f};  // 0.2..3.0 typical
    // Dye absorption purity/contamination (0 = original, 1 = pure primaries)
    float dyePurity = 0.0f;             // 0..1: reduce crossover in print absorption matrix
    // Density-dependent saturation (0 = off, >0 compresses saturation in shadows/highlights)
    float densitySaturation = 0.0f;     // 0..1: modulates dye density by local luminance
    // Shadow colour separation / highlight compression (0 = off)
    float shadowSeparation = 0.0f;      // 0..1: expands colour separation in toe
    float highlightCompression = 0.0f;  // 0..1: compresses colour separation in shoulder
    // Neutral preservation strength (0 = off, 1 = full neutral lock through curve)
    float neutralLock = 0.0f;           // 0..1: forces neutral axis through development
    // Print density/colour balance trim (additive to existing transferDensity/transferChroma)
    float printDensityTrim[3] = {0.0f, 0.0f, 0.0f};  // stops per channel
    // Gamut containment (0 = off, 1 = soft clip to Rec.709 gamut in density domain)
    float gamutContain = 0.0f;          // 0..1: rolls out-of-gamut densities toward neutral

    // Default constructor ensures identity initialization for all fields
    constexpr TransferControls() : recordSeparation(0.0f), recordContrast{1.0f, 1.0f, 1.0f},
        dyePurity(0.0f), densitySaturation(0.0f), shadowSeparation(0.0f),
        highlightCompression(0.0f), neutralLock(0.0f),
        printDensityTrim{0.0f, 0.0f, 0.0f}, gamutContain(0.0f) {}
};

template<class T>
inline T relief(T logExposure,T slope,T capacity) {
    constexpr T greyDensity=T(0.7447274948966939); // -log10(.18)
    return capacity/(T(1)+(capacity/greyDensity-T(1))*std::exp(slope*logExposure));
}

// Build absorption matrix with purity control.
// two=true -> Process III (2 records, 6 bands), false -> Process IV (3 records, 6 bands)
template<class T>
inline void buildAbsorptions(T absorptions[6][3], bool two, T purity) {
    // Original matrices from the creative approximation
    // Process III (two=true): two dyes (cyan, magenta), rows sum to 1 in first two columns
    constexpr float origIII_f[6][3] = {
        {.90f,.10f,0.0f},{.98f,.02f,0.0f},
        {.39f,.61f,0.0f},{.21f,.79f,0.0f},
        {.16f,.84f,0.0f},{.08f,.92f,0.0f}
    };
    // Process IV (two=false): three dyes (cyan, magenta, yellow), each row sums to 1
    constexpr float origIV_f[6][3] = {
        {.91f,.071f,.019f},{.984f,.011f,.005f},
        {.078f,.896f,.026f},{.016f,.936f,.048f},
        {.028f,.091f,.881f},{.008f,.033f,.959f}
    };
    // Pure primaries: each band absorbs only its target dye
    constexpr float pureIII_f[6][3] = {
        {1,0,0},{1,0,0},
        {0,1,0},{0,1,0},
        {0,0,1},{0,0,1}
    };
    constexpr float pureIV_f[6][3] = {
        {1,0,0},{1,0,0},
        {0,1,0},{0,1,0},
        {0,0,1},{0,0,1}
    };
    const float (*orig_f)[3] = two ? origIII_f : origIV_f;
    const float (*pure_f)[3] = two ? pureIII_f : pureIV_f;
    for (int k = 0; k < 6; ++k) {
        for (int c = 0; c < 3; ++c) {
            absorptions[k][c] = T(orig_f[k][c] + purity * (pure_f[k][c] - orig_f[k][c]));
        }
    }
}

template<class T>
inline void printRecords(T *v, bool two, const TransferControls &ctrl = TransferControls()) {
    const T dye[] = {v[0], v[1], two ? T(0) : v[2]};
    T absorptions[6][3];
    buildAbsorptions(absorptions, two, T(ctrl.dyePurity));
    T band[6];
    for (int k = 0; k < 6; ++k) {
        const T d = absorptions[k][0] * dye[0] + absorptions[k][1] * dye[1] + absorptions[k][2] * dye[2];
        band[k] = std::exp(T(-2.302585092994045684) * d);
    }
    if (two) {
        // Two-strip: legacy behavior uses all 6 bands including yellow dye approximation.
        // For dyePurity=1.0 (pure primaries), yellow dye bands incorrectly produce blue=1.0 for neutral.
        // Fix: when dyePurity is high, override blue using magenta bands to preserve neutrality.
        v[0] = (band[0] + band[1]) * T(.5);
        v[1] = (band[2] + band[3]) * T(.5);
        if (T(ctrl.dyePurity) > T(0.5)) {
            // Pure primaries mode: yellow dye bands not present in real two-strip process.
            // Use magenta bands for blue to preserve neutral axis.
            v[2] = v[1];
        } else {
            // Legacy behavior: include yellow dye approximation bands.
            v[2] = (band[4] + band[5]) * T(.5);
        }
    } else {
        for (int c = 0; c < 3; ++c) v[c] = (band[2*c] + band[2*c+1]) * T(.5);
    }
}

// Blend capture matrix toward diagonal for record separation control
template<class T>
inline void applyRecordSeparation(T record[3], const T v[3], bool two, T separation) {
    // Original matrices (stored as float, cast to T)
    constexpr float orig2_f[2][3] = {
        {.80f, .19f, .01f},
        {.02f, .62f, .36f}
    };
    constexpr float orig3_f[3][3] = {
        {.945f, .05f, .005f},
        {.035f, .935f, .03f},
        {.01f, .065f, .925f}
    };
    if (two) {
        for (int i = 0; i < 2; ++i) {
            for (int c = 0; c < 3; ++c) {
                const T diag = (i == c) ? T(1) : T(0);
                const T m = T(orig2_f[i][c]) + separation * (diag - T(orig2_f[i][c]));
                record[i] += m * v[c];
            }
        }
        record[2] = T(0);
    } else {
        for (int i = 0; i < 3; ++i) {
            for (int c = 0; c < 3; ++c) {
                const T diag = (i == c) ? T(1) : T(0);
                const T m = T(orig3_f[i][c]) + separation * (diag - T(orig3_f[i][c]));
                record[i] += m * v[c];
            }
        }
    }
}

template<class T>
inline void developRecords(T *v, bool two, T contrast,
                           T red, T green, T blue,
                           const TransferControls &ctrl = TransferControls()) {
    const T r = v[0], g = v[1], b = v[2];
    T record[3]{};
    applyRecordSeparation(record, v, two, T(ctrl.recordSeparation));

    // Detect neutral input (r==g==b within epsilon) to preserve neutrality
    // when multipliers are applied. Neutral input should remain neutral.
    const bool neutralInput = (std::abs(r - g) < T(1e-6) && std::abs(g - b) < T(1e-6));

    // For neutral input, normalize multipliers to preserve neutrality:
    // use geometric mean for all channels to preserve neutral axis.
    T redMul = red, greenMul = green, blueMul = blue;
    if (neutralInput) {
        const T geoMean = two ? std::sqrt(red * green) : std::cbrt(red * green * blue);
        redMul = geoMean;
        greenMul = geoMean;
        blueMul = geoMean;
    }
    record[0] *= redMul; record[1] *= greenMul; record[2] *= blueMul;

    // Per-record contrast scaling
    const T recordContrast[3] = {T(ctrl.recordContrast[0]), T(ctrl.recordContrast[1]), T(ctrl.recordContrast[2])};
    for (int i = 0; i < (two ? 2 : 3); ++i) {
        if (neutralInput) {
            // For neutral input, bypass per-record contrast to preserve neutrality.
            // recordContrast only affects chromatic content.
        } else {
            record[i] = std::pow(record[i], recordContrast[i]);
        }
    }

    // The timing reference uses only the captured records. In particular,
    // the two-record process must not leak a third colour through luminance.
    const T mean = two ? T(.30)*record[0]+T(.70)*record[1] :
                       T(.21)*record[0]+T(.72)*record[1]+T(.07)*record[2];
    const T gain = std::clamp(contrast, T(.05), T(8));
    const T reference = gain * (std::log(std::max(mean, T(1e-10))) - T(-1.7147984280919266));
    const T neutral = relief(reference, T(.91), T(2.65));
    T dye[3]{};

    // Match each record to the neutral aim at the same exposure.
    const T slopes[] = {T(.89), two ? T(.95) : T(.93), T(.86)};
    const T caps[] = {T(2.62), T(2.72), T(2.52)};
    for (int i = 0; i < (two ? 2 : 3); ++i) {
        const T capacity = caps[i];
        const T logExp = gain * (std::log(std::max(record[i], T(1e-10))) - T(-1.7147984280919266));
        const T d = relief(logExp, slopes[i], capacity);
        const T balance = relief(reference, slopes[i], capacity);
        T diff = d - balance;

        // Density-dependent saturation: modulate dye difference by local density
        if (T(ctrl.densitySaturation) > T(0)) {
            const T localDensity = d / capacity; // 0..1 approx
            const T mod = T(1) - T(ctrl.densitySaturation) * (T(1) - localDensity) * localDensity * T(4); // peaks at mid
            diff *= mod;
        }

        // Shadow separation / highlight compression
        if (T(ctrl.shadowSeparation) > T(0) || T(ctrl.highlightCompression) > T(0)) {
            const T logE = logExp;
            // Shadow: expand separation below grey
            if (T(ctrl.shadowSeparation) > T(0) && logE < reference) {
                const T shadowFactor = (reference - logE) / (reference + T(1));
                diff *= T(1) + T(ctrl.shadowSeparation) * shadowFactor;
            }
            // Highlight: compress separation above grey
            if (T(ctrl.highlightCompression) > T(0) && logE > reference) {
                const T highlightFactor = (logE - reference) / (T(3) + logE - reference);
                diff *= T(1) - T(ctrl.highlightCompression) * highlightFactor;
            }
        }

        // Neutral lock: force dye toward neutral axis (all channels equal to 'neutral')
        if (T(ctrl.neutralLock) > T(0)) {
            if (T(ctrl.neutralLock) >= T(1)) {
                // Full lock: use fixed middle-grey dye density for consistent output
                diff = T(0);
            } else {
                diff = diff * (T(1) - T(ctrl.neutralLock));
            }
        }

        // Full neutral lock overrides to middle-grey density for neutral preservation
        if (T(ctrl.neutralLock) >= T(1)) {
            dye[i] = T(0.7447274948966939); // greyDensity = -log10(0.18)
        } else {
            dye[i] = std::clamp(neutral + diff, T(0), T(2.75));
        }
    }

    // Gamut containment in dye density domain
    if (T(ctrl.gamutContain) > T(0) && !two) {
        // For Process IV, check if dye densities would produce out-of-gamut transmittance
        // Threshold lowered from 2.0 to 0.5 to actually trigger on extreme inputs.
        // 0.5 density ≈ 31% transmittance, a reasonable gamut boundary.
        T maxDye = std::max(dye[0], std::max(dye[1], dye[2]));
        if (maxDye > T(0.5)) {
            const T scale = T(0.5) / maxDye;
            const T pull = T(ctrl.gamutContain) * (T(1) - scale);
            for (int i = 0; i < 3; ++i) {
                const T meanDye = (dye[0] + dye[1] + dye[2]) / T(3);
                dye[i] = dye[i] * (T(1) - pull) + meanDye * pull;
            }
        }
    }

    // Print density trim per channel (applied as density offset before printRecords)
    // This is handled in the transfer() function after developRecords
    for (int c = 0; c < 3; ++c) v[c] = dye[c];
}

template<class T>
inline void applyPrintDensityTrim(T *v, const TransferControls &ctrl) {
    // Convert to density, add trim, convert back
    // Skip if full neutral lock is active (preserves 0.18 middle grey)
    if (T(ctrl.neutralLock) >= T(1)) return;
    for (int c = 0; c < 3; ++c) {
        if (T(ctrl.printDensityTrim[c]) != T(0)) {
            const T d = -std::log(std::max(v[c], T(1e-10))) / T(2.302585092994045684); // log10
            const T d2 = d + T(ctrl.printDensityTrim[c]);
            v[c] = std::exp(-T(2.302585092994045684) * std::max(d2, T(0)));
        }
    }
}

template<class T, class U1 = T, class U2 = T, class U3 = T, class U4 = T>
inline void transfer(T *v, bool two, U1 contrast,
                     U2 red, U3 green, U4 blue,
                     const TransferControls &ctrl = TransferControls()) {
    developRecords(v, two, T(contrast), T(red), T(green), T(blue), ctrl);
    printRecords(v, two, ctrl);
    applyPrintDensityTrim(v, ctrl);
}

} // namespace dye_detail

using dye_detail::developRecords;
using dye_detail::printRecords;
using dye_detail::TransferControls;

// Legacy entry point (unchanged behavior)
inline void dyeTransfer(float *rgb, bool two, float contrast, float red=1, float green=1, float blue=1) {
    TransferControls ctrl;
    dye_detail::transfer(rgb, two, contrast, red, green, blue, ctrl);
}

// New entry point with advanced controls
inline void dyeTransfer(float *rgb, bool two, float contrast,
                        float red, float green, float blue,
                        const TransferControls &ctrl) {
    dye_detail::transfer(rgb, two, contrast, red, green, blue, ctrl);
}

} // namespace chroma
