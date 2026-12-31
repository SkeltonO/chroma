import re
import sys

shader_file = sys.argv[1]
with open(shader_file, 'r') as f:
    code = f.read()

# Fix function signatures - add thread/constant address spaces
# Use re.DOTALL to match across line breaks
fixes = [
    (r'inline void printRecords\(float \*v, bool two, thread TransferControls \*ctrl \)', r'inline void printRecords(thread float *v, bool two, thread TransferControls *ctrl)'),
    (r'inline void developRecords\(float \*v, bool two, float contrast,', r'inline void developRecords(thread float *v, bool two, float contrast,'),
    (r'inline void applyPrintDensityTrim\(float \*v, thread TransferControls \*ctrl\)', r'inline void applyPrintDensityTrim(thread float *v, thread TransferControls *ctrl)'),
    (r'inline void dyeTransfer\(float \*v, bool two, float contrast,', r'inline void dyeTransfer(thread float *v, bool two, float contrast,'),
    (r'inline void linearToSrgb\(const float \*in, float \*out, int n\)', r'inline void linearToSrgb(thread const float *in, thread float *out, int n)'),
    (r'inline void softHighlight\(float \*rgb, float softness\)', r'inline void softHighlight(thread float *rgb, float softness)'),
    (r'inline void naturalDisplay\(float \*q, float shoulder, float skin, float shadows\)', r'inline void naturalDisplay(thread float *q, float shoulder, float skin, float shadows)'),
    (r'inline void projectPixel\(float \*q, const Params &p\)', r'inline void projectPixel(thread float *q, constant Params &p)'),
    (r'inline void timeTransfer\(float \*v, const Params &p\)', r'inline void timeTransfer(thread float *v, constant Params &p)'),
    (r'inline void transmitBands\(const float \*density, float \*result, int offset\)', r'inline void transmitBands(thread const float *density, thread float *result, int offset)'),
    (r'inline void stockResponse\(const Params &p, int index, float \*rgb\)', r'inline void stockResponse(constant Params &p, int index, thread float *rgb)'),
    (r'inline float masterDensity\(const Params &p, int base, float x, float extent, float density\)', r'inline float masterDensity(constant Params &p, int base, float x, float extent, float density)'),
    (r'inline void foldMono\(const FilmStock &s, float \*rgb\)', r'inline void foldMono(constant FilmStock &s, thread float *rgb)'),
    (r'inline void printDevelopedDensity\(const FilmStock &s, const Calibration &c, const Params &p, const float \*dm, int px, int py, float \*out\)', r'inline void printDevelopedDensity(constant FilmStock &s, constant Calibration &c, constant Params &p, thread const float *dm, int px, int py, thread float *out)'),
    (r'inline void buildAbsorptions\(float absorptions\[6\]\[3\], bool two, float purity\)', r'inline void buildAbsorptions(thread float absorptions[6][3], bool two, float purity)'),
    (r'inline void applyRecordSeparation\(float record\[3\], const float v\[3\], bool two, float separation\)', r'inline void applyRecordSeparation(thread float record[3], thread const float v[3], bool two, float separation)'),
    (r'inline void interimage\(float m\[3\]\[3\], float competition\)', r'inline void interimage(thread float m[3][3], float competition)'),
    (r'inline Calibration calibrate\(const FilmStock &s, float contrast, float push = 0.0f', r'inline Calibration calibrate(constant FilmStock &s, float contrast, float push = 0.0f'),
    (r'inline void decodeCameraSpace\(const float \*in, float \*out, int transfer, bool signedInput = false\)', r'inline void decodeCameraSpace(thread const float *in, thread float *out, int transfer, bool signedInput = false)'),
    (r'inline void encodeTimeline\(const float \*rgb, float \*out, int output\)', r'inline void encodeTimeline(thread const float *rgb, thread float *out, int output)'),
    (r'inline void convertAP0\(float \*rgb, bool inverse\)', r'inline void convertAP0(thread float *rgb, bool inverse)'),
    (r'inline void decodeWorking\(float \*rgb, int mode\)', r'inline void decodeWorking(thread float *rgb, int mode)'),
    (r'inline void encodeWorking\(float \*rgb, int mode\)', r'inline void encodeWorking(thread float *rgb, int mode)'),
    (r'inline void decodeTransfer\(const float \*in, float \*out, int n, int transfer\)', r'inline void decodeTransfer(thread const float *in, thread float *out, int n, int transfer)'),
    (r'inline void srgbToLinear\(const float \*in, float \*out, int n\)', r'inline void srgbToLinear(thread const float *in, thread float *out, int n)'),
    (r'inline float unpackChan\(const char \*row, int i, int depth\)', r'inline float unpackChan(thread const char *row, int i, int depth)'),
    (r'inline void packChan\(char \*row, int i, int depth, float v\)', r'inline void packChan(thread char *row, int i, int depth, float v)'),
]

for pattern, repl in fixes:
    code = re.sub(pattern, repl, code)

# Fix renderPixel separately with DOTALL flag for multi-line matching
code = re.sub(
    r'inline void renderPixel\(const FilmStock &s, const Calibration &c, const Params &p,\s*float linR, float linG, float linB, int px, int py,\s*float \*out, float \*sourceOut = nullptr\)',
    r'inline void renderPixel(constant FilmStock &s, constant Calibration &c, constant Params &p, float linR, float linG, float linB, int px, int py, thread float *out, thread float *sourceOut)',
    code,
    flags=re.DOTALL
)

# Comment out CPU-only functions
code = re.sub(r'inline void finishFrame\(std::vector<float> &rgb, int h, int w, const Params &p, const FilmStock &s, const std::vector<float> \*source = nullptr, bool display = true\)', r'// finishFrame not used in Metal (CPU only)', code)
code = re.sub(r'inline void blurPlane\(std::vector<float> &buf, int h, int w, float sigma\)', r'// blurPlane not used in Metal (CPU only)', code)
code = re.sub(r'inline void halation\(std::vector<float> &rgb, int h, int w, float amount, float threshold', r'// halation not used in Metal (CPU only)', code)
code = re.sub(r'inline void applyMtf\(std::vector<float> &rgb, int h, int w, float acutance, float softness', r'// applyMtf not used in Metal (CPU only)', code)

# Remove the commented-out CPU functions entirely
code = re.sub(r'// finishFrame not used in Metal \(CPU only\).*?(?=\ninline |\nkernel |\nstruct |\nconstant |\Z)', '', code, flags=re.DOTALL)
code = re.sub(r'// blurPlane not used in Metal \(CPU only\).*?(?=\ninline |\nkernel |\nstruct |\nconstant |\Z)', '', code, flags=re.DOTALL)
code = re.sub(r'// halation not used in Metal \(CPU only\).*?(?=\ninline |\nkernel |\nstruct |\nconstant |\Z)', '', code, flags=re.DOTALL)
code = re.sub(r'// applyMtf not used in Metal \(CPU only\).*?(?=\ninline |\nkernel |\nstruct |\nconstant |\Z)', '', code, flags=re.DOTALL)

# Fix cbrt -> pow issue
code = code.replace('pow(<U+0001>, 1.0/3.0)', 'pow(red * green * blue, 1.0/3.0)')

# Fix kCapture - need to ensure it's defined. Check if it's in the code.
# kCapture should come from stocks_generated.h or dns_tables.h

with open(shader_file, 'w') as f:
    f.write(code)

print("Post-processing done")
