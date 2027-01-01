// Signed cube root: cbrt(x) = sign(x) * pow(|x|, 1/3)
inline float chromaCbrt(float x) {
    return copysign(pow(fabs(x), 1.0 / 3.0), x);
}

// -----------------------------------------------------------------------------
// Canonical dye transfer helpers from dye_transfer_filmlab.h
// Two-Strip, Three-Strip, and inverse-relief density model
// -----------------------------------------------------------------------------

// Inverse-relief density loading (simple overload, used by three-strip)
inline float reliefDensity(float record, float gain) {
    const float safe = fmaxf(record, 1e-8f);
    const float stops = log2f(safe / 0.18f);
    const float load = log2f(1.0f + ((1.0f - 0.18f) / 0.18f) * exp2f(-stops * gain));
    return (load / (1.0f + load * 0.015f)) * (1.0f + 2.473931188332412f * 0.015f);
}

// Two-Strip Dye Transfer Parameters
struct DyeTransferParams {
    float recordR[3];
    float recordBG[3];
    float recordContrastR;
    float recordContrastBG;
    float absorbR[2];
    float absorbG[2];
    float absorbB[2];
    float separationDensity;
    float dyePurity;
    float crossBleed;
    float reliefGain;
    float reliefComp;
    float greyAnchor;
    float recordBalance;
    float dyeStrength;
    float amount;
    int preserveNegatives;
};

// Internal constants computed from params (called once per frame/render)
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
    float recordBalance;
    float dyeStrength;
    float amount;
    int preserveNegatives;
};

// Build constants from params (called once per frame/render)
inline DyeTransferConstants buildDyeTransferConstants(thread DyeTransferParams *p) {
    DyeTransferConstants c;
    c.log2GreyInv = log2f(1.0f / p->greyAnchor);
    c.reliefNorm = 1.0f + c.log2GreyInv * p->reliefComp;
    c.reliefGain = p->reliefGain;
    c.reliefComp = p->reliefComp;
    c.greyAnchor = p->greyAnchor;

    // Normalize record weights to sum to 1.0 (achromatic preservation)
    float sumR = p->recordR[0] + p->recordR[1] + p->recordR[2];
    float sumBG = p->recordBG[0] + p->recordBG[1] + p->recordBG[2];
    for (int i = 0; i < 3; ++i) {
        c.recordRWeight[i] = (sumR > 0.0f) ? p->recordR[i] / sumR : (i == 0 ? 1.0f : 0.0f);
        c.recordBGWeight[i] = (sumBG > 0.0f) ? p->recordBG[i] / sumBG : (i == 1 ? 1.0f : 0.0f);
    }

    // Build absorption matrix with dye purity blending.
    const float neutralAbsorb[2] = {1.0f/3.0f, 1.0f/3.0f};
    for (int ch = 0; ch < 3; ++ch) {
        float aR = (ch == 0) ? p->absorbR[0] : (ch == 1) ? p->absorbG[0] : p->absorbB[0];
        float aBG = (ch == 0) ? p->absorbR[1] : (ch == 1) ? p->absorbG[1] : p->absorbB[1];
        float sum = aR + aBG;
        if (sum > 0.0f) {
            aR /= sum;
            aBG /= sum;
        } else {
            aR = aBG = 0.5f;
        }
        c.absorbMatrix[ch][0] = aR * p->dyePurity + (1.0f/3.0f) * (1.0f - p->dyePurity);
        c.absorbMatrix[ch][1] = aBG * p->dyePurity + (1.0f/3.0f) * (1.0f - p->dyePurity);
    }

    c.separationDensity = clamp(p->separationDensity, 0.0f, 1.0f);
    c.dyePurity = clamp(p->dyePurity, 0.0f, 1.0f);
    c.crossBleed = fmaxf(0.0f, p->crossBleed);
    c.recordContrastR = fmaxf(0.05f, p->recordContrastR);
    c.recordContrastBG = fmaxf(0.05f, p->recordContrastBG);
    c.recordBalance = p->recordBalance;
    c.dyeStrength = clamp(p->dyeStrength, 0.0f, 2.0f);
    c.amount = clamp(p->amount, 0.0f, 1.0f);
    c.preserveNegatives = p->preserveNegatives;

    return c;
}

