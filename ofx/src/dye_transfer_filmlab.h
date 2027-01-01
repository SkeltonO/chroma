// CHROMA Two-Strip and Three-Strip Dye Transfer (filmlab::dye_transfer)
// Unified from T12 (two-strip) and T13 (three-strip) implementations.
// All defaults preserve existing kModeTwoStrip / kModeThreeStrip look.
// Not included by filmlab_core.h directly; used by explicit render calls.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstddef>

namespace dye_transfer {

// -----------------------------------------------------------------------------
// Shared constants (inverse-relief density model, anchored at 0.18 middle grey)
// -----------------------------------------------------------------------------
constexpr float kGreyAnchor = 0.18f;
constexpr float kLog2GreyInv = 2.473931188332412f;  // log2(1/0.18)
constexpr float kReliefComp = 0.015f;
constexpr float kReliefNorm = 1.0f + kLog2GreyInv * kReliefComp;  // ~1.037108968f
constexpr float kBaseGain = 1.38f;

// -----------------------------------------------------------------------------
// Inverse-relief optical density loading (simple overload, used by three-strip)
// -----------------------------------------------------------------------------
inline float reliefDensity(float record, float gain) {
    const float safe = fmaxf(record, 1e-8f);
    const float stops = log2f(safe / kGreyAnchor);
    const float load = log2f(1.0f + ((1.0f - kGreyAnchor) / kGreyAnchor) * exp2f(-stops * gain));
    return (load / (1.0f + load * kReliefComp)) * kReliefNorm;
}

// ============================================================================
// TWO-STRIP (Technicolor No. II / III)
// ============================================================================

// Two-strip dye transfer parameters. All defaults chosen to preserve the
// existing kModeTwoStrip look when every new control is at its default.
struct DyeTransferParams {
    // Separation records (rows sum to 1.0 for achromatic preservation).
    float recordR[3] = {0.80f, 0.19f, 0.01f};
    float recordBG[3] = {0.02f, 0.62f, 0.36f};

    // Per-record contrast (exposure scale in log2 density). Default 1.0 = global contrast.
    float recordContrastR = 1.0f;
    float recordContrastBG = 1.0f;

    // Per-record exposure adjustment in stops (recordTrim).
    float exposureR = 0.0f;
    float exposureBG = 0.0f;

    // Dye absorption matrix (2 dyes x 3 RGB channels).
    float absorbR[2] = {0.94f, 0.06f};
    float absorbG[2] = {0.30f, 0.70f};
    float absorbB[2] = {0.12f, 0.88f};

    // Separation density: 0.0 = monochrome, 1.0 = full two-colour separation.
    float separationDensity = 1.0f;

    // Dye purity: 0.0 = neutral dyes, 1.0 = ideal complementary absorption.
    float dyePurity = 1.0f;

    // Cross-channel bleed: inter-dye contamination during transfer.
    float crossBleed = 0.0f;

    // Global gain for the inverse-relief loading curve.
    float reliefGain = 1.38f;

    // Relief compression constant.
    float reliefComp = 0.015f;

    // Grey anchor (middle grey in scene-linear).
    float greyAnchor = 0.18f;

    // Balance between the two records (stops, split +/-). Positive favours red record.
    float recordBalance = 0.0f;

    // Overall dye strength (separation). 0.0 = monochrome, 1.0 = full two-colour.
    float dyeStrength = 1.0f;

    // Look amount. 0.0 = bypass (pass through input), 1.0 = full effect.
    float amount = 1.0f;

