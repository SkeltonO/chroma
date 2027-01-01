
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

struct DyeTransferConstants {
    float log2GreyInv;
    float reliefNorm;
    float recordRWeight[3];
    float recordBGWeight[3];
    float absorbMatrix[3][2];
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
struct FilmLayer { float r, g, b; };

struct FilmStock {
    
    FilmLayer negGamma;
    FilmLayer negDmin;
    FilmLayer negDmax;
    FilmLayer negToe;
    FilmLayer negShoulder;
    float negSpeed;
    float prtGamma, prtDmin, prtDmax, prtToe, prtShoulder;
    float printDensity;
    float m00, m01, m02, m10, m11, m12, m20, m21, m22;
    float halation;
    float grain;
    FilmLayer speedBalance;
    int monochrome;
};

constant float kLog2_10 = 3.321928094887362f;
constant float kLogFloor = 1e-8f;
constant float kMiddleGrey = 0.18f;



inline float logaddT(float a, float b) {
    const float m = a > b ? a : b;
    
    
    const float smaller = a > b ? b : a;
    return m + precise::log(float(1) + precise::exp(smaller - m));
}

inline float softminT(float a, float b, float t) {
    if (t <= float(0)) return a < b ? a : b;
    return -t * logaddT(-a / t, -b / t);
}

inline float softmaxT(float a, float b, float t) {
    if (t <= float(0)) return a > b ? a : b;
    return t * logaddT(a / t, b / t);
}





inline float curveT(float x, float speed, float gamma, float dmin, float dmax, float toe, float shoulder) {
    const float straight = gamma * (x - speed);
    return softmaxT(softminT(straight, dmax, shoulder), dmin, toe);
}

inline float curve(float x, float speed, float gamma, float dmin, float dmax,
                   float toe, float shoulder) {
    return curveT(x, speed, gamma, dmin, dmax, toe, shoulder);
}



struct Calibration {
    float speed;
    float gain;
    float balance[3];
    float midDensity[3];
    float printAnchor;
};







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
    const float safe = max(record, 1e-8f);
    const float stops = log2(safe / 0.18f);
    const float load = log2(1.0f + ((1.0f - 0.18f) / 0.18f) * exp2(-stops * gain));
    return (load / (1.0f + load * 0.015f)) * (1.0f + 2.473931188332412f * 0.015f);
}

// Two-Strip Dye Transfer
// Inverse-relief density loading (constants overload, used by two-strip)
inline float reliefDensity(float record, thread DyeTransferConstants *c) {
    float safe = max(record, 1e-8f);
    float stops = log2(safe / c->greyAnchor);
    float gain = max(0.05f, c->reliefGain * ((stops >= 0.0f) ? c->recordContrastR : c->recordContrastBG));
    float load = log2(1.0f + ((1.0f - c->greyAnchor) / c->greyAnchor) * exp2(-stops * gain));
    return (load / (1.0f + load * c->reliefComp)) * c->reliefNorm;
}

// Process one pixel through the two-strip dye transfer.
inline void dyeTransferPixel(thread float *inRGB, thread float *outRGB, float exposure,
                             thread DyeTransferConstants *c) {
    float expK = exp2(exposure);
    float lr = inRGB[0] * exp2(exposure);
    float lg = inRGB[1] * exp2(exposure);
    float lb = inRGB[2] * exp2(exposure);

    if (!c->preserveNegatives) {
        lr = max(lr, 1e-8f);
        lg = max(lg, 1e-8f);
        lb = max(lb, 1e-8f);
    }

    // Apply record balance (split in stops, converted to linear gain)
    float balR = exp2(0.5f * c->recordBalance);
    float balBG = exp2(-0.5f * c->recordBalance);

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
    float outR = exp2(-(c->absorbMatrix[0][0] * dR + c->absorbMatrix[0][1] * dBG));
    float outG = exp2(-(c->absorbMatrix[1][0] * dR + c->absorbMatrix[1][1] * dBG));
    float outB = exp2(-(c->absorbMatrix[2][0] * dR + c->absorbMatrix[2][1] * dBG));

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
    const float safe = max(record, 1e-8f);
    const float stops = log2(safe / 0.18f);
    const float load = log2(1.0f + ((1.0f - 0.18f) / 0.18f) * exp2(-stops * gain));
    return (load / (1.0f + load * 0.015f)) * (1.0f + 2.473931188332412f * 0.015f);
}