// Inverse-relief density loading (constants overload, used by two-strip)
inline float reliefDensity(float record, thread DyeTransferConstants *c) {
    float safe = fmaxf(record, 1e-8f);
    float stops = log2f(safe / c->greyAnchor);
    float gain = fmaxf(0.05f, c->reliefGain * ((stops >= 0.0f) ? c->recordContrastR : c->recordContrastBG));
    float load = log2f(1.0f + ((1.0f - c->greyAnchor) / c->greyAnchor) * exp2f(-stops * gain));
    return (load / (1.0f + load * c->reliefComp)) * c->reliefNorm;
}

// Process one pixel through the two-strip dye transfer.
inline void dyeTransferPixel(thread float *inRGB, thread float *outRGB, float exposure,
                             thread DyeTransferConstants *c) {
    float expK = exp2f(exposure);
    float lr = inRGB[0] * expK;
    float lg = inRGB[1] * expK;
    float lb = inRGB[2] * expK;

    if (!c->preserveNegatives) {
        lr = fmaxf(lr, 1e-8f);
        lg = fmaxf(lg, 1e-8f);
        lb = fmaxf(lb, 1e-8f);
    }

    // Apply record balance (split in stops, converted to linear gain)
    float balR = exp2f(0.5f * c->recordBalance);
    float balBG = exp2f(-0.5f * c->recordBalance);

    // Two separation records
    float recR = (c->recordRWeight[0] * lr + c->recordRWeight[1] * lg + c->recordRWeight[2] * lb) * balR;
    float recBG = (c->recordBGWeight[0] * lr + c->recordBGWeight[1] * lg + c->recordBGWeight[2] * lb) * balBG;

    // Inverse-relief density for each record
    float dR = reliefDensity(recR, c);
    float dBG = reliefDensity(recBG, c);

    // Cross-channel bleed: each dye picks up density from the other record
    if (c->crossBleed > 0.0f) {
        float dR_orig = dR;
        float dBG_orig = dBG;
        dR = dR_orig + c->crossBleed * dBG_orig;
        dBG = dBG_orig + c->crossBleed * dR_orig;
    }

    // Separation density: interpolate toward common midpoint
    if (c->separationDensity < 1.0f) {
        float dMid = 0.5f * (dR + dBG);
        dR = dMid + c->separationDensity * (dR - dMid);
        dBG = dMid + c->separationDensity * (dBG - dMid);
    }

    // Dye strength: interpolate toward common midpoint (same math, separate control)
    if (c->dyeStrength < 1.0f) {
        float dMid = 0.5f * (dR + dBG);
        dR = dMid + c->dyeStrength * (dR - dMid);
        dBG = dMid + c->dyeStrength * (dBG - dMid);
    }

    // Subtractive dye absorption: Beer-Lambert in optical density
    float outR = exp2f(-(c->absorbMatrix[0][0] * dR + c->absorbMatrix[0][1] * dBG));
    float outG = exp2f(-(c->absorbMatrix[1][0] * dR + c->absorbMatrix[1][1] * dBG));
    float outB = exp2f(-(c->absorbMatrix[2][0] * dR + c->absorbMatrix[2][1] * dBG));

    // Blend with input (amount control)
    outRGB[0] = inRGB[0] + c->amount * (outR - inRGB[0]);
    outRGB[1] = inRGB[1] + c->amount * (outG - inRGB[1]);
    outRGB[2] = inRGB[2] + c->amount * (outB - inRGB[2]);
}

// ============================================================================
// THREE-STRIP (Process IV)
// ============================================================================

// Default separation matrices. Rows sum to 1.0 for achromatic preservation.
constant float kDefaultRecordMatrix[3][3] = {
    {0.945f, 0.050f, 0.005f},   // Red record: mostly R, small G/B leak
    {0.035f, 0.935f, 0.030f},   // Green record: mostly G, small R/B leak
    {0.010f, 0.065f, 0.925f}    // Blue record: mostly B, small R/G leak
};

// Default dye absorption matrix (complementary dyes: cyan, magenta, yellow).
constant float kDefaultAbsorptionMatrix[3][3] = {
    {0.947f, 0.041f, 0.012f},   // R channel
    {0.047f, 0.916f, 0.037f},   // G channel
    {0.018f, 0.062f, 0.920f}    // B channel
};

// Dye contamination/crossover matrix.
constant float kDefaultContaminationMatrix[3][3] = {
    {1.0f, 0.0f, 0.0f},   // R channel: only cyan dye
    {0.0f, 1.0f, 0.0f},   // G channel: only magenta dye
    {0.0f, 0.0f, 1.0f}    // B channel: only yellow dye
};