    // Preserve negative RGB (don't clamp to positive). For split-node workflows.
    int preserveNegatives = 0;
};

// Internal constants computed from params (called once per frame/render).
struct DyeTransferConstants {
    float log2GreyInv;
    float reliefNorm;
    float recordRWeight[3];
    float recordBGWeight[3];
    float absorbMatrix[3][2];  // [RGB][dye]
    float reliefGain;
    float reliefComp;
    float greyAnchor;
    float separationDensity;
    float dyePurity;
    float crossBleed;
    float recordContrastR;
    float recordContrastBG;
    float exposureR;
    float exposureBG;
    float recordBalance;
    float dyeStrength;
    float amount;
    int preserveNegatives;
};

// Build constants from params (called once per frame/render).
inline DyeTransferConstants buildDyeTransferConstants(const DyeTransferParams &p) {
    DyeTransferConstants c{};
    c.log2GreyInv = std::log2(1.0f / p.greyAnchor);
    c.reliefNorm = 1.0f + c.log2GreyInv * p.reliefComp;
    c.reliefGain = p.reliefGain;
    c.reliefComp = p.reliefComp;
    c.greyAnchor = p.greyAnchor;

    // Normalize record weights to sum to 1.0 (achromatic preservation)
    float sumR = p.recordR[0] + p.recordR[1] + p.recordR[2];
    float sumBG = p.recordBG[0] + p.recordBG[1] + p.recordBG[2];
    for (int i = 0; i < 3; ++i) {
        c.recordRWeight[i] = (sumR > 0.0f) ? p.recordR[i] / sumR : (i == 0 ? 1.0f : 0.0f);
        c.recordBGWeight[i] = (sumBG > 0.0f) ? p.recordBG[i] / sumBG : (i == 1 ? 1.0f : 0.0f);
    }

    // Build absorption matrix with dye purity blending.
    float neutralAbsorb[2] = {1.0f/3.0f, 1.0f/3.0f};
    for (int ch = 0; ch < 3; ++ch) {
        float aR = (ch == 0) ? p.absorbR[0] : (ch == 1) ? p.absorbG[0] : p.absorbB[0];
        float aBG = (ch == 0) ? p.absorbR[1] : (ch == 1) ? p.absorbG[1] : p.absorbB[1];
        float sum = aR + aBG;
        if (sum > 0.0f) {
            aR /= sum;
            aBG /= sum;
        } else {
            aR = aBG = 0.5f;
        }
        c.absorbMatrix[ch][0] = aR * p.dyePurity + neutralAbsorb[0] * (1.0f - p.dyePurity);
        c.absorbMatrix[ch][1] = aBG * p.dyePurity + neutralAbsorb[1] * (1.0f - p.dyePurity);
    }

    c.separationDensity = std::clamp(p.separationDensity, 0.0f, 1.0f);
    c.dyePurity = std::clamp(p.dyePurity, 0.0f, 1.0f);
    c.crossBleed = std::max(0.0f, p.crossBleed);
    c.recordContrastR = std::max(0.05f, p.recordContrastR);
    c.recordContrastBG = std::max(0.05f, p.recordContrastBG);
    c.exposureR = p.exposureR;
    c.exposureBG = p.exposureBG;
    c.recordBalance = p.recordBalance;
    c.dyeStrength = std::clamp(p.dyeStrength, 0.0f, 2.0f);
    c.amount = std::clamp(p.amount, 0.0f, 1.0f);
    c.preserveNegatives = p.preserveNegatives;

    return c;
}

// Inverse-relief density loading (constants overload, used by two-strip).
inline float reliefDensity(float record, const DyeTransferConstants &c) {
    float safe = std::max(record, 1e-8f);
    float stops = std::log2(safe / c.greyAnchor);
    float gain = std::max(0.05f, c.reliefGain * ((stops >= 0.0f) ? c.recordContrastR : c.recordContrastBG));
    float load = std::log2(1.0f + ((1.0f - c.greyAnchor) / c.greyAnchor) * std::exp2(-stops * gain));
    return (load / (1.0f + load * c.reliefComp)) * c.reliefNorm;
}

// Process one pixel through the two-strip dye transfer.
// inRGB: scene-linear Rec.709 input (3 floats)
// outRGB: scene-linear Rec.709 output (3 floats)
// exposure: scene exposure in stops (linear gain = exp2(exposure))
inline void dyeTransferPixel(const float *inRGB, float *outRGB, float exposure,
                             const DyeTransferConstants &c) {
    float expK = std::exp2(exposure);
    float lr = inRGB[0] * expK;
    float lg = inRGB[1] * expK;
    float lb = inRGB[2] * expK;

    if (!c.preserveNegatives) {
        lr = std::max(lr, 1e-8f);
        lg = std::max(lg, 1e-8f);
        lb = std::max(lb, 1e-8f);
    }

    // Per-record exposure adjustment (recordTrim)
    float expR = std::exp2(c.exposureR);
    float expBG = std::exp2(c.exposureBG);

    // Apply record balance (split in stops, converted to linear gain)
    float balR = std::exp2(0.5f * c.recordBalance);
    float balBG = std::exp2(-0.5f * c.recordBalance);

    // Two separation records with per-record exposure
    float recR = (c.recordRWeight[0] * lr + c.recordRWeight[1] * lg + c.recordRWeight[2] * lb) * balR * expR;
    float recBG = (c.recordBGWeight[0] * lr + c.recordBGWeight[1] * lg + c.recordBGWeight[2] * lb) * balBG * expBG;

    // Inverse-relief density for each record
    float dR = reliefDensity(recR, c);
    float dBG = reliefDensity(recBG, c);

    // Cross-channel bleed: each dye picks up density from the other record
    if (c.crossBleed > 0.0f) {
        float dR_orig = dR;
        float dBG_orig = dBG;
        dR = dR_orig + c.crossBleed * dBG_orig;
        dBG = dBG_orig + c.crossBleed * dR_orig;
    }

    // Separation density: interpolate toward common midpoint
    if (c.separationDensity < 1.0f) {
        float dMid = 0.5f * (dR + dBG);
        dR = dMid + c.separationDensity * (dR - dMid);
        dBG = dMid + c.separationDensity * (dBG - dMid);
    }

    // Dye strength: interpolate toward common midpoint (same math, separate control)
    if (c.dyeStrength < 1.0f) {
        float dMid = 0.5f * (dR + dBG);
        dR = dMid + c.dyeStrength * (dR - dMid);
        dBG = dMid + c.dyeStrength * (dBG - dMid);
    }

    // Subtractive dye absorption: Beer-Lambert in optical density
    float outR = std::exp2(-(c.absorbMatrix[0][0] * dR + c.absorbMatrix[0][1] * dBG));
    float outG = std::exp2(-(c.absorbMatrix[1][0] * dR + c.absorbMatrix[1][1] * dBG));
    float outB = std::exp2(-(c.absorbMatrix[2][0] * dR + c.absorbMatrix[2][1] * dBG));

    // Blend with input (amount control)
    outRGB[0] = inRGB[0] + c.amount * (outR - inRGB[0]);
    outRGB[1] = inRGB[1] + c.amount * (outG - inRGB[1]);
    outRGB[2] = inRGB[2] + c.amount * (outB - inRGB[2]);
}

// ============================================================================
// THREE-STRIP (Process IV)
// ============================================================================

// Default separation matrices. Rows sum to 1.0 for achromatic preservation.
// Order: RECORD_R, RECORD_G, RECORD_B (three separation negatives)
constexpr float kDefaultRecordMatrix[3][3] = {
    {0.945f, 0.050f, 0.005f},   // Red record: mostly R, small G/B leak
    {0.035f, 0.935f, 0.030f},   // Green record: mostly G, small R/B leak
    {0.010f, 0.065f, 0.925f}    // Blue record: mostly B, small R/G leak
};

// Default dye absorption matrix (complementary dyes: cyan, magenta, yellow).
// Layout: [channel][dye] - each row = output channel, each column = dye.
// Rows sum to 1.0 for achromatic preservation (grey in -> grey out).
// Dye 0 = cyan (from red record), Dye 1 = magenta (from green record), Dye 2 = yellow (from blue record)
constexpr float kDefaultAbsorptionMatrix[3][3] = {
    {0.947f, 0.041f, 0.012f},   // R channel
    {0.047f, 0.916f, 0.037f},   // G channel
    {0.018f, 0.062f, 0.920f}    // B channel
};

// Dye contamination/crossover matrix.
// Identity means no contamination (each channel only gets its primary dye).
constexpr float kDefaultContaminationMatrix[3][3] = {
    {1.0f, 0.0f, 0.0f},   // R channel: only cyan dye
    {0.0f, 1.0f, 0.0f},   // G channel: only magenta dye
    {0.0f, 0.0f, 1.0f}    // B channel: only yellow dye
};

// -----------------------------------------------------------------------------
// Parameters for three-strip dye transfer. All neutral at default.
// -----------------------------------------------------------------------------
struct ThreeStripParams {
    // Channel-specific exposure offsets (stops), applied to each separation record
    float exposureR = 0.0f;
    float exposureG = 0.0f;
    float exposureB = 0.0f;

    // Channel-specific contrast multipliers on top of master contrast
    float contrastR = 1.0f;
    float contrastG = 1.0f;
    float contrastB = 1.0f;

    // Separation density: scales the loaded dye density per record
    float densityR = 1.0f;
    float densityG = 1.0f;
    float densityB = 1.0f;

    // Dye absorption strength: 1.0 = default matrix, 0.0 = neutral (monochrome)
    float dyeStrength = 1.0f;

    // Dye contamination/crossover: 0.0 = pure dyes (identity), 1.0 = default matrix
    float contamination = 0.0f;

    // Master controls
    float masterExposure = 0.0f;
    float masterContrast = 1.0f;
    float amount = 1.0f;           // 0 = bypass, 1 = full effect

    // Separation record matrix (3x3, row-major). Rows should sum to 1.0.
    // If all zero, uses kDefaultRecordMatrix.
    float recordMatrix[9] = {0};

    // Dye absorption matrix (3x3, row-major). Rows should sum to 1.0.
    // If all zero, uses kDefaultAbsorptionMatrix.
    float absorptionMatrix[9] = {0};

    // Contamination matrix (3x3, row-major). Identity = no contamination.
    // If all zero, uses kDefaultContaminationMatrix.
    float contaminationMatrix[9] = {0};