// Core three-strip dye transfer render function.
inline void renderThreeStrip(thread ThreeStripParams *tp, float linR, float linG, float linB,
                             int px, int py, thread float *out) {
    // Master exposure
    const float masterExpK = exp2(tp->masterExposure);

    // Channel-specific exposure multipliers
    const float expR = masterExpK * exp2(tp->exposureR);
    const float expG = masterExpK * exp2(tp->exposureG);
    const float expB = masterExpK * exp2(tp->exposureB);

    float r = linR * expR;
    float g = linG * expG;
    float b = linB * expB;

    if (!tp->preserveNegatives) {
        r = max(r, 1e-8f);
        g = max(g, 1e-8f);
        b = max(b, 1e-8f);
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
    const float gainR = max(0.05f, 1.38f * tp->masterContrast * tp->contrastR);
    const float gainG = max(0.05f, 1.38f * tp->masterContrast * tp->contrastG);
    const float gainB = max(0.05f, 1.38f * tp->masterContrast * tp->contrastB);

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
    trans[0] = exp2(-densityOut[0]);
    trans[1] = exp2(-densityOut[1]);
    trans[2] = exp2(-densityOut[2]);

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
    constant float origIII_f[6][3] = {
        {.90f,.10f,0.0f},{.98f,.02f,0.0f},
        {.39f,.61f,0.0f},{.21f,.79f,0.0f},
        {.16f,.84f,0.0f},{.08f,.92f,0.0f}
    };
    constant float origIV_f[6][3] = {
        {.91f,.071f,.019f},{.984f,.011f,.005f},
        {.078f,.896f,.026f},{.016f,.936f,.048f},
        {.028f,.091f,.881f},{.008f,.033f,.959f}
    };
    constant float pureIII_f[6][3] = {
        {1,0,0},{1,0,0},
        {0,1,0},{0,1,0},
        {0,0,1},{0,0,1}
    };
    constant float pureIV_f[6][3] = {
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
    constant float orig2_f[2][3] = {{.80f, .19f, .01f}, {.02f, .62f, .36f}};
    constant float orig3_f[3][3] = {{.945f, .05f, .005f}, {.035f, .935f, .03f}, {.01f, .065f, .925f}};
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

// Canonical buildDyeTransferConstants for Two-Strip (kModeTwoStrip)
inline DyeTransferConstants buildDyeTransferConstants_TwoStrip(thread DyeTransferParams *tp) {
    DyeTransferConstants c;
    const float kGreyAnchor = 0.18f;
    const float kReliefComp = 0.015f;
    const float kLog2GreyInv = 2.473931188332412f;
    c.log2GreyInv = log2(1.0f / kGreyAnchor);
    c.reliefNorm = 1.0f + c.log2GreyInv * kReliefComp;
    c.reliefGain = tp->reliefGain;
    c.reliefComp = tp->reliefComp;
    c.greyAnchor = tp->greyAnchor;

    // Normalize record weights to sum to 1.0 (achromatic preservation)
    float sumR = tp->recordR[0] + tp->recordR[1] + tp->recordR[2];
    float sumBG = tp->recordBG[0] + tp->recordBG[1] + tp->recordBG[2];
    for (int i = 0; i < 3; ++i) {
        c.recordRWeight[i] = (sumR > 0.0f) ? tp->recordR[i] / sumR : (i == 0 ? 1.0f : 0.0f);
        c.recordBGWeight[i] = (sumBG > 0.0f) ? tp->recordBG[i] / sumBG : (i == 1 ? 1.0f : 0.0f);
    }

    // Build absorption matrix with dye purity blending.
    // Note: DyeTransferParams uses absorbR[2], absorbG[2], absorbB[2] for two dyes per channel
    // but canonical uses 3 channels x 2 dyes. We adapt here.
    float neutralAbsorb[2] = {1.0f/3.0f, 1.0f/3.0f};
    for (int ch = 0; ch < 3; ++ch) {
        float aR = (ch == 0) ? tp->absorbR[0] : (ch == 1) ? tp->absorbG[0] : tp->absorbB[0];
        float aBG = (ch == 0) ? tp->absorbR[1] : (ch == 1) ? tp->absorbG[1] : tp->absorbB[1];
        float sum = aR + aBG;
        if (sum > 0.0f) {
            aR /= sum;
            aBG /= sum;
        } else {
            aR = aBG = 0.5f;
        }
        c.absorbMatrix[ch][0] = aR * tp->purity + neutralAbsorb[0] * (1.0f - tp->purity);
        c.absorbMatrix[ch][1] = aBG * tp->purity + neutralAbsorb[1] * (1.0f - tp->purity);
    }

    c.separationDensity = clamp(1.0f, 0.0f, 1.0f);  // default 1.0
    c.dyePurity = clamp(tp->purity, 0.0f, 1.0f);
    c.crossBleed = max(0.0f, 0.0f);  // default 0.0
    c.recordContrastR = max(0.05f, 1.0f);  // default 1.0
    c.recordContrastBG = max(0.05f, 1.0f);  // default 1.0
    c.recordBalance = 0.0f;  // default 0.0
    c.dyeStrength = clamp(1.0f, 0.0f, 2.0f);  // default 1.0
    c.amount = clamp(tp->amount, 0.0f, 1.0f);
    c.preserveNegatives = tp->preserveNegatives;

    return c;
}

inline void interimage(thread float m[3][3], float competition) {
    if (competition <= 0.0f) return;
    for (int r = 0; r < 3; ++r) {
        float sum = 0.0f;
        for (int c = 0; c < 3; ++c) {
            const float eye = (r == c) ? 1.0f : 0.0f;
            m[r][c] = eye + (m[r][c] - eye) * (1.0f + competition);
            sum += m[r][c];
        }
        if (sum > 0.0f)
            for (int c = 0; c < 3; ++c) m[r][c] /= sum;
    }
}

inline float hash2(int x, int y, int s) {
    unsigned int h = (unsigned int)x * 374761393u ^ (unsigned int)y * 668265263u ^
                     (unsigned int)s * 1442695041u;
    h = (h ^ (h >> 13)) * 1274126177u;
    return (float)(h ^ (h >> 16)) / 4294967295.0f;
}



inline float grainSample(int x, int y, int seed, float size, int dx, int dy) {
    if (size <= 0.f || size == .8f) return hash2(x + dx, y + dy, seed) - .5f;
    const float scale = .8f / max(size, .1f);
    const float u = float(x) * scale, v = float(y) * scale;
    const int ix = int(floor(u)), iy = int(floor(v));
    const float a = u - ix, b = v - iy;
    const float w = 1.f - a, h = 1.f - b;
    const int i = ix + dx, j = iy + dy;
    const float lo = w * (hash2(i,j,seed) - .5f) + a * (hash2(i+1,j,seed) - .5f);
    const float hi = w * (hash2(i,j+1,seed) - .5f) + a * (hash2(i+1,j+1,seed) - .5f);
    return (h * lo + b * hi) / precise::sqrt((w*w + a*a) * (h*h + b*b));
}

constant float kNoiseScale = 3.4641016f;  





constant int kModeDevelopedDensity = 4;
constant int kModePrintDevelopedDensity = 5;
constant int kModeThreeStrip = 6;
constant int kModeTwoStrip = 7;
constant int kDyeIII = 8, kDyeIV = 9;

struct Params {
    int masterCurves;
    int responseMask;
    float response[36]; 
    float knots[54]; 
    int spectral;
    int naturalV1;
    int extendedOutput;
    float dyeSeparation;
    float printPush;
    float negMix[3], printMix[3];   
    float negSpread[3], printSpread[3]; 
    float negInteraction[3], printInteraction[3];
    float printSaturation;  
    int preserveNegatives;  
    float exposure;      
    float contrast;
    float push;          
    float bleach;        
    float amount;        
    float printer[3];
    float printerPower;  
    float saturation;
    
    float grain;
    float grainSize;
    float grainDensity;  
    int seed;
    float wb[3];
    float printBalance[3];
    float devFog;
    float printDensityTrimGlobal;  
    float silverTone;
    float layerSpeed[3];
    float layerGamma[3];
    float layerDmax[3];
    float halationWeights[3];   
    float printerPoints[3];   
    float printerCal[3];
    float lampCeiling;       
    float ceilingSoftness;
    float screenBase;         
    float inputRange, targetRange, conditionPivot;
    float saturationAware;    
    float mtfAcutance, mtfSoftness, mtfRadius;
    float mtfPressure;        
    float negToeScale;        
    float negShoulderScale;
    float negDminOffset;
    float prtToeScale;
    float prtShoulderScale;
    float prtDminOffset;
    float diffusionAmount;    
    float diffusionRadius;
    float digitalContrast;    
    float digitalPivot;
    int processingMode;   
    float antiHalation;
    float grainColour;
    float highlightSoftness;
    float naturalShoulder;
    float skinBalance;
    float shadowDetail;
    float filmFilter[3];    
    float projectorPower;
    float projectorLight[3];
    float outputBlack;
    float blueYellow;
    float developerCompetition;
    float bleachBias[3];
    float midtoneExpansion;
    float chromaExpansion;

    
    
    float negResponse[3];         
    
    float prtResponse[3];         
    
    float colourCompression;      
    
    float expDepSaturation;       
    
    float highlightCrossover[3];  
    float shadowCrossover[3];     
    
    float highlightResponse;      
    
    float shadowResponse;         
    
    float tonalPivot;             
    float tonalContrast;          

    
    
    
    float prtBleach;              
    float prtGrain;               
    float prtGrainSize;
    float prtGrainDensity;
    float prtGrainColour;
    int prtSeed;
    float prtHalationAmount;      
    float prtHalationRadius;
    float prtHalationThreshold;
    float prtHalationWeights[3];
    
    
    
    float lightWrapAmount;
    float lightWrapRadius;
    float lightWrapThreshold;
    float lightWrapColour[3];
    float prtMtfAcutance;         
    float prtMtfSoftness;
    float prtMtfRadius;
    float lightResponse;         
    int splitTransferMode;       
    float recordTrim[3];         
    float transferDensity;       
    float transferChroma = 1.f;        
    
    float recordSeparation = 0.0f;          
    float recordContrast[3] = {1.0f, 1.0f, 1.0f}; 
    float dyePurity = 0.0f;                 
    float densitySaturation = 0.0f;         
    float shadowSeparation = 0.0f;          
    float highlightCompression = 0.0f;      
    float neutralLock = 0.0f;               
    float printDensityTrim[3] = {0.0f, 0.0f, 0.0f}; 
    float gamutContain = 0.0f;              
    int textureSync;              
};



inline void linearToSrgb(thread const float *in, thread float *out, int n) {
    for (int i = 0; i < n; ++i) {
        float v = in[i];
        if (v < 0.0f) v = 0.0f;
        out[i] = v <= 0.0031308f ? v * 12.92f : 1.055f * precise::pow(v, 1.0f / 2.4f) - 0.055f;
    }
}




inline void softHighlight(thread float *rgb, float softness) {
    if (softness <= 0.0f) {
        for (int i = 0; i < 3; ++i) rgb[i] = rgb[i] < 0.0f ? 0.0f : (rgb[i] > 1.0f ? 1.0f : rgb[i]);
        return;
    }
    const float y = 0.2126f * rgb[0] + 0.7152f * rgb[1] + 0.0722f * rgb[2];
    const float start = 1.0f - 0.5f * softness;
    const float m = max(rgb[0], max(rgb[1], rgb[2]));
    float over = (m - start) / max(1.0f - start, 1e-6f);
    over = over < 0.0f ? 0.0f : (over > 1.0f ? 1.0f : over);
    const float k = over * softness;
    for (int i = 0; i < 3; ++i) {
        rgb[i] += (y - rgb[i]) * k;
        rgb[i] = rgb[i] < 0.0f ? 0.0f : (rgb[i] > 1.0f ? 1.0f : rgb[i]);
    }
}



inline void naturalDisplay(thread float *q, float shoulder, float skin, float shadows) {
    const float y = .2126f*q[0] + .7152f*q[1] + .0722f*q[2];
    if (!(y > 0.f)) {
        q[0] = q[1] = q[2] = 0.f;
        return;
    }
    const float t = y - .18f;
    
    const float span = .82f - .32f * shoulder;
    const float mapped = t > 0.f ? .18f + span*t/(span+t) : y;
    
    float target = mapped;
    if (shadows > 0.f && y < .18f) {
        const float fade = 1.f - y/.18f;
        target += shadows * .018f * y/(.006f+y) * fade*fade;
    }
    
    
    const float rb = q[0]-q[2];
    if (skin > 0.f && rb > 0.f) {
        const float axis = (q[1]-q[2]) / rb;
        const float hue = (axis-.14f) / .46f;
        const float sat = rb/y;
        if (hue > -1.f && hue < 1.f && sat < 2.8f) {
            const float h = 1.f-hue*hue;
            const float c = sat/2.8f;
            const float w = skin*h*h*(1.f-c*c)*(1.f-c*c);
            const float delta = w * (.27f-axis) * rb * .72f;
            q[0] -= .7152f*delta;
            q[1] += .2848f*delta;
            q[2] -= .7152f*delta;
        }
    }
    const float gain = target/y;
    float fit = 1.f;
    for (int i=0; i<3; ++i) {
        q[i] *= gain;
        if (q[i] < 0.f) {
            const float limit = target/(target-q[i]);
            if (limit < fit) fit = limit;
        } else if (q[i] > 1.f) {
            const float limit = (1.f-target)/(q[i]-target);
            if (limit < fit) fit = limit;
        }
    }
    if (fit < 1.f) {
        for (int i=0; i<3; ++i) {
            const float v = target + fit*(q[i]-target);
            q[i] = v < 0.f ? 0.f : (v > 1.f ? 1.f : v);
        }
    }
}






inline void projectPixel(thread float *q, constant Params &p) {
    q[0] *= p.projectorPower * p.projectorLight[0];
    q[1] *= p.projectorPower * p.projectorLight[1];
    q[2] *= p.projectorPower * p.projectorLight[2];

    if (p.printSaturation != 1.f) {
        const float y = .2126f * q[0] + .7152f * q[1] + .0722f * q[2];
        for (int i = 0; i < 3; ++i) q[i] = y + (q[i] - y) * p.printSaturation;
    }

    if (p.chromaExpansion != 0.0f) {
        const float yl = 0.2126f * q[0] + 0.7152f * q[1] + 0.0722f * q[2];
        float room = 4.0f;
        for (int c = 0; c < 3; ++c) {
            const float off = q[c] - yl;
            if (off < -1e-9f) {
                const float lim = -yl / off;
                if (lim < room) room = lim;
            }
        }
        float head = room - 1.0f;
        head = head < 0.0f ? 0.0f : (head > 3.0f ? 3.0f : head);
        const float sc = 1.0f + p.chromaExpansion * head;
        for (int c = 0; c < 3; ++c) {
            q[c] = yl + (q[c] - yl) * sc;
            if (!p.extendedOutput && !p.naturalV1) q[c] = q[c] < 0.0f ? 0.0f : (q[c] > 1.0f ? 1.0f : q[c]);
        }
    }

    if (p.blueYellow != 0.0f) {
        const float k = p.blueYellow;
        q[0] *= 1.0f - 0.6f * k;
        q[2] *= 1.0f + 0.6f * k;
    }

    if (p.outputBlack != 0.0f) {
        const float aClamped = p.outputBlack > 0.0f ? min(p.outputBlack, 1.0f) : max(p.outputBlack, -0.99f);
        for (int c = 0; c < 3; ++c)
            q[c] = aClamped > 0.0f ? q[c] * (1.0f - aClamped) + aClamped
                                    : (q[c] + aClamped) / max(1.0f + aClamped, 1e-4f);
    }

    if (!p.extendedOutput) {
        if (p.naturalV1) naturalDisplay(q, p.naturalShoulder, p.skinBalance, p.shadowDetail);
        else softHighlight(q, p.highlightSoftness);
    }
}


constant float kCapture[3][3] = {
    {8.559107319e-01f, 7.795295921e-02f, 6.613630893e-02f},
    {8.992545026e-02f, 8.212186623e-01f, 8.885588742e-02f},
    {2.762410142e-02f, 6.940795378e-02f, 9.029679448e-01f}
};
constant float kBands[81][12] = {
    {1.376005771e-06f, 1.513411699e-03f, 9.984852123e-01f, 9.238986188e-19f, 1.170156692e-09f, 1.665949378e-04f, 9.313813978e-06f, 3.115327314e-03f, 9.968753589e-01f, 2.737299602e-05f, -2.328498725e-05f, 1.628641677e-04f},
    {1.768124634e-06f, 1.883210751e-03f, 9.981150211e-01f, 3.749103022e-18f, 3.315687637e-09f, 3.210065495e-04f, 1.137602686e-05f, 3.745503252e-03f, 9.962431207e-01f, 4.673129399e-05f, -3.981914526e-05f, 2.788401402e-04f},
    {2.299206014e-06f, 2.357228087e-03f, 9.976404727e-01f, 1.481703205e-17f, 9.101790169e-09f, 5.948924832e-04f, 1.406060356e-05f, 4.529553893e-03f, 9.954563855e-01f, 9.230131068e-05f, -7.897228825e-05f, 5.535966912e-04f},
    {3.025527245e-06f, 2.967911253e-03f, 9.970290632e-01f, 6.877115740e-17f, 2.918664167e-08f, 1.278545072e-03f, 1.758526715e-05f, 5.509609110e-03f, 9.944728056e-01f, 2.082002465e-04f, -1.788792919e-04f, 1.256866452e-03f},
    {4.028685583e-06f, 3.758614548e-03f, 9.962373568e-01f, 2.984596979e-16f, 8.704994732e-08f, 2.537286792e-03f, 2.225365423e-05f, 6.740342344e-03f, 9.932374040e-01f, 4.674553779e-04f, -4.035960833e-04f, 2.836892172e-03f},
    {5.427991958e-06f, 4.787476299e-03f, 9.952070957e-01f, 1.104741854e-15f, 2.202629649e-07f, 4.240924414e-03f, 2.849241739e-05f, 8.292914165e-03f, 9.916785934e-01f, 7.925480051e-04f, -6.882608134e-04f, 4.850565606e-03f},
    {7.399356499e-06f, 6.132716240e-03f, 9.938598844e-01f, 3.980536991e-15f, 5.396510463e-07f, 6.813950200e-03f, 3.690550726e-05f, 1.026017472e-02f, 9.897029198e-01f, 1.547133540e-03f, -1.354155498e-03f, 9.586000764e-03f},
    {1.020424249e-05f, 7.899864053e-03f, 9.920899317e-01f, 1.347035160e-14f, 1.235190117e-06f, 1.015396111e-02f, 4.835396653e-05f, 1.276350167e-02f, 9.871881444e-01f, 2.760837600e-03f, -2.437736811e-03f, 1.734317280e-02f},
    {1.423429255e-05f, 1.023158968e-02f, 9.897541760e-01f, 4.448004496e-14f, 2.744077935e-06f, 1.458017580e-02f, 6.407367146e-05f, 1.596172972e-02f, 9.839741966e-01f, 4.750789632e-03f, -4.240162813e-03f, 3.046948824e-02f},
    {2.008039690e-05f, 1.332098540e-02f, 9.866589342e-01f, 1.367178994e-13f, 5.644503927e-06f, 1.924445451e-02f, 8.584949587e-05f, 2.006268950e-02f, 9.798514610e-01f, 7.105491778e-03f, -6.446654220e-03f, 4.725624326e-02f},
    {2.863986443e-05f, 1.742931429e-02f, 9.825420458e-01f, 4.095178484e-13f, 1.125473429e-05f, 2.444429152e-02f, 1.162731037e-04f, 2.533787444e-02f, 9.745458525e-01f, 8.670200429e-03f, -8.031684513e-03f, 6.063464921e-02f},
    {4.128276667e-05f, 2.290930288e-02f, 9.770494144e-01f, 1.374104732e-12f, 2.500558889e-05f, 3.434713780e-02f, 1.591238255e-04f, 3.214060807e-02f, 9.677002681e-01f, 1.040158716e-02f, -9.940538571e-03f, 7.843021299e-02f},
    {6.010938156e-05f, 3.023482965e-02f, 9.697050610e-01f, 4.458957222e-12f, 5.344391053e-05f, 4.609054324e-02f, 2.199284261e-04f, 4.092763589e-02f, 9.588524357e-01f, 1.102967647e-02f, -1.100614707e-02f, 9.237768145e-02f},
    {8.834568518e-05f, 4.003697424e-02f, 9.598746801e-01f, 1.364272347e-11f, 1.071288641e-04f, 5.758761697e-02f, 3.067755577e-04f, 5.228304991e-02f, 9.474101745e-01f, 1.015195517e-02f, -1.088503117e-02f, 9.962460524e-02f},
    {1.309425177e-04f, 5.314417665e-02f, 9.467248808e-01f, 4.061318660e-11f, 2.078288442e-04f, 6.913314489e-02f, 4.314810416e-04f, 6.694146257e-02f, 9.326270564e-01f, 8.171305841e-03f, -1.001690469e-02f, 1.043343040e-01f},
    {1.954622992e-04f, 7.061964681e-02f, 9.291848909e-01f, 1.122474910e-10f, 3.723416005e-04f, 7.609021507e-02f, 6.112114997e-04f, 8.580384809e-02f, 9.135849404e-01f, 4.970482735e-03f, -8.131555753e-03f, 1.028801599e-01f},
    {2.933427566e-04f, 9.378079306e-02f, 9.059258642e-01f, 3.027458749e-10f, 6.475333589e-04f, 8.070585299e-02f, 8.706558544e-04f, 1.099339911e-01f, 8.891953530e-01f, 1.000558710e-03f, -5.570636111e-03f, 9.859510137e-02f},
    {4.415928599e-04f, 1.241723844e-01f, 8.753860227e-01f, 7.841824013e-10f, 1.075753650e-03f, 8.118208924e-02f, 1.244750319e-03f, 1.405161981e-01f, 8.582390516e-01f, -3.397924342e-03f, -2.270194439e-03f, 8.887050101e-02f},
    {6.648551522e-04f, 1.634492432e-01f, 8.358859016e-01f, 1.981923665e-09f, 1.734551965e-03f, 7.868430194e-02f, 1.781762102e-03f, 1.787479158e-01f, 8.194703220e-01f, -8.083644484e-03f, 1.893005385e-03f, 7.356906471e-02f},
    {9.975073144e-04f, 2.131146541e-01f, 7.858878386e-01f, 4.973916663e-09f, 2.762462443e-03f, 7.478240437e-02f, 2.546181669e-03f, 2.256400742e-01f, 7.718137442e-01f, -1.267018713e-02f, 6.377073579e-03f, 5.932114893e-02f},
    {1.485076500e-03f, 2.740790568e-01f, 7.244358667e-01f, 1.218142222e-08f, 4.270573401e-03f, 6.849208220e-02f, 3.620411112e-03f, 2.817142169e-01f, 7.146653720e-01f, -1.695374693e-02f, 1.107299323e-02f, 4.587968064e-02f},
    {2.183894564e-03f, 3.460803531e-01f, 6.517357523e-01f, 2.809117200e-08f, 6.183597323e-03f, 5.833045860e-02f, 5.103921278e-03f, 3.466309385e-01f, 6.482651402e-01f, -2.018726720e-02f, 1.526094918e-02f, 3.297263141e-02f},
    {3.158122037e-03f, 4.271504718e-01f, 5.696914062e-01f, 6.315440820e-08f, 8.682623904e-03f, 4.782489964e-02f, 7.108899491e-03f, 4.188578526e-01f, 5.740332479e-01f, -2.306458182e-02f, 1.948900096e-02f, 2.322765336e-02f},
    {4.474568127e-03f, 5.134501238e-01f, 4.820753081e-01f, 1.434434967e-07f, 1.225171799e-02f, 3.911990868e-02f, 9.752931817e-03f, 4.955515738e-01f, 4.946954943e-01f, -2.715167243e-02f, 2.506082869e-02f, 1.659801752e-02f},
    {6.197914072e-03f, 5.997583412e-01f, 3.940437448e-01f, 3.179482618e-07f, 1.678163315e-02f, 3.083768030e-02f, 1.315172199e-02f, 5.728146640e-01f, 4.140336141e-01f, -3.188793821e-02f, 3.169093840e-02f, 1.148383479e-02f},
    {8.390334889e-03f, 6.805845729e-01f, 3.110250922e-01f, 6.811687834e-07f, 2.209973038e-02f, 2.320224282e-02f, 1.741666483e-02f, 6.463426116e-01f, 3.362407236e-01f, -3.720662772e-02f, 3.958756194e-02f, 7.268866359e-03f},
    {1.111817662e-02f, 7.514444564e-01f, 2.374373669e-01f, 1.424058867e-06f, 2.824928640e-02f, 1.682266757e-02f, 2.266120962e-02f, 7.122551886e-01f, 2.650836018e-01f, -4.192852141e-02f, 4.800608195e-02f, 3.323017401e-03f},
    {1.446476347e-02f, 8.096990230e-01f, 1.758362135e-01f, 2.885382402e-06f, 3.481152505e-02f, 1.167357010e-02f, 2.901615868e-02f, 7.677779612e-01f, 2.032058801e-01f, -4.508335439e-02f, 5.619869501e-02f, -2.201619210e-04f},
    {1.854569443e-02f, 8.546588479e-01f, 1.267954576e-01f, 5.704121096e-06f, 4.163335122e-02f, 7.804842724e-03f, 3.664996464e-02f, 8.115231744e-01f, 1.518268609e-01f, -4.588656075e-02f, 6.316022714e-02f, -2.906115224e-03f},
    {2.352333659e-02f, 8.871038871e-01f, 8.937277627e-02f, 1.131702871e-05f, 4.970623222e-02f, 5.171596650e-03f, 4.578871831e-02f, 8.433463072e-01f, 1.108649744e-01f, -4.487663645e-02f, 6.957819537e-02f, -4.786102359e-03f},
    {2.961956317e-02f, 9.085912006e-01f, 6.178923626e-02f, 2.190768271e-05f, 5.759615515e-02f, 3.301772794e-03f, 5.673214455e-02f, 8.639432324e-01f, 7.932462308e-02f, -4.126409303e-02f, 7.431155790e-02f, -6.221117548e-03f},
    {3.712769341e-02f, 9.208536542e-01f, 4.201865241e-02f, 4.020659055e-05f, 6.293695868e-02f, 1.973550349e-03f, 6.986432715e-02f, 8.743966487e-01f, 5.573902412e-02f, -3.460588939e-02f, 7.519739341e-02f, -7.152681566e-03f},
    {4.642490752e-02f, 9.254115492e-01f, 2.816354325e-02f, 7.199312530e-05f, 6.674270711e-02f, 1.136537886e-03f, 8.565893093e-02f, 8.758124259e-01f, 3.852864314e-02f, -2.645795681e-02f, 7.454611239e-02f, -7.757080499e-03f},
    {5.798541243e-02f, 9.233838859e-01f, 1.863070165e-02f, 1.275585606e-04f, 6.966578205e-02f, 6.395671268e-04f, 1.046778461e-01f, 8.690947595e-01f, 2.622739450e-02f, -1.716093212e-02f, 7.352414623e-02f, -8.177922406e-03f},
    {7.239288617e-02f, 9.154350929e-01f, 1.217202089e-02f, 2.205607240e-04f, 7.058753767e-02f, 3.468406900e-04f, 1.275600698e-01f, 8.548490914e-01f, 1.759083872e-02f, -6.359503810e-03f, 7.122233302e-02f, -8.351027738e-03f},
    {9.034841203e-02f, 9.017969571e-01f, 7.854630856e-03f, 3.655637060e-04f, 6.819392739e-02f, 1.780459010e-04f, 1.549951699e-01f, 8.333811536e-01f, 1.162367643e-02f, 5.758191243e-03f, 6.661130014e-02f, -8.180372244e-03f},
    {1.126671198e-01f, 8.823288142e-01f, 5.004065980e-03f, 5.910500799e-04f, 6.392673446e-02f, 8.804444097e-05f, 1.876737901e-01f, 8.047637229e-01f, 7.562487016e-03f, 1.869444821e-02f, 6.106187963e-02f, -7.845358697e-03f},
    {1.402531296e-01f, 8.566024464e-01f, 3.144423957e-03f, 9.339995093e-04f, 5.826038187e-02f, 4.202181107e-05f, 2.262076659e-01f, 7.689529942e-01f, 4.839339904e-03f, 3.217913852e-02f, 5.473431941e-02f, -7.385760427e-03f},
    {1.740389395e-01f, 8.240149845e-01f, 1.946075951e-03f, 1.439841528e-03f, 5.152317813e-02f, 1.932123919e-05f, 2.710154191e-01f, 7.259431866e-01f, 3.041394256e-03f, 4.582131934e-02f, 4.773885392e-02f, -6.819505465e-03f},
    {2.148743806e-01f, 7.839415833e-01f, 1.184036085e-03f, 2.201062509e-03f, 4.494427982e-02f, 8.699344477e-06f, 3.221801050e-01f, 6.759459386e-01f, 1.873956363e-03f, 6.009875942e-02f, 4.094032633e-02f, -6.271823224e-03f},
    {2.633558925e-01f, 7.359375095e-01f, 7.065980020e-04f, 3.283550159e-03f, 3.805683221e-02f, 3.774621273e-06f, 3.793007359e-01f, 6.195694458e-01f, 1.129818275e-03f, 7.393460247e-02f, 3.372169146e-02f, -5.655225840e-03f},
    {3.196044771e-01f, 6.799829759e-01f, 4.125469734e-04f, 4.616168068e-03f, 3.020719194e-02f, 1.524153203e-06f, 4.413791544e-01f, 5.579555985e-01f, 6.652471225e-04f, 8.361351241e-02f, 2.543930845e-02f, -4.827632799e-03f},
    {3.830326472e-01f, 6.167323302e-01f, 2.350226127e-04f, 6.323717154e-03f, 2.323987416e-02f, 5.922136810e-07f, 5.067955527e-01f, 4.928225625e-01f, 3.818848057e-04f, 9.071286780e-02f, 1.785130362e-02f, -4.035985590e-03f},
    {4.521789177e-01f, 5.476907718e-01f, 1.303105555e-04f, 8.857945553e-03f, 1.818527050e-02f, 2.323484077e-07f, 5.734166731e-01f, 4.263698846e-01f, 2.134422644e-04f, 9.959119981e-02f, 1.181358906e-02f, -3.463351919e-03f},
    {5.247085395e-01f, 4.752212883e-01f, 7.017217989e-05f, 1.210784807e-02f, 1.381248998e-02f, 8.784479991e-08f, 6.388425918e-01f, 3.610413445e-01f, 1.160637521e-04f, 1.052740993e-01f, 6.568479260e-03f, -2.929679636e-03f},
    {5.976492657e-01f, 4.023140861e-01f, 3.664822093e-05f, 1.599619583e-02f, 1.008632158e-02f, 3.169931770e-08f, 7.007420562e-01f, 2.991965485e-01f, 6.139537945e-05f, 1.069479539e-01f, 2.119507078e-03f, -2.414702597e-03f},
    {6.678411503e-01f, 3.321402963e-01f, 1.855331312e-05f, 2.062347390e-02f, 7.149601488e-03f, 1.102353377e-08f, 7.571827984e-01f, 2.427855908e-01f, 3.161077377e-05f, 1.049612644e-01f, -1.192876871e-03f, -1.970461178e-03f},
    {7.324706635e-01f, 2.675202277e-01f, 9.108826867e-06f, 2.573113865e-02f, 4.878381560e-03f, 3.663410114e-09f, 8.068614301e-01f, 1.931227110e-01f, 1.585887395e-05f, 9.910814162e-02f, -3.433206923e-03f, -1.574950548e-03f},
    {7.895069521e-01f, 2.104887054e-01f, 4.342443789e-06f, 3.132588844e-02f, 3.230797473e-03f, 1.173111137e-09f, 8.491805165e-01f, 1.508117193e-01f, 7.764161100e-06f, 9.059754566e-02f, -4.706283198e-03f, -1.244426799e-03f},
    {8.379055323e-01f, 1.620924537e-01f, 2.014009249e-06f, 3.667461310e-02f, 2.046700457e-03f, 3.567403495e-10f, 8.841811183e-01f, 1.158151661e-01f, 3.715685945e-06f, 7.854296958e-02f, -5.100926546e-03f, -9.537351964e-04f},
    {8.775580654e-01f, 1.224410238e-01f, 9.107780220e-07f, 4.187321434e-02f, 1.257767256e-03f, 1.044757820e-10f, 9.123831446e-01f, 8.761511415e-02f, 1.741247015e-06f, 6.598975074e-02f, -4.946064531e-03f, -7.199697876e-04f},
    {9.090671542e-01f, 9.093244326e-02f, 4.025177580e-07f, 4.800886016e-02f, 7.720642596e-04f, 3.034136182e-11f, 9.345970230e-01f, 6.540217666e-02f, 8.003409046e-07f, 5.620079091e-02f, -4.667429517e-03f, -5.566068549e-04f},
    {9.334604001e-01f, 6.653942565e-02f, 1.742286201e-07f, 5.371566681e-02f, 4.600382313e-04f, 8.491622834e-12f, 9.517551690e-01f, 4.824446962e-02f, 3.613478500e-07f, 4.683165323e-02f, -4.191089204e-03f, -4.261708016e-04f},
    {9.519338545e-01f, 4.806607151e-02f, 7.400260567e-08f, 5.722389887e-02f, 2.596116212e-04f, 2.234523497e-12f, 9.647873425e-01f, 3.521249709e-02f, 1.604588073e-07f, 3.706202205e-02f, -3.503223892e-03f, -3.141320474e-04f},
    {9.656681419e-01f, 3.433182724e-02f, 3.089348523e-08f, 5.946103595e-02f, 1.421430787e-04f, 5.663689229e-13f, 9.745434802e-01f, 2.545644967e-02f, 7.015312731e-08f, 2.856119798e-02f, -2.803968312e-03f, -2.293154417e-04f},
    {9.757215613e-01f, 2.427842597e-02f, 1.269245953e-08f, 6.175129845e-02f, 7.737109310e-05f, 1.416818460e-13f, 9.817559723e-01f, 1.824399748e-02f, 3.022354077e-08f, 2.211372579e-02f, -2.232652052e-03f, -1.698151986e-04f},
    {9.829840851e-01f, 1.701590975e-02f, 5.137234338e-09f, 6.258297834e-02f, 4.088096033e-05f, 3.415601654e-14f, 9.870295417e-01f, 1.297044549e-02f, 1.283955691e-08f, 1.672402941e-02f, -1.722879563e-03f, -1.241139052e-04f},
    {9.881711252e-01f, 1.182887275e-02f, 2.050029808e-09f, 6.261875326e-02f, 2.121262098e-05f, 8.027863609e-15f, 9.908477335e-01f, 9.152261144e-03f, 5.381297750e-09f, 1.246512812e-02f, -1.300935522e-03f, -9.040001958e-05f},
    {9.918389998e-01f, 8.160999420e-03f, 8.070425726e-10f, 6.113356055e-02f, 1.068285887e-05f, 1.818032099e-15f, 9.935877117e-01f, 6.412286055e-03f, 2.226017898e-09f, 9.111848256e-03f, -9.608261908e-04f, -6.484458840e-05f},
    {9.944095484e-01f, 5.590451303e-03f, 3.135666877e-10f, 5.611804875e-02f, 5.031773430e-06f, 3.822895367e-16f, 9.955379112e-01f, 4.462087933e-03f, 9.090854413e-10f, 6.474696478e-03f, -6.883451804e-04f, -4.537465966e-05f},
    {9.961964035e-01f, 3.803596344e-03f, 1.202821250e-10f, 5.024048024e-02f, 2.299195198e-06f, 7.742002927e-17f, 9.969153864e-01f, 3.084613231e-03f, 3.666163077e-10f, 4.646377581e-03f, -4.978247239e-04f, -3.207840310e-05f},
    {9.974290845e-01f, 2.570915485e-03f, 4.556294232e-11f, 4.255143520e-02f, 9.886274189e-07f, 1.464755602e-17f, 9.978812882e-01f, 2.118711606e-03f, 1.460229309e-10f, 3.091774675e-03f, -3.335687039e-04f, -2.105597387e-05f},
    {9.982733670e-01f, 1.726632969e-03f, 1.704648934e-11f, 3.505227533e-02f, 4.112669971e-07f, 2.661707210e-18f, 9.985538828e-01f, 1.446117133e-03f, 5.744926942e-11f, 2.010545459e-03f, -2.177303777e-04f, -1.359029226e-05f},
    {9.988476537e-01f, 1.152346328e-03f, 6.299739249e-12f, 3.031360090e-02f, 1.786599518e-07f, 5.014370425e-19f, 9.990190809e-01f, 9.809191240e-04f, 2.232748123e-11f, 1.422250858e-03f, -1.543596536e-04f, -9.571295246e-06f},
    {9.992356832e-01f, 7.643167522e-04f, 2.299912057e-12f, 2.557869932e-02f, 7.532567114e-08f, 9.101937853e-20f, 9.993387160e-01f, 6.612840305e-04f, 8.572623069e-12f, 1.033653970e-03f, -1.123043613e-04f, -6.941124388e-06f},
    {9.994961553e-01f, 5.038447053e-04f, 8.295193471e-13f, 2.118280958e-02f, 3.100386341e-08f, 1.601242843e-20f, 9.995569148e-01f, 4.430851604e-04f, 3.251814255e-12f, 7.521917235e-04f, -8.172406020e-05f, -5.051069271e-06f},
    {9.996698808e-01f, 3.301191800e-04f, 2.955876038e-13f, 1.711328195e-02f, 1.238300616e-08f, 2.713731537e-21f, 9.997049169e-01f, 2.950830830e-04f, 1.218679032e-12f, 5.470668205e-04f, -5.943765354e-05f, -3.673629560e-06f},
    {9.997850152e-01f, 2.149848242e-04f, 1.040644927e-13f, 1.210839559e-02f, 4.308565958e-09f, 3.977606531e-22f, 9.998046700e-01f, 1.953299791e-04f, 4.512467650e-13f, 3.549800779e-04f, -3.856784569e-05f, -2.383739110e-06f},
    {9.998608394e-01f, 1.391605775e-04f, 3.619794933e-14f, 8.287116583e-03f, 1.442433450e-09f, 5.569061530e-23f, 9.998714809e-01f, 1.285190878e-04f, 1.650846421e-13f, 2.269691587e-04f, -2.465972354e-05f, -1.524128840e-06f},
    {9.999104632e-01f, 8.953682916e-05f, 1.244045037e-14f, 6.518081510e-03f, 5.520153396e-10f, 8.848780248e-24f, 9.999159486e-01f, 8.405143071e-05f, 5.967214630e-14f, 1.712002404e-04f, -1.860054649e-05f, -1.149633066e-06f},
    {9.999427378e-01f, 5.726221111e-05f, 4.224378499e-15f, 4.983185180e-03f, 2.042538441e-10f, 1.349576198e-24f, 9.999453608e-01f, 5.463922095e-05f, 2.131141208e-14f, 1.278798611e-04f, -1.389387111e-05f, -8.587316841e-07f},
    {9.999635986e-01f, 3.640139367e-05f, 1.417316058e-15f, 3.627716307e-03f, 7.158486560e-11f, 1.935495512e-25f, 9.999646940e-01f, 3.530595478e-05f, 7.520219867e-15f, 9.210742546e-05f, -1.000727752e-05f, -6.185140763e-07f},
    {9.999769987e-01f, 2.300133908e-05f, 4.698394428e-16f, 2.573933382e-03f, 2.432219208e-11f, 2.671568582e-26f, 9.999773235e-01f, 2.267654900e-05f, 2.621972058e-15f, 6.584518911e-05f, -7.153941955e-06f, -4.421594052e-07f},
    {9.999855531e-01f, 1.444689700e-05f, 1.538906573e-16f, 1.588793322e-03f, 7.151269795e-12f, 3.168022887e-27f, 9.999855225e-01f, 1.447746396e-05f, 9.032454390e-16f, 4.194398648e-05f, -4.557126050e-06f, -2.816596115e-07f},
    {9.999909805e-01f, 9.019513774e-06f, 4.980303386e-17f, 9.504766773e-04f, 2.027031036e-12f, 3.595472366e-28f, 9.999908125e-01f, 9.187454691e-06f, 3.074428187e-16f, 2.685343099e-05f, -2.917569220e-06f, -1.803244236e-07f},
    {9.999944027e-01f, 5.597308663e-06f, 1.592504231e-17f, 5.233425110e-04f, 5.260184225e-13f, 3.708820343e-29f, 9.999942046e-01f, 5.795428547e-06f, 1.033961163e-16f, 1.641392435e-05f, -1.783338444e-06f, -1.102217450e-07f},
    {9.999965473e-01f, 3.452735293e-06f, 5.031378120e-18f, 2.743548082e-04f, 1.292755382e-13f, 3.596991046e-30f, 9.999963662e-01f, 3.633823409e-06f, 3.435782680e-17f, 9.800554764e-06f, -1.064809139e-06f, -6.581213670e-08f},
    {9.999978829e-01f, 2.117070944e-06f, 1.570634340e-18f, 2.028485676e-04f, 4.457151462e-14f, 4.858670310e-31f, 9.999977352e-01f, 2.264801732e-06f, 1.128051488e-17f, 8.446637283e-06f, -9.177085935e-07f, -5.672042730e-08f},
    {9.999987097e-01f, 1.290315072e-06f, 4.844457170e-19f, 1.416166637e-04f, 1.443358803e-14f, 6.119560809e-32f, 9.999985969e-01f, 1.403087611e-06f, 3.659435196e-18f, 7.052515732e-06f, -7.662410144e-07f, -4.735860989e-08f},
    {9.999992183e-01f, 7.817077941e-07f, 1.476376541e-19f, 7.966715950e-05f, 3.746334997e-15f, 6.133203084e-33f, 9.999991360e-01f, 8.640277741e-07f, 1.172954538e-18f, 4.856111959e-06f, -5.276062813e-07f, -3.260946733e-08f},
    {9.999995293e-01f, 4.707404086e-07f, 4.445608215e-20f, 4.370600893e-05f, 9.432538519e-16f, 5.919608505e-34f, 9.999994711e-01f, 5.288822349e-07f, 3.714756331e-19f, 3.343368549e-06f, -3.632499072e-07f, -2.245118564e-08f}
};
constant float kSeparation[3][3] = {
    {1.456784703e+00f, -5.072307135e-01f, 5.044601031e-02f},
    {-6.415996393e-01f, 2.109798998e+00f, -4.681993589e-01f},
    {1.752607283e-01f, -7.468051811e-01f, 1.571544453e+00f}
};
inline void timeTransfer(thread float *v, constant Params &p) {
    if (p.transferDensity==0.f && p.transferChroma==1.f) return;
    float d[3];
    for(int c=0;c<3;++c)d[c]=-precise::log2(max(v[c], kLogFloor));
    const float mean=.2126f*d[0]+.7152f*d[1]+.0722f*d[2];
    for(int c=0;c<3;++c){
        const float adjusted=mean+p.transferChroma*(d[c]-mean)+p.transferDensity*kLog2_10;
        v[c]=precise::exp2(-max(0.f,adjusted));
    }
}

inline void transmitBands(thread const float *density, thread float *result, int offset) {
    
    
    if (density[0] == density[1] && density[1] == density[2]) {
        result[0] = result[1] = result[2] = precise::exp2(-kLog2_10 * density[0]);
        return;
    }
    
    
#ifdef __METAL_VERSION__
    float4 r(0.f), g(0.f), b(0.f);
    for (int j = 0; j < 80; j += 4) {
        float4 d, wr, wg, wb;
        for (int i = 0; i < 4; ++i) {
            d[i] = density[0]*kBands[j+i][offset] + density[1]*kBands[j+i][offset+1]
                 + density[2]*kBands[j+i][offset+2];
            wr[i] = kBands[j+i][offset+3];
            wg[i] = kBands[j+i][offset+4];
            wb[i] = kBands[j+i][offset+5];
        }
        const float4 t = precise::exp2(-kLog2_10 * d);
        r += t*wr; g += t*wg; b += t*wb;
    }
    const float last = precise::exp2(-kLog2_10 * (density[0]*kBands[80][offset]
                     + density[1]*kBands[80][offset+1] + density[2]*kBands[80][offset+2]));
    result[0] = (r.x+r.y) + (r.z+r.w) + last*kBands[80][offset+3];
    result[1] = (g.x+g.y) + (g.z+g.w) + last*kBands[80][offset+4];
    result[2] = (b.x+b.y) + (b.z+b.w) + last*kBands[80][offset+5];
#else
    double r = 0., g = 0., b = 0.;
    for (int j = 0; j < 81; ++j) {
        const float d = density[0]*kBands[j][offset] + density[1]*kBands[j][offset+1]
                      + density[2]*kBands[j][offset+2];
        const double t = precise::exp2(-kLog2_10 * d);
        r += t*kBands[j][offset+3];
        g += t*kBands[j][offset+4];
        b += t*kBands[j][offset+5];
    }
    result[0] = float(r); result[1] = float(g); result[2] = float(b);
#endif
}

inline void stockResponse(constant Params &p, int index, thread float *rgb) {
    const float r=rgb[0], g=rgb[1], b=rgb[2];
    for (int c=0;c<3;++c) {
        const int k=index*9+c*3;
        rgb[c]=max(kLogFloor,rgb[c]+r*p.response[k]+g*p.response[k+1]+b*p.response[k+2]);
    }
}



inline float masterDensity(constant Params &p, int base, float x, float extent, float density) {
    float raw = (x + extent) * (4.f / extent);
    float u = raw > 0.f ? (raw < 8.f ? raw : 8.f) : 0.f;
    int i = u >= 8.f ? 7 : int(u);
    int j = base + i;
    float t = u - float(i);
    float d = p.knots[j+1] - p.knots[j];
    float left = i ? p.knots[j] - p.knots[j-1] : 0.f;
    float right = i < 7 ? p.knots[j+2] - p.knots[j+1] : 0.f;
    float m = left*d > 0.f ? 2.f*left*d / (left+d) : 0.f;
    float n = right*d > 0.f ? 2.f*right*d / (right+d) : 0.f;
    float a = m+n-2.f*d;
    float delta = p.knots[j] + t*(m + t*(d-m-a + t*a));
    return max(0.f, density + delta);
}

inline float printerStops(float points) { return (points - 25.0f) / 12.0f; }


inline float conditionExposure(float v, float inputRange, float targetRange, float pivot) {
    if (inputRange <= 0.0f || targetRange <= 0.0f) return v;
    const float scale = targetRange / inputRange;
    const float x = precise::log2(max(v, kLogFloor) / pivot) * scale;
    return pivot * precise::exp2(x);
}





inline void foldMono(constant FilmStock &s, thread float *rgb) {
    if (!s.monochrome) return;
    const float y = rgb[0] * 0.2126f + rgb[1] * 0.7152f + rgb[2] * 0.0722f;
    rgb[0] = rgb[1] = rgb[2] = y;
}

inline void printDevelopedDensity(constant FilmStock &s, constant Calibration &c,
                                  constant Params &p, thread const float *dm,
                                  int px, int py, thread float *out) {
    
    
    float lights3[3];
    const float ceilingStops = (p.lampCeiling - 25.0f) / 12.0f;
    const float soft = p.ceilingSoftness < 0.0f ? 0.0f : (p.ceilingSoftness > 0.9f ? 0.9f : p.ceilingSoftness);
    float spill = 0.0f;
    for (int i = 0; i < 3; ++i) {
        const float raw = p.printer[i] + p.printerPower
                          + printerStops(p.printerPoints[i]) + printerStops(p.printerCal[i]);
        const float clipped = soft <= 0.0f
            ? (raw < ceilingStops ? raw : ceilingStops)
            : -soft * logaddT(-raw / soft, -ceilingStops / soft);
        lights3[i] = clipped;
        spill += raw - clipped;
    }
    spill /= 3.0f;

    float transmitted[3];
    if (p.spectral) transmitBands(dm, transmitted, 0);
    float dp[3], exposure[3];
    for (int i = 0; i < 3; ++i) {
        const float lights = lights3[i] + spill;
        exposure[i] = (p.spectral ? precise::log2(max(transmitted[i], kLogFloor)) + c.printAnchor + lights
                                     : -kLog2_10 * dm[i] + lights + c.balance[i]) + p.printBalance[i];
    }
    if (p.responseMask & 4) {
        for (int i=0;i<3;++i) exposure[i]=precise::exp2(exposure[i]);
        stockResponse(p,2,exposure);
        for (int i=0;i<3;++i) exposure[i]=precise::log2(exposure[i]);
    }
    for (int i=0;i<3;++i) {
        const float xp=exposure[i];
        const float dminEff = s.prtDmin + p.screenBase + p.prtDminOffset;
        dp[i] = curve(xp, p.spectral ? 0.f : c.speed, s.prtGamma, dminEff, s.prtDmax,
                      s.prtToe * p.prtToeScale, s.prtShoulder * p.prtShoulderScale);
        if (p.masterCurves) dp[i] = masterDensity(p, 27+9*i, xp, 3.f, dp[i]);
    }

    
    for (int i = 0; i < 3; ++i) {
        if (p.prtResponse[i] != 1.0f) {
            const float span = max(s.prtDmax - (s.prtDmin + p.screenBase + p.prtDminOffset), 1e-6f);
            const float t = (dp[i] - (s.prtDmin + p.screenBase + p.prtDminOffset)) / span;
            const float gain = p.prtResponse[i];
            dp[i] += (gain - 1.0f) * span * 0.3f * (1.0f - t * t);
        }
    }

    
    if (p.shadowResponse > 0.0f) {
        for (int i = 0; i < 3; ++i) {
            const float span = max(s.prtDmax - (s.prtDmin + p.screenBase + p.prtDminOffset), 1e-6f);
            float t = (dp[i] - (s.prtDmin + p.screenBase + p.prtDminOffset)) / span;
            t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
            
            const float weight = (1.0f - t) * (1.0f - t);
            dp[i] += p.shadowResponse * 0.15f * weight;
        }
    }

    
    if (p.highlightResponse > 0.0f) {
        for (int i = 0; i < 3; ++i) {
            const float span = max(s.prtDmax - (s.prtDmin + p.screenBase + p.prtDminOffset), 1e-6f);
            float t = (dp[i] - (s.prtDmin + p.screenBase + p.prtDminOffset)) / span;
            t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
            
            const float weight = t * t;
            dp[i] += p.highlightResponse * 0.15f * weight;
        }
    }

    
    if (p.colourCompression > 0.0f) {
        const float meanP = (dp[0] + dp[1] + dp[2]) / 3.0f;
        for (int i = 0; i < 3; ++i) {
            const float span = max(s.prtDmax - (s.prtDmin + p.screenBase + p.prtDminOffset), 1e-6f);
            float t = (dp[i] - (s.prtDmin + p.screenBase + p.prtDminOffset)) / span;
            t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
            
            const float weight = t * t * t;
            dp[i] = meanP + (dp[i] - meanP) * (1.0f - p.colourCompression * weight);
        }
    }

    if (p.responseMask & 8) stockResponse(p,3,dp);
    const float meanPrint = (dp[0] + dp[1] + dp[2]) / 3.f;
    for (int i = 0; i < 3; ++i) {
        dp[i] += p.printInteraction[i] * (dp[i] - meanPrint);
        dp[i] += p.printPush * (.15f * (dp[i] - s.printDensity) + .03f);
    }

    
    
    if (p.prtBleach > 0.0f) {
        const float lumaP = (dp[0] + dp[1] + dp[2]) / 3.0f;
        for (int i = 0; i < 3; ++i) {
            float per = p.prtBleach;
            per = per < 0.0f ? 0.0f : (per > 1.0f ? 1.0f : per);
            dp[i] = lumaP + (dp[i] - lumaP) * (1.0f - per);
        }
    }

    
    
    
    
    if (!p.textureSync && p.prtGrain > 0.0f) {
        const float pc = p.prtGrainColour < 0.0f ? 0.0f
                         : (p.prtGrainColour > 1.0f ? 1.0f : p.prtGrainColour);
        const float pNorm = 1.0f / precise::sqrt((1.0f - pc) * (1.0f - pc) + pc * pc);
        const float m0 = grainSample(px, py, p.prtSeed, p.prtGrainSize, 104729, 7919) * kNoiseScale;
        const float m1 = grainSample(px, py, p.prtSeed, p.prtGrainSize, 32452843, 15485863) * kNoiseScale;
        const float m2 = grainSample(px, py, p.prtSeed, p.prtGrainSize, 67867967, 49979687) * kNoiseScale;
        const float mc = grainSample(px, py, p.prtSeed, p.prtGrainSize, -1323752223, 433494437u) * kNoiseScale;
        const float mm2[3] = {m0, m1, m2};
        const float dminP = s.prtDmin + p.screenBase;
        const float spanP = max(s.prtDmax - dminP, 1e-6f);
        for (int i = 0; i < 3; ++i) {
            float tp = (dp[i] - dminP) / spanP;
            tp = tp < 0.0f ? 0.0f : (tp > 1.0f ? 1.0f : tp);
            const float env = (1.0f - p.prtGrainDensity) + p.prtGrainDensity * 4.0f * tp * (1.0f - tp);
            dp[i] += p.prtGrain * (0.06f * env) * ((1.0f - pc) * mc + pc * mm2[i]) * pNorm * (1.f + p.printMix[i]);
        }
    }

    if (p.spectral) {
        transmitBands(dp, out, 6);
        if (p.dyeSeparation > 0.f && !s.monochrome) {
            
            
            const float r = out[0], g = out[1], b = out[2];
            for (int i = 0; i < 3; ++i) {
                const float isolated = kSeparation[i][0]*r + kSeparation[i][1]*g + kSeparation[i][2]*b;
                out[i] += p.dyeSeparation * (isolated - out[i]);
            }
        }
        for (int i = 0; i < 3; ++i) out[i] *= c.gain;
    } else {
        for (int i = 0; i < 3; ++i) out[i] = precise::pow(10.0f, -dp[i]) * c.gain;
    }
}







inline void renderPixel(constant FilmStock &s, constant Calibration &c, constant Params &p,
                        float linR, float linG, float linB, int px, int py,
                        thread float *out, thread float *sourceOut) {
    
    
    float lin[3] = {linR, linG, linB};
    if (p.processingMode == kModePrintDevelopedDensity) {
        if (p.splitTransferMode==kDyeIII || p.splitTransferMode==kDyeIV) {
            printRecords(lin,p.splitTransferMode==kDyeIII);
            timeTransfer(lin,p);
            for(int c=0;c<3;++c)out[c]=lin[c];
            return;
        }
        printDevelopedDensity(s, c, p, lin, px, py, out);
        return;
    }

    const float k = precise::exp2(p.exposure);
    for (int i = 0; i < 3; ++i) lin[i] *= p.filmFilter[i];
    if (p.inputRange > 0.0f && p.targetRange > 0.0f) {
        const bool signedInput = p.naturalV1 || p.preserveNegatives;
        float pc[3];
        for (int i = 0; i < 3; ++i) {
            const float v = lin[i];
            pc[i] = conditionExposure(v, p.inputRange, p.targetRange, p.conditionPivot);
        }
        const float aware = p.saturationAware < 0.0f ? 0.0f
                          : (p.saturationAware > 1.0f ? 1.0f : p.saturationAware);
        if (aware > 0.0f) {
            
            
            const float y = 0.2126f * lin[0] + 0.7152f * lin[1] + 0.0722f * lin[2];
            const float magnitude = signedInput && y < 0.f ? -y : y;
            const float ys = conditionExposure(magnitude, p.inputRange, p.targetRange, p.conditionPivot);
            const float ratio = signedInput && magnitude <= 1e-8f ? 1.f : ys / max(magnitude, kLogFloor);
            for (int i = 0; i < 3; ++i)
                pc[i] = pc[i] * (1.0f - aware) + lin[i] * ratio * aware;
        }
        for (int i = 0; i < 3; ++i) lin[i] = pc[i];
    }
    for (int i = 0; i < 3; ++i) {
        lin[i] *= p.wb[i] * k;
        if (!p.spectral && !p.naturalV1 && !p.preserveNegatives) lin[i] = max(lin[i], kLogFloor);
    }

    
    
    const float source[3] = {lin[0], lin[1], lin[2]};
    if (sourceOut) {
        for (int i = 0; i < 3; ++i)
            sourceOut[i] = (p.extendedOutput || p.naturalV1) ? source[i] : source[i] < 0.0f ? 0.0f : (source[i] > 1.0f ? 1.0f : source[i]);
    }

    
    
    if (sourceOut && p.amount == 0.f && p.processingMode == 0) {
        for (int i=0;i<3;++i) out[i]=sourceOut[i];
        return;
    }
    
    
    
    if (p.lightResponse>0.f) {
        const float y=.2126f*lin[0]+.7152f*lin[1]+.0722f*lin[2];
        if(y>0.f) {
            const float toe=.09f*(.18f-y)/(.18f+y);
            const float hot=max(y-.18f,0.f);
            const float gain=(1.f+toe)/(1.f+.13f*hot*hot/(hot+.9f));
            for(int i=0;i<3;++i) lin[i]*=1.f+p.lightResponse*(gain-1.f);
        }
    }
    if (p.processingMode==kModeDevelopedDensity &&
        (p.splitTransferMode==kDyeIII || p.splitTransferMode==kDyeIV)) {
        TransferControls ctrl;
        ctrl.recordSeparation = p.recordSeparation;
        ctrl.recordContrast[0] = p.recordContrast[0];
        ctrl.recordContrast[1] = p.recordContrast[1];
        ctrl.recordContrast[2] = p.recordContrast[2];
        ctrl.dyePurity = p.dyePurity;
        ctrl.densitySaturation = p.densitySaturation;
        ctrl.shadowSeparation = p.shadowSeparation;
        ctrl.highlightCompression = p.highlightCompression;
        ctrl.neutralLock = p.neutralLock;
        ctrl.printDensityTrim[0] = p.printDensityTrim[0];
        ctrl.printDensityTrim[1] = p.printDensityTrim[1];
        ctrl.printDensityTrim[2] = p.printDensityTrim[2];
        ctrl.gamutContain = p.gamutContain;
        developRecords(lin, p.splitTransferMode==kDyeIII, p.contrast,
                               precise::exp2(p.recordTrim[0]), precise::exp2(p.recordTrim[1]), precise::exp2(p.recordTrim[2]), ctrl);
        for(int c=0;c<3;++c)out[c]=lin[c];
        return;
    }
    if (p.processingMode == kDyeIII || p.processingMode == kDyeIV) {
        TransferControls ctrl;
        ctrl.recordSeparation = p.recordSeparation;
        ctrl.recordContrast[0] = p.recordContrast[0];
        ctrl.recordContrast[1] = p.recordContrast[1];
        ctrl.recordContrast[2] = p.recordContrast[2];
        ctrl.dyePurity = p.dyePurity;
        ctrl.densitySaturation = p.densitySaturation;
        ctrl.shadowSeparation = p.shadowSeparation;
        ctrl.highlightCompression = p.highlightCompression;
        ctrl.neutralLock = p.neutralLock;
        ctrl.printDensityTrim[0] = p.printDensityTrim[0];
        ctrl.printDensityTrim[1] = p.printDensityTrim[1];
        ctrl.printDensityTrim[2] = p.printDensityTrim[2];
        ctrl.gamutContain = p.gamutContain;
        dyeTransfer(lin, p.processingMode==kDyeIII, p.contrast,
                            precise::exp2(p.recordTrim[0]), precise::exp2(p.recordTrim[1]), precise::exp2(p.recordTrim[2]), ctrl);
        timeTransfer(lin,p);
        for(int c=0;c<3;++c)out[c]=lin[c];
        return;
    }
    if (p.processingMode == kModeTwoStrip) {
        
        DyeTransferParams tp;
        tp.recordR[0] = 0.80f; tp.recordR[1] = 0.19f; tp.recordR[2] = 0.01f;
        tp.recordBG[0] = 0.02f; tp.recordBG[1] = 0.62f; tp.recordBG[2] = 0.36f;
        tp.absorbR[0] = 0.94f; tp.absorbR[1] = 0.06f;
        tp.absorbG[0] = 0.30f; tp.absorbG[1] = 0.70f;
        tp.absorbB[0] = 0.12f; tp.absorbB[1] = 0.88f;
        tp.reliefGain = 1.38f;
        tp.reliefComp = 0.015f;
        tp.greyAnchor = kMiddleGrey;
        tp.amount = p.amount;
        tp.preserveNegatives = p.preserveNegatives ? 1 : 0;
        float c = buildDyeTransferConstants(tp);
        dyeTransferPixel(lin, out, p.exposure, c);
        timeTransfer(out, p);
        return;
    }

    if (p.processingMode == kModeThreeStrip) {
        
        ThreeStripParams tp;
        tp.masterExposure = p.exposure;
        tp.masterContrast = p.contrast;
        tp.amount = p.amount;
        tp.preserveNegatives = p.preserveNegatives ? 1 : 0;
        
        renderThreeStrip(tp, lin[0], lin[1], lin[2], 0, 0, out);
        timeTransfer(out, p);
        return;
    }

    if (p.processingMode == 3) {
        
        
        for (int i = 0; i < 3; ++i)
            out[i] = p.naturalV1 ? lin[i] : lin[i] < 0.0f ? 0.0f : (lin[i] > 1.0f ? 1.0f : lin[i]);
        return;
    }

    if (p.spectral && p.processingMode != 2) {
        
        for (int i = 0; i < 3; ++i) {
            const float capture = kCapture[i][0]*source[0] + kCapture[i][1]*source[1]
                                + kCapture[i][2]*source[2];
            lin[i] = p.naturalV1 ? capture : max(kLogFloor, capture);
        }
    }
    if ((p.responseMask & 1) && p.processingMode!=2) stockResponse(p,0,lin);
    const float sbReal[3] = {s.speedBalance.r, s.speedBalance.g, s.speedBalance.b};
    const float sb[3] = {sbReal[0], sbReal[1], sbReal[2]};
    const float ng[3] = {s.negGamma.r, s.negGamma.g, s.negGamma.b};
    const float ndn[3] = {s.negDmin.r, s.negDmin.g, s.negDmin.b};
    const float ndx[3] = {s.negDmax.r, s.negDmax.g, s.negDmax.b};
    const float nt[3] = {s.negToe.r, s.negToe.g, s.negToe.b};
    const float ns[3] = {s.negShoulder.r, s.negShoulder.g, s.negShoulder.b};

    const float gammaScale = 1.0f + 0.15f * p.push;
    const float dmaxScale = 1.0f + 0.05f * p.push;
    const float dminLift = 0.02f * p.push + p.devFog + p.negDminOffset;

    float d[3];
    for (int i = 0; i < 3; ++i) {
        if (p.processingMode == 2) {
            
            float v = lin[i];
            v = v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v);
            d[i] = v * 4.0f;
        } else {
            lin[i] = max(lin[i], kLogFloor);
            float x = precise::log2(lin[i] / kMiddleGrey) + sb[i] + p.layerSpeed[i];

            
            if (p.tonalContrast != 1.0f) {
                const float pivot = p.tonalPivot != 0.0f ? p.tonalPivot : (sb[i] + p.layerSpeed[i]);
                x = pivot + (x - pivot) * p.tonalContrast;
            }

            d[i] = curve(x, s.negSpeed,
                         ng[i] * p.contrast * gammaScale * p.layerGamma[i],
                         ndn[i] + dminLift,
                         ndx[i] * dmaxScale * p.layerDmax[i],
                         nt[i] * p.negToeScale, ns[i] * p.negShoulderScale);
            if (p.masterCurves) d[i] = masterDensity(p, 9*i, x, 6.f, d[i]);
        }
    }

    if (p.responseMask & 2) stockResponse(p,1,d);

    
    for (int i = 0; i < 3; ++i) {
        if (p.negResponse[i] != 1.0f) {
            const float span = max(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            const float t = (d[i] - (ndn[i] + dminLift)) / span;
            const float gain = p.negResponse[i];
            d[i] += (gain - 1.0f) * span * 0.3f * (1.0f - t * t);
        }
    }

    
    for (int i = 0; i < 3; ++i) {
        if (p.shadowCrossover[i] != 0.0f) {
            const float span = max(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            const float t = (d[i] - (ndn[i] + dminLift)) / span;
            const float weight = (1.0f - t) * (1.0f - t);
            d[i] += p.shadowCrossover[i] * weight;
        }
    }

    const float sat = p.saturation;
    float mm[3][3] = {{s.m00, s.m01, s.m02}, {s.m10, s.m11, s.m12}, {s.m20, s.m21, s.m22}};
    interimage(mm, p.developerCompetition);
    const float i00 = 1.0f + (mm[0][0] - 1.0f) * sat, i01 = mm[0][1] * sat, i02 = mm[0][2] * sat;
    const float i10 = mm[1][0] * sat, i11 = 1.0f + (mm[1][1] - 1.0f) * sat, i12 = mm[1][2] * sat;
    const float i20 = mm[2][0] * sat, i21 = mm[2][1] * sat, i22 = 1.0f + (mm[2][2] - 1.0f) * sat;

    float dm[3];
    dm[0] = d[0] * i00 + d[1] * i01 + d[2] * i02;
    dm[1] = d[0] * i10 + d[1] * i11 + d[2] * i12;
    dm[2] = d[0] * i20 + d[1] * i21 + d[2] * i22;
    for (int i = 0; i < 3; ++i) dm[i] += p.negInteraction[i] * (dm[i] - d[i]);

    
    float satModulation = 1.0f;
    if (p.expDepSaturation > 0.0f) {
        
        const float spanG = max(ndx[1] * dmaxScale - (ndn[1] + dminLift), 1e-6f);
        float t = (dm[1] - (ndn[1] + dminLift)) / spanG;
        t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
        
        const float expWeight = 4.0f * t * (1.0f - t);
        satModulation = 1.0f - p.expDepSaturation * (1.0f - expWeight);
    }

    
    if (p.expDepSaturation > 0.0f) {
        const float meanDm = (dm[0] + dm[1] + dm[2]) / 3.0f;
        for (int i = 0; i < 3; ++i) {
            dm[i] = meanDm + (dm[i] - meanDm) * satModulation;
        }
    }

    
    for (int i = 0; i < 3; ++i) {
        if (p.highlightCrossover[i] != 0.0f) {
            const float span = max(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            const float t = (dm[i] - (ndn[i] + dminLift)) / span;
            const float weight = t * t;
            dm[i] += p.highlightCrossover[i] * weight;
        }
    }

    if (p.bleach > 0.0f) {
        const float luma = (dm[0] + dm[1] + dm[2]) / 3.0f;
        for (int i = 0; i < 3; ++i) {
            float per = p.bleach * p.bleachBias[i];
            per = per < 0.0f ? 0.0f : (per > 1.0f ? 1.0f : per);
            dm[i] = luma + (dm[i] - luma) * (1.0f - per);
        }
        if (p.silverTone != 0.0f) {
            const float tone[3] = {0.05f, 0.0f, -0.05f};
            for (int i = 0; i < 3; ++i) dm[i] += p.silverTone * p.bleach * tone[i];
        }
    }

    
    
    
    
    const float gc = p.grainColour < 0.0f ? 0.0f : (p.grainColour > 1.0f ? 1.0f : p.grainColour);
    const float grainNorm = 1.0f / precise::sqrt((1.0f - gc) * (1.0f - gc) + gc * gc);

    if (p.grain > 0.0f) {
        const float n0 = grainSample(px, py, p.seed, p.grainSize, 0, 0) * kNoiseScale;
        const float n1 = grainSample(px, py, p.seed, p.grainSize, 7919, 104729) * kNoiseScale;
        const float n2 = grainSample(px, py, p.seed, p.grainSize, 15485863, 32452843) * kNoiseScale;
        const float nc = grainSample(px, py, p.seed, p.grainSize, 49979687, 67867967) * kNoiseScale;
        const float nn[3] = {n0, n1, n2};
        for (int i = 0; i < 3; ++i) {
            const float span = max(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            float t = (dm[i] - (ndn[i] + dminLift)) / span;
            t = t < 0.0f ? 0.0f : (t > 1.0f ? 1.0f : t);
            const float envelope = (1.0f - p.grainDensity) + p.grainDensity * 4.0f * t * (1.0f - t);
            dm[i] += p.grain * (0.06f * envelope) * ((1.0f - gc) * nc + gc * nn[i]) * grainNorm * (1.f + p.negMix[i]);
        }
    }

    if (p.midtoneExpansion != 0.0f) {
        
        
        
        for (int i = 0; i < 3; ++i) {
            const float spanM = max(ndx[i] * dmaxScale - (ndn[i] + dminLift), 1e-6f);
            float tM = (dm[i] - (ndn[i] + dminLift)) / spanM;
            tM = tM < 0.0f ? 0.0f : (tM > 1.0f ? 1.0f : tM);
            dm[i] += p.midtoneExpansion * 0.25f * 4.0f * tM * (1.0f - tM);
        }
    }

    if (p.processingMode == 1) {
        
        for (int i = 0; i < 3; ++i) out[i] = precise::pow(10.0f, -dm[i]);
        if (!p.naturalV1) softHighlight(out, p.highlightSoftness);
        else if (!p.extendedOutput) naturalDisplay(out, p.naturalShoulder, p.skinBalance, p.shadowDetail);
        return;
    }

    if (p.spectral) {
        for (int i = 0; i < 3; ++i) dm[i] -= c.midDensity[i];
    }

    if (p.processingMode == kModeDevelopedDensity) {
        for (int i = 0; i < 3; ++i) out[i] = dm[i];
        return;
    }

    printDevelopedDensity(s, c, p, dm, px, py, out);
}