// Three-Strip Parameters
struct ThreeStripParams {
    float exposureR;
    float exposureG;
    float exposureB;
    float contrastR;
    float contrastG;
    float contrastB;
    float densityR;
    float densityG;
    float densityB;
    float dyeStrength;
    float contamination;
    float masterExposure;
    float masterContrast;
    float amount;
    int preserveNegatives;
    float recordMatrix[9];
    float absorptionMatrix[9];
    float contaminationMatrix[9];
};

// Resolve the effective matrices, falling back to defaults when zero.
inline void resolveMatrices(thread ThreeStripParams *p,
                            thread float recordMat[3][3],
                            thread float absorbMat[3][3],
                            thread float contamMat[3][3]) {
    bool hasRecord = false, hasAbsorb = false, hasContam = false;
    for (int i = 0; i < 9; ++i) {
        if (p->recordMatrix[i] != 0.0f) hasRecord = true;
        if (p->absorptionMatrix[i] != 0.0f) hasAbsorb = true;
        if (p->contaminationMatrix[i] != 0.0f) hasContam = true;
    }

    for (int r = 0; r < 3; ++r) {
        for (int c = 0; c < 3; ++c) {
            recordMat[r][c] = hasRecord ? p->recordMatrix[r * 3 + c] : 
                ((r==0&&c==0)?0.945f:(r==0&&c==1)?0.050f:(r==0&&c==2)?0.005f:
                 (r==1&&c==0)?0.035f:(r==1&&c==1)?0.935f:(r==1&&c==2)?0.030f:
                 (r==2&&c==0)?0.010f:(r==2&&c==1)?0.065f:0.925f);
            absorbMat[r][c] = hasAbsorb ? p->absorptionMatrix[r * 3 + c] : 
                ((r==0&&c==0)?0.947f:(r==0&&c==1)?0.041f:(r==0&&c==2)?0.012f:
                 (r==1&&c==0)?0.047f:(r==1&&c==1)?0.916f:(r==1&&c==2)?0.037f:
                 (r==2&&c==0)?0.018f:(r==2&&c==1)?0.062f:0.920f);
            contamMat[r][c] = hasContam ? p->contaminationMatrix[r * 3 + c] : 
                ((r==c)?1.0f:0.0f);
        }
    }
}

// Inverse-relief density loading (simple overload, used by three-strip)
inline float reliefDensity(float record, float gain) {
    const float safe = fmaxf(record, 1e-8f);
    const float stops = log2f(safe / 0.18f);
    const float load = log2f(1.0f + ((1.0f - 0.18f) / 0.18f) * exp2f(-stops * gain));
    return (load / (1.0f + load * 0.015f)) * (1.0f + 2.473931188332412f * 0.015f);
}