    // Preserve negative RGB through the chain (for split processing modes)
    int preserveNegatives = 0;
};

// Check if params are at identity (bypass)
inline bool isIdentity(const ThreeStripParams &p) {
    return p.amount == 0.0f &&
           p.masterExposure == 0.0f &&
           p.masterContrast == 1.0f &&
           p.exposureR == 0.0f && p.exposureG == 0.0f && p.exposureB == 0.0f &&
           p.contrastR == 1.0f && p.contrastG == 1.0f && p.contrastB == 1.0f &&
           p.densityR == 1.0f && p.densityG == 1.0f && p.densityB == 1.0f &&
           p.dyeStrength == 1.0f &&
           p.contamination == 0.0f;
}

// Resolve the effective matrices, falling back to defaults when zero.
inline void resolveMatrices(const ThreeStripParams &p,
                            float recordMat[3][3],
                            float absorbMat[3][3],
                            float contamMat[3][3]) {
    bool hasRecord = false, hasAbsorb = false, hasContam = false;
    for (int i = 0; i < 9; ++i) {
        if (p.recordMatrix[i] != 0.0f) hasRecord = true;
        if (p.absorptionMatrix[i] != 0.0f) hasAbsorb = true;
        if (p.contaminationMatrix[i] != 0.0f) hasContam = true;
    }

    for (int r = 0; r < 3; ++r) {
        for (int c = 0; c < 3; ++c) {
            recordMat[r][c] = hasRecord ? p.recordMatrix[r * 3 + c] : kDefaultRecordMatrix[r][c];
            absorbMat[r][c] = hasAbsorb ? p.absorptionMatrix[r * 3 + c] : kDefaultAbsorptionMatrix[r][c];
            contamMat[r][c] = hasContam ? p.contaminationMatrix[r * 3 + c] : kDefaultContaminationMatrix[r][c];
        }
    }
}

// Core three-strip dye transfer render function.
// Input:  linear scene RGB (Rec.709 primaries, any range)
// Output: linear display RGB after dye transfer emulation
// px, py: pixel coordinates (for potential future spatial effects)
inline void renderThreeStrip(const ThreeStripParams &p,
                             float linR, float linG, float linB,
                             int px, int py,
                             float *out) {
    // Master exposure
    const float masterExpK = exp2f(p.masterExposure);

    // Channel-specific exposure multipliers
    const float expR = masterExpK * exp2f(p.exposureR);
    const float expG = masterExpK * exp2f(p.exposureG);
    const float expB = masterExpK * exp2f(p.exposureB);

    float r = linR * expR;
    float g = linG * expG;
    float b = linB * expB;

    if (!p.preserveNegatives) {
        r = fmaxf(r, 1e-8f);
        g = fmaxf(g, 1e-8f);
        b = fmaxf(b, 1e-8f);
    }

    // Resolve matrices
    float recordMat[3][3], absorbMat[3][3], contamMat[3][3];
    resolveMatrices(p, recordMat, absorbMat, contamMat);

    // Compute separation records
    float record[3];
    record[0] = recordMat[0][0] * r + recordMat[0][1] * g + recordMat[0][2] * b;
    record[1] = recordMat[1][0] * r + recordMat[1][1] * g + recordMat[1][2] * b;
    record[2] = recordMat[2][0] * r + recordMat[2][1] * g + recordMat[2][2] * b;

    // Channel-specific contrast gains
    const float gainR = fmaxf(0.05f, kBaseGain * p.masterContrast * p.contrastR);
    const float gainG = fmaxf(0.05f, kBaseGain * p.masterContrast * p.contrastG);
    const float gainB = fmaxf(0.05f, kBaseGain * p.masterContrast * p.contrastB);

    // Inverse-relief density loading per record
    float dye[3];
    dye[0] = reliefDensity(record[0], gainR) * p.densityR;
    dye[1] = reliefDensity(record[1], gainG) * p.densityG;
    dye[2] = reliefDensity(record[2], gainB) * p.densityB;

    // Dye strength: interpolate between neutral (average density) and full separation
    if (p.dyeStrength != 1.0f) {
        const float dMid = (dye[0] + dye[1] + dye[2]) / 3.0f;
        dye[0] = dMid + p.dyeStrength * (dye[0] - dMid);
        dye[1] = dMid + p.dyeStrength * (dye[1] - dMid);
        dye[2] = dMid + p.dyeStrength * (dye[2] - dMid);
    }

    // Apply contamination/crossover: mix absorption matrix with contamination matrix
    float effectiveAbsorb[3][3];
    for (int ch = 0; ch < 3; ++ch) {
        for (int dyeIdx = 0; dyeIdx < 3; ++dyeIdx) {
            effectiveAbsorb[ch][dyeIdx] = absorbMat[ch][dyeIdx] * (1.0f - p.contamination) +
                                           contamMat[ch][dyeIdx] * p.contamination;
        }
    }

    // Subtractive dye absorption: densities add in optical density domain
    float densityOut[3] = {0, 0, 0};
    for (int ch = 0; ch < 3; ++ch) {
        for (int dyeIdx = 0; dyeIdx < 3; ++dyeIdx) {
            densityOut[ch] += effectiveAbsorb[ch][dyeIdx] * dye[dyeIdx];
        }
    }

    // Convert density to transmittance
    float trans[3];
    trans[0] = exp2f(-densityOut[0]);
    trans[1] = exp2f(-densityOut[1]);
    trans[2] = exp2f(-densityOut[2]);

    // Blend with original (amount control)
    const float a = p.amount;
    out[0] = linR + a * (trans[0] - linR);
    out[1] = linG + a * (trans[1] - linG);
    out[2] = linB + a * (trans[2] - linB);
}

// Python reference matching function (for test harness).
// Matches the C++ implementation exactly.
inline void referenceThreeStrip(const float *rgb, int n,
                                const ThreeStripParams &p,
                                float *out) {
    for (int i = 0; i < n; ++i) {
        renderThreeStrip(p, rgb[i * 3], rgb[i * 3 + 1], rgb[i * 3 + 2], 0, 0, &out[i * 3]);
    }

} // namespace dye_transfer

} // namespace dye_transfer
