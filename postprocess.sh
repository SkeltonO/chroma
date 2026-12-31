#!/bin/bash
# Post-process the generated Metal shader to fix function signatures
SHADER_FILE="build/ofx/film_shader.inc"

# Fix function signatures - add thread/constant address spaces
sed -i '' 's/inline void printRecords(float \*v, bool two, thread TransferControls \*ctrl )/inline void printRecords(thread float *v, bool two, thread TransferControls *ctrl)/' "$SHADER_FILE"
sed -i '' 's/inline void developRecords(float \*v, bool two, float contrast,/inline void developRecords(thread float *v, bool two, float contrast,/' "$SHADER_FILE"
sed -i '' 's/inline void applyPrintDensityTrim(float \*v, thread TransferControls \*ctrl)/inline void applyPrintDensityTrim(thread float *v, thread TransferControls *ctrl)/' "$SHADER_FILE"
sed -i '' 's/inline void dyeTransfer(float \*v, bool two, float contrast,/inline void dyeTransfer(thread float *v, bool two, float contrast,/' "$SHADER_FILE"
sed -i '' 's/inline void linearToSrgb(const float \*in, float \*out, int n)/inline void linearToSrgb(thread const float *in, thread float *out, int n)/' "$SHADER_FILE"
sed -i '' 's/inline void softHighlight(float \*rgb, float softness)/inline void softHighlight(thread float *rgb, float softness)/' "$SHADER_FILE"
sed -i '' 's/inline void naturalDisplay(float \*q, float shoulder, float skin, float shadows)/inline void naturalDisplay(thread float *q, float shoulder, float skin, float shadows)/' "$SHADER_FILE"
sed -i '' 's/inline void projectPixel(float \*q, const Params &p)/inline void projectPixel(thread float *q, constant Params &p)/' "$SHADER_FILE"
sed -i '' 's/inline void timeTransfer(float \*v, const Params &p)/inline void timeTransfer(thread float *v, constant Params &p)/' "$SHADER_FILE"
sed -i '' 's/inline void transmitBands(const float \*density, float \*result, int offset)/inline void transmitBands(thread const float *density, thread float *result, int offset)/' "$SHADER_FILE"
sed -i '' 's/inline void stockResponse(const Params &p, int index, float \*rgb)/inline void stockResponse(constant Params &p, int index, thread float *rgb)/' "$SHADER_FILE"
sed -i '' 's/inline float masterDensity(const Params &p, int base, float x, float extent, float density)/inline float masterDensity(constant Params &p, int base, float x, float extent, float density)/' "$SHADER_FILE"
sed -i '' 's/inline void foldMono(const FilmStock &s, float \*rgb)/inline void foldMono(constant FilmStock &s, thread float *rgb)/' "$SHADER_FILE"
sed -i '' 's/inline void printDevelopedDensity(const FilmStock &s, const Calibration &c, const Params &p, const float \*dm, int px, int py, float \*out)/inline void printDevelopedDensity(constant FilmStock &s, constant Calibration &c, constant Params &p, thread const float *dm, int px, int py, thread float *out)/' "$SHADER_FILE"
sed -i '' 's/inline void buildAbsorptions(float absorptions\[6\]\[3\], bool two, float purity)/inline void buildAbsorptions(thread float absorptions[6][3], bool two, float purity)/' "$SHADER_FILE"
sed -i '' 's/inline void applyRecordSeparation(float record\[3\], const float v\[3\], bool two, float separation)/inline void applyRecordSeparation(thread float record[3], thread const float v[3], bool two, float separation)/' "$SHADER_FILE"
sed -i '' 's/inline void interimage(float m\[3\]\[3\], float competition)/inline void interimage(thread float m[3][3], float competition)/' "$SHADER_FILE"
sed -i '' 's/inline Calibration calibrate(const FilmStock &s, float contrast, float push = 0.0f/inline Calibration calibrate(constant FilmStock &s, float contrast, float push = 0.0f/' "$SHADER_FILE"
sed -i '' 's/inline void decodeCameraSpace(const float \*in, float \*out, int transfer, bool signedInput = false)/inline void decodeCameraSpace(thread const float *in, thread float *out, int transfer, bool signedInput = false)/' "$SHADER_FILE"
sed -i '' 's/inline void encodeTimeline(const float \*rgb, float \*out, int output)/inline void encodeTimeline(thread const float *rgb, thread float *out, int output)/' "$SHADER_FILE"
sed -i '' 's/inline void convertAP0(float \*rgb, bool inverse)/inline void convertAP0(thread float *rgb, bool inverse)/' "$SHADER_FILE"
sed -i '' 's/inline void decodeWorking(float \*rgb, int mode)/inline void decodeWorking(thread float *rgb, int mode)/' "$SHADER_FILE"
sed -i '' 's/inline void encodeWorking(float \*rgb, int mode)/inline void encodeWorking(thread float *rgb, int mode)/' "$SHADER_FILE"
sed -i '' 's/inline void decodeTransfer(const float \*in, float \*out, int n, int transfer)/inline void decodeTransfer(thread const float *in, thread float *out, int n, int transfer)/' "$SHADER_FILE"
sed -i '' 's/inline void srgbToLinear(const float \*in, float \*out, int n)/inline void srgbToLinear(thread const float *in, thread float *out, int n)/' "$SHADER_FILE"
sed -i '' 's/inline float unpackChan(const char \*row, int i, int depth)/inline float unpackChan(thread const char *row, int i, int depth)/' "$SHADER_FILE"
sed -i '' 's/inline void packChan(char \*row, int i, int depth, float v)/inline void packChan(thread char *row, int i, int depth, float v)/' "$SHADER_FILE"
sed -i '' 's/inline void renderPixel(const FilmStock &s, const Calibration &c, const Params &p, float linR, float linG, float linB, int px, int py, float \*out, float \*sourceOut = nullptr)/inline void renderPixel(constant FilmStock &s, constant Calibration &c, constant Params &p, float linR, float linG, float linB, int px, int py, thread float *out, thread float *sourceOut)/' "$SHADER_FILE"

# Comment out CPU-only functions
sed -i '' 's/inline void finishFrame(std::vector<float> &rgb, int h, int w, const Params &p, const FilmStock &s, const std::vector<float> \*source = nullptr, bool display = true)// finishFrame not used in Metal (CPU only)/' "$SHADER_FILE"
sed -i '' 's/inline void blurPlane(std::vector<float> &buf, int h, int w, float sigma)// blurPlane not used in Metal (CPU only)/' "$SHADER_FILE"
sed -i '' 's/inline void halation(std::vector<float> &rgb, int h, int w, float amount, float threshold// halation not used in Metal (CPU only)/' "$SHADER_FILE"
sed -i '' 's/inline void applyMtf(std::vector<float> &rgb, int h, int w, float acutance, float softness// applyMtf not used in Metal (CPU only)/' "$SHADER_FILE"

# Remove the commented-out CPU functions entirely
sed -i '' '/finishFrame not used in Metal/,/^}/d' "$SHADER_FILE"
sed -i '' '/blurPlane not used in Metal/,/^}/d' "$SHADER_FILE"
sed -i '' '/halation not used in Metal/,/^}/d' "$SHADER_FILE"
sed -i '' '/applyMtf not used in Metal/,/^}/d' "$SHADER_FILE"

# Fix cbrt -> pow issue (the regex capture group issue)
sed -i '' 's/pow(<U+0001>, 1.0\/3.0)/pow(red * green * blue, 1.0\/3.0)/' "$SHADER_FILE"