// Core three-strip dye transfer render function.
inline void renderThreeStrip(thread ThreeStripParams *tp, float linR, float linG, float linB,
                             int px, int py, thread float *out) {
    // Master exposure
    const float masterExpK = exp2f(tp->masterExposure);

    // Channel-specific exposure multipliers
    const float expR = masterExpK * exp2f(tp->exposureR);
    const float expG = masterExpK * exp2f(tp->exposureG);
    const float expB = masterExpK * exp2f(tp->exposureB);

    float r = linR * expR;
    float g = linG * expG;
    float b = linB * expB;

    if (!tp->preserveNegatives) {
        r = fmaxf(r, 1e-8f);
        g = fmaxf(g, 1e-8f);
        b = fmaxf(b, 1e-8f);
    }

    // Resolve matrices
    float recordMat[3][3], absorbMat[3][3], contamMat[3][3];
    resolveMatrices(tp, recordMat, absorbMat, contamMat);

    // Compute separation records
    float record[3];
    record[0] = recordMat[0][0] * r + recordMat[0][1] * g + recordMat[0][2] * b;
    record[1] = recordMat[1][0] * r + recordMat[1][1] * g + recordMat[1][2] * b;
    record[2] = recordMat[2][0] * r + recordMat[2][1] * g + recordMat[2][2] * b;

    // Channel-specific contrast gains
    const float gainR = fmaxf(0.05f, 1.38f * tp->masterContrast * tp->contrastR);
    const float gainG = fmaxf(0.05f, 1.38f * tp->masterContrast * tp->contrastG);
    const float gainB = fmaxf(0.05f, 1.38f * tp->masterContrast * tp->contrastB);

    // Inverse-relief density loading per record
    float dye[3];
    dye[0] = reliefDensity(record[0], gainR) * tp->densityR;
    dye[1] = reliefDensity(record[1], gainG) * tp->densityG;
    dye[2] = reliefDensity(record[2], gainB) * tp->densityB;

    // Dye strength: interpolate between neutral (average density) and full separation
    if (tp->dyeStrength != 1.0f) {
        const float dMid = (dye[0] + dye[1] + dye[2]) / 3.0f;
        dye[0] = dMid + tp->dyeStrength * (dye[0] - dMid);
        dye[1] = dMid + tp->dyeStrength * (dye[1] - dMid);
        dye[2] = dMid + tp->dyeStrength * (dye[2] - dMid);
    }

    // Apply contamination/crossover: mix absorption matrix with contamination matrix
    float effectiveAbsorb[3][3];
    for (int ch = 0; ch < 3; ++ch) {
        for (int dyeIdx = 0; dyeIdx < 3; ++dyeIdx) {
            effectiveAbsorb[ch][dyeIdx] = absorbMat[ch][dyeIdx] * (1.0f - tp->contamination) +
                                           contamMat[ch][dyeIdx] * tp->contamination;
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
    const float a = tp->amount;
    out[0] = linR + a * (trans[0] - linR);
    out[1] = linG + a * (trans[1] - linG);
    out[2] = linB + a * (trans[2] - linB);
}

// DyeIII/DyeIV transfer using dye_transfer.h helpers
struct TransferControls {
    float recordSeparation;
    float recordContrast[3];
    float dyePurity;
    float densitySaturation;
    float shadowSeparation;
    float highlightCompression;
    float neutralLock;
    float printDensityTrim[3];
    float gamutContain;
};

// Relief function
inline float relief(float logExposure, float slope, float capacity) {
    const float greyDensity = 0.7447274948966939f;
    return capacity / (1.0f + (capacity / greyDensity - 1.0f) * exp(slope * logExposure));
}

// Build absorption matrix with purity control.
inline void buildAbsorptions(thread float absorptions[6][3], bool two, float purity) {
    const float origIII_f[6][3] = {
        {.90f,.10f,0.0f},{.98f,.02f,0.0f},
        {.39f,.61f,0.0f},{.21f,.79f,0.0f},
        {.16f,.84f,0.0f},{.08f,.92f,0.0f}
    };
    const float origIV_f[6][3] = {
        {.91f,.071f,.019f},{.984f,.011f,.005f},
        {.078f,.896f,.026f},{.016f,.936f,.048f},
        {.028f,.091f,.881f},{.008f,.033f,.959f}
    };
    const float pureIII_f[6][3] = {
        {1,0,0},{1,0,0},
        {0,1,0},{0,1,0},
        {0,0,1},{0,0,1}
    };
    const float pureIV_f[6][3] = {
        {1,0,0},{1,0,0},
        {0,1,0},{0,1,0},
        {0,0,1},{0,0,1}
    };
    thread const float (*orig_f)[3] = two ? origIII_f : origIV_f;
    thread const float (*pure_f)[3] = two ? pureIII_f : pureIV_f;
    for (int k = 0; k < 6; ++k) {
        for (int c = 0; c < 3; ++c) {
            absorptions[k][c] = orig_f[k][c] + purity * (pure_f[k][c] - orig_f[k][c]);
        }
    }
}

// Apply record separation
inline void applyRecordSeparation(thread float record[3], thread const float v[3], bool two, float separation) {
    const float orig2_f[2][3] = {{.80f, .19f, .01f}, {.02f, .62f, .36f}};
    const float orig3_f[3][3] = {{.945f, .05f, .005f}, {.035f, .935f, .03f}, {.01f, .065f, .925f}};
    if (two) {
        for (int i = 0; i < 2; ++i) {
            for (int c = 0; c < 3; ++c) {
                const float diag = (i == c) ? 1.0f : 0.0f;
                const float m = orig2_f[i][c] + separation * (diag - orig2_f[i][c]);
                record[i] += m * v[c];
            }
        }
        record[2] = 0.0f;
    } else {
        for (int i = 0; i < 3; ++i) {
            for (int c = 0; c < 3; ++c) {
                const float diag = (i == c) ? 1.0f : 0.0f;
                const float m = orig3_f[i][c] + separation * (diag - orig3_f[i][c]);
                record[i] += m * v[c];
            }
        }
    }
}

// Print records
inline void printRecords(thread float *v, bool two, thread const TransferControls &ctrl) {
    const float dye[] = {v[0], v[1], two ? 0.0f : v[2]};
    float absorptions[6][3];
    buildAbsorptions(absorptions, two, ctrl.dyePurity);
    float band[6];
    for (int k = 0; k < 6; ++k) {
        const float d = absorptions[k][0] * dye[0] + absorptions[k][1] * dye[1] + absorptions[k][2] * dye[2];
        band[k] = exp(-2.302585092994045684f * d);
    }
    if (two) {
        v[0] = (band[0] + band[1]) * 0.5f;
        v[1] = (band[2] + band[3]) * 0.5f;
        if (ctrl.dyePurity > 0.5f) {
            v[2] = v[1];
        } else {
            v[2] = (band[4] + band[5]) * 0.5f;
        }
    } else {
        for (int c = 0; c < 3; ++c) v[c] = (band[2*c] + band[2*c+1]) * 0.5f;
    }
}

// Develop records
inline void developRecords(thread float *v, bool two, float contrast,
                           float red, float green, float blue,
                           thread const TransferControls &ctrl) {
    const float r = v[0], g = v[1], b = v[2];
    float record[3] = {0, 0, 0};
    applyRecordSeparation(record, v, two, ctrl.recordSeparation);

    const bool neutralInput = (fabs(r - g) < 1e-6f && fabs(g - b) < 1e-6f);

    float redMul = red, greenMul = green, blueMul = blue;
    if (neutralInput) {
        const float geoMean = chromaCbrt(red * green * blue);
        redMul = geoMean; greenMul = geoMean; blueMul = geoMean;
    }
    record[0] *= redMul; record[1] *= greenMul; record[2] *= blueMul;

    const float recordContrast[3] = {ctrl.recordContrast[0], ctrl.recordContrast[1], ctrl.recordContrast[2]};
    for (int i = 0; i < (two ? 2 : 3); ++i) {
        if (!neutralInput) {
            record[i] = pow(record[i], recordContrast[i]);
        }
    }

    const float mean = two ? 0.30f*record[0]+0.70f*record[1] : 0.21f*record[0]+0.72f*record[1]+0.07f*record[2];
    const float gain = clamp(contrast, 0.05f, 8.0f);
    const float reference = gain * (log(max(mean, 1e-10f)) + 1.7147984280919266f);
    const float neutral = relief(reference, 0.91f, 2.65f);
    float dye[3] = {0, 0, 0};

    const float slopes[3] = {0.89f, two ? 0.95f : 0.93f, 0.86f};
    const float caps[3] = {2.62f, 2.72f, 2.52f};
    for (int i = 0; i < (two ? 2 : 3); ++i) {
        const float capacity = caps[i];
        const float logExp = gain * (log(max(record[i], 1e-10f)) + 1.7147984280919266f);
        const float d = relief(logExp, slopes[i], capacity);
        const float balance = relief(reference, slopes[i], capacity);
        float diff = d - balance;

        if (ctrl.densitySaturation > 0.0f) {
            const float localDensity = d / capacity;
            const float mod = 1.0f - ctrl.densitySaturation * (1.0f - localDensity) * localDensity * 4.0f;
            diff *= mod;
        }

        if (ctrl.shadowSeparation > 0.0f || ctrl.highlightCompression > 0.0f) {
            const float logE = logExp;
            if (ctrl.shadowSeparation > 0.0f && logE < reference) {
                const float shadowFactor = (reference - logE) / (reference + 1.0f);
                diff *= 1.0f + ctrl.shadowSeparation * shadowFactor;
            }
            if (ctrl.highlightCompression > 0.0f && logE > reference) {
                const float highlightFactor = (logE - reference) / (3.0f + logE - reference);
                diff *= 1.0f - ctrl.highlightCompression * highlightFactor;
            }
        }

        if (ctrl.neutralLock > 0.0f) {
            if (ctrl.neutralLock >= 1.0f) diff = 0.0f;
            else diff *= (1.0f - ctrl.neutralLock);
        }

        if (ctrl.neutralLock >= 1.0f) dye[i] = 0.7447274948966939f;
        else dye[i] = clamp(neutral + diff, 0.0f, 2.75f);
    }

    if (ctrl.gamutContain > 0.0f && !two) {
        float maxDye = max(dye[0], max(dye[1], dye[2]));
        if (maxDye > 0.5f) {
            const float scale = 0.5f / maxDye;
            const float pull = ctrl.gamutContain * (1.0f - scale);
            for (int i = 0; i < 3; ++i) {
                const float meanDye = (dye[0] + dye[1] + dye[2]) / 3.0f;
                dye[i] = dye[i] * (1.0f - pull) + meanDye * pull;
            }
        }
    }

    for (int c = 0; c < 3; ++c) v[c] = dye[c];
}

// Apply print density trim
inline void applyPrintDensityTrim(thread float *v, thread const TransferControls &ctrl) {
    if (ctrl.neutralLock >= 1.0f) return;
    for (int c = 0; c < 3; ++c) {
        if (ctrl.printDensityTrim[c] != 0.0f) {
            const float d = -log(max(v[c], 1e-10f)) / 2.302585092994045684f;
            const float d2 = d + ctrl.printDensityTrim[c];
            v[c] = exp(-2.302585092994045684f * max(d2, 0.0f));
        }
    }
}

// dyeTransfer (from chroma namespace, 7-param version)
inline void dyeTransfer(thread float *v, bool two, float contrast,
                        float red, float green, float blue,
                        thread const TransferControls &ctrl) {
    developRecords(v, two, contrast, red, green, blue, ctrl);
    printRecords(v, two, ctrl);
    applyPrintDensityTrim(v, ctrl);
}

// DyeTransferParams for DyeIII/DyeIV (compatibility with existing code)
struct DyeTransferParams {
    float recordR[3];
    float recordBG[3];
    float absorbR[2];
    float absorbG[2];
    float absorbB[2];
    float reliefGain;
    float reliefComp;
    float greyAnchor;
    float amount;
    int preserveNegatives;
    float purity;
    float densitySaturation;
    float shadowSeparation;
    float highlightCompression;
    float neutralLock;
    float printDensityTrim[3];
    float gamutContain;
    float recordContrast[3];
    float recordSeparation;
};

// DyeTransferConstants for DyeIII/DyeIV
struct DyeTransferConstants {
    float m[3][3];
    float reliefGain;
    float reliefComp;
    float greyAnchor;
};

// Build constants for DyeIII/DyeIV
inline DyeTransferConstants buildDyeTransferConstants(thread DyeTransferParams *tp) {
    DyeTransferConstants c;
    const float orig2_f[2][3] = {{0.80f, 0.19f, 0.01f}, {0.02f, 0.62f, 0.36f}};
    const float pure2_f[2][3] = {{1.0f, 0.0f, 0.0f}, {0.0f, 1.0f, 0.0f}};
    const float orig3_f[3][3] = {{0.945f, 0.050f, 0.005f}, {0.035f, 0.935f, 0.030f}, {0.010f, 0.065f, 0.925f}};
    const float pure3_f[3][3] = {{1.0f, 0.0f, 0.0f}, {0.0f, 1.0f, 0.0f}, {0.0f, 0.0f, 1.0f}};
    bool two = tp->purity > 0.5f;
    if (two) {
        for (int i = 0; i < 2; ++i) for (int j = 0; j < 3; ++j)
            c.m[i][j] = orig2_f[i][j] + tp->purity * (pure2_f[i][j] - orig2_f[i][j]);
        c.m[2][0] = c.m[2][1] = c.m[2][2] = 0.0f;
    } else {
        for (int i = 0; i < 3; ++i) for (int j = 0; j < 3; ++j)
            c.m[i][j] = orig3_f[i][j] + tp->purity * (pure3_f[i][j] - orig3_f[i][j]);
    }
    c.reliefGain = tp->reliefGain;
    c.reliefComp = tp->reliefComp;
    c.greyAnchor = tp->greyAnchor;
    return c;
}

inline void dyeTransferPixel(thread float *rgb, thread float *out, float exposure, thread DyeTransferConstants *c) {
    float r = rgb[0], g = rgb[1], b = rgb[2];
    out[0] = c->m[0][0]*r + c->m[0][1]*g + c->m[0][2]*b;
    out[1] = c->m[1][0]*r + c->m[1][1]*g + c->m[1][2]*b;
    out[2] = c->m[2][0]*r + c->m[2][1]*g + c->m[2][2]*b;
}