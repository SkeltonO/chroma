// FilmLab for Premiere Pro / After Effects (Adobe Effect SDK).
//
// Premiere cannot host OFX, so this is the only parametric path into it: a
// PF_Effect plugin built against Adobe's SDK. It shares ofx/src/filmlab_core.h
// with the Resolve plugin, so the pixels are the same by construction.
//
// STATUS: this file has NOT been compiled or run in this repository. It needs
// two things that are not installed here:
//   1. A full Xcode install (the Command Line Tools alone cannot link a
//      .plugin bundle against the Adobe frameworks).
//   2. The Adobe Effect SDK headers, which are licensed and cannot be vendored.
//
// Everything above the render callback is standard Adobe boilerplate; the
// render callback is ten lines of glue around renderPixel(). The risk of it
// being subtly wrong is in the host plumbing, not the maths — which is why the
// maths lives in a header that is tested independently.
//
// Effect IDs here are deliberately generic; change them to your own reverse-DNS
// prefix before shipping.

#include <cstring>

#include "AE_Effect.h"
#include "AE_EffectCB.h"
#include "AE_EffectCBSuites.h"
#include "AE_Macros.h"
#include "AE_EffectSuites.h"
#include "AE_EffectUI.h"
#include "Param_Utils.h"
#include "Smart_Utils.h"

#include "filmlab_core.h"

#define FILMLAB_NAME "FilmLab"
#define FILMLAB_MATCH "FilmLab"
#define FILMLAB_DESCRIPTION "Photochemical film chain: negative, print, halation, grain."
#define FILMLAB_MAJOR 1
#define FILMLAB_MINOR 0
#define FILMLAB_BUG 0

// ---------------------------------------------------------------- parameters

enum {
    FILMLAB_INPUT = 0,
    FILMLAB_STOCK,
    FILMLAB_PRESET,
    FILMLAB_EXPOSURE,
    FILMLAB_PUSH,
    FILMLAB_CONTRAST,
    FILMLAB_PRINTER_R,
    FILMLAB_PRINTER_G,
    FILMLAB_PRINTER_B,
    FILMLAB_BLEACH,
    FILMLAB_SATURATION,
    FILMLAB_AMOUNT,
    FILMLAB_HALATION_ON,
    FILMLAB_HALATION_AMOUNT,
    FILMLAB_HALATION_RADIUS,
    FILMLAB_HALATION_THRESHOLD,
    FILMLAB_GRAIN_ON,
    FILMLAB_GRAIN_AMOUNT,
    FILMLAB_GRAIN_SIZE,
    FILMLAB_SEED,
    FILMLAB_LINEAR_INPUT,
    FILMLAB_NUM_PARAMS
};

// The stock list is generated from filmlab/stocks.py by tools/gen_stocks.py,
// the same table the OFX build uses.
static PF_Err StockNames(char *names, int count) {
    for (int i = 0; i < count && i < kStockCount; ++i)
        std::strncpy(names + i * 64, kStocks[i].label, 63);
    return PF_Err_NONE;
}

static PF_Err
ParamsSetup(PF_Err (*cb)(const PF_InData *, PF_ParamDef *, PF_ParamDef *),
            const PF_InData *in_data, PF_OutData *out_data)
{
    PF_ParamDef def;
    PF_Err err = PF_Err_NONE;

    AEFX_CLR_STRUCT(def);
    for (int i = 0; i < FILMLAB_NUM_PARAMS; ++i) {
        AEFX_CLR_STRUCT(def);
        def.flags = PF_ParamFlag_SUPERVISE;
        switch (i) {
        case FILMLAB_STOCK:
            PF_ADD_POPUP("Negative / print", kStockCount, 1, "stock", FILMLAB_STOCK);
            break;
        case FILMLAB_PRESET:
            PF_ADD_POPUP("Preset", kPresetCount, 1, "preset", FILMLAB_PRESET);
            break;
        case FILMLAB_EXPOSURE:
            PF_ADD_FLOAT_SLIDERX("Exposure (stops)", -4, 4, -4, 4, 0, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_EXPOSURE);
            break;
        case FILMLAB_PUSH:
            PF_ADD_FLOAT_SLIDERX("Push / pull (stops)", -3, 3, -3, 3, 0, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_PUSH);
            break;
        case FILMLAB_CONTRAST:
            PF_ADD_FLOAT_SLIDERX("Print contrast", 0.4, 2.0, 0.4, 2.0, 1.0, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_CONTRAST);
            break;
        case FILMLAB_PRINTER_R:
            PF_ADD_FLOAT_SLIDERX("Printer R", -2, 2, -2, 2, 0, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_PRINTER_R);
            break;
        case FILMLAB_PRINTER_G:
            PF_ADD_FLOAT_SLIDERX("Printer G", -2, 2, -2, 2, 0, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_PRINTER_G);
            break;
        case FILMLAB_PRINTER_B:
            PF_ADD_FLOAT_SLIDERX("Printer B", -2, 2, -2, 2, 0, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_PRINTER_B);
            break;
        case FILMLAB_BLEACH:
            PF_ADD_FLOAT_SLIDERX("Bleach bypass", 0, 1, 0, 1, 0, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_BLEACH);
            break;
        case FILMLAB_SATURATION:
            PF_ADD_FLOAT_SLIDERX("Dye saturation", 0, 2, 0, 2, 1.0, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_SATURATION);
            break;
        case FILMLAB_AMOUNT:
            PF_ADD_FLOAT_SLIDERX("Look amount", 0, 1, 0, 1, 1.0, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_AMOUNT);
            break;
        case FILMLAB_HALATION_ON:
            PF_ADD_CHECKBOX("Halation on", "", TRUE, 0, FILMLAB_HALATION_ON);
            break;
        case FILMLAB_HALATION_AMOUNT:
            PF_ADD_FLOAT_SLIDERX("Halation amount", 0, 1.5, 0, 1.5, 0.3, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_HALATION_AMOUNT);
            break;
        case FILMLAB_HALATION_RADIUS:
            PF_ADD_FLOAT_SLIDERX("Halation radius (px)", 0, 60, 0, 60, 9, 1,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_HALATION_RADIUS);
            break;
        case FILMLAB_HALATION_THRESHOLD:
            PF_ADD_FLOAT_SLIDERX("Halation threshold", 0, 2, 0, 2, 0.55, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_HALATION_THRESHOLD);
            break;
        case FILMLAB_GRAIN_ON:
            PF_ADD_CHECKBOX("Grain on", "", TRUE, 0, FILMLAB_GRAIN_ON);
            break;
        case FILMLAB_GRAIN_AMOUNT:
            PF_ADD_FLOAT_SLIDERX("Grain amount", 0, 1, 0, 1, 0.2, 2,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_GRAIN_AMOUNT);
            break;
        case FILMLAB_GRAIN_SIZE:
            PF_ADD_FLOAT_SLIDERX("Grain size", 0, 8, 0, 8, 0.8, 1,
                                 PF_ValueDisplayFlag_NONE, 0, FILMLAB_GRAIN_SIZE);
            break;
        case FILMLAB_SEED:
            PF_ADD_SLIDER("Seed", 0, 999, 0, 999, 0, FILMLAB_SEED);
            break;
        case FILMLAB_LINEAR_INPUT:
            PF_ADD_CHECKBOX("Input is scene-linear", "", FALSE, 0, FILMLAB_LINEAR_INPUT);
            break;
        default:
            break;
        }
    }

    out_data->num_params = FILMLAB_NUM_PARAMS;
    return err;
}

// ---------------------------------------------------------------- render

static PF_Err
Render(const PF_InData *in_data, PF_OutData *out_data, PF_ParamDef *params[],
       PF_LayerDef *output)
{
    PF_Err err = PF_Err_NONE;

    int stock = params[FILMLAB_STOCK]->u.pd.value - 1;
    if (stock < 0 || stock >= kStockCount) stock = 0;
    const FilmStock &film = kStocks[stock];

    auto p = filmlab::defaultParams();
    p.exposure = (float)params[FILMLAB_EXPOSURE]->u.fs_d.value;
    p.push = (float)params[FILMLAB_PUSH]->u.fs_d.value;
    p.contrast = (float)params[FILMLAB_CONTRAST]->u.fs_d.value;
    p.printer[0] = (float)params[FILMLAB_PRINTER_R]->u.fs_d.value;
    p.printer[1] = (float)params[FILMLAB_PRINTER_G]->u.fs_d.value;
    p.printer[2] = (float)params[FILMLAB_PRINTER_B]->u.fs_d.value;
    p.bleach = (float)params[FILMLAB_BLEACH]->u.fs_d.value;
    p.saturation = (float)params[FILMLAB_SATURATION]->u.fs_d.value;
    p.amount = (float)params[FILMLAB_AMOUNT]->u.fs_d.value;
    p.grain = params[FILMLAB_GRAIN_ON]->u.bd.value ? (float)params[FILMLAB_GRAIN_AMOUNT]->u.fs_d.value : 0.0f;
    p.grainSize = (float)params[FILMLAB_GRAIN_SIZE]->u.fs_d.value;
    p.seed = params[FILMLAB_SEED]->u.sd.value;
    p.wb[0] = p.wb[1] = p.wb[2] = 1.0f;
    p.printBalance[0] = p.printBalance[1] = p.printBalance[2] = 0.0f;
    const bool linear = params[FILMLAB_LINEAR_INPUT]->u.bd.value != 0;
    const bool halationOn = params[FILMLAB_HALATION_ON]->u.bd.value != 0;

    const filmlab::Calibration cal = filmlab::calibrate(film, p.contrast, p.push);

    const PF_EffectWorld *src = &params[FILMLAB_INPUT]->u.ld;
    const int width = output->width;
    const int height = output->height;

    // whole-frame buffer, because halation needs neighbours
    std::vector<float> buf((size_t)width * height * 3);
    PF_Err cbErr = PF_Err_NONE;
    for (int y = 0; y < height; ++y) {
        const PF_PixelFloat *row = (const PF_PixelFloat *)((const char *)src->data + (size_t)y * src->rowbytes);
        for (int x = 0; x < width; ++x) {
            float rgb[3] = {row[x].red, row[x].green, row[x].blue};
            if (!linear) filmlab::srgbToLinear(rgb, rgb, 3);
            const size_t o = ((size_t)y * width + x) * 3;
            buf[o] = rgb[0];
            buf[o + 1] = rgb[1];
            buf[o + 2] = rgb[2];
        }
    }

    filmlab::halation(buf, height, width,
                      halationOn ? (float)params[FILMLAB_HALATION_AMOUNT]->u.fs_d.value : 0.0f,
                      (float)params[FILMLAB_HALATION_THRESHOLD]->u.fs_d.value,
                      (float)params[FILMLAB_HALATION_RADIUS]->u.fs_d.value,
                      film.monochrome != 0);

    std::vector<float> source(p.amount < 1.f ? buf.size() : 0);
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            const size_t i = (size_t(y) * width + x) * 3;
            float *q = buf.data() + i;
            filmlab::renderPixel(film, cal, p, q[0], q[1], q[2], x, y, q,
                                 source.empty() ? nullptr : source.data() + i);
        }
    }
    filmlab::finishFrame(buf, height, width, p, film, &source, !linear);
    for (int y = 0; y < height; ++y) {
        auto *row = (PF_PixelFloat *)((char *)output->data + (size_t)y * output->rowbytes);
        const auto *in = (const PF_PixelFloat *)((const char *)src->data + (size_t)y * src->rowbytes);
        for (int x = 0; x < width; ++x) {
            const float *q = buf.data() + (size_t(y) * width + x) * 3;
            row[x].red = q[0];
            row[x].green = q[1];
            row[x].blue = q[2];
            row[x].alpha = in[x].alpha;
        }
    }

    return err;
}

// ---------------------------------------------------------------- entry

static PF_Err
EffectMain(PF_Cmd cmd, PF_InData *in_data, PF_OutData *out_data, PF_ParamDef *params[],
           PF_LayerDef *output, void *extra)
{
    PF_Err err = PF_Err_NONE;

    switch (cmd) {
    case PF_Cmd_ABOUT:
        PF_SPRINTF(out_data->return_msg, "%s %d.%d\r%s", FILMLAB_NAME, FILMLAB_MAJOR,
                   FILMLAB_MINOR, FILMLAB_DESCRIPTION);
        break;

    case PF_Cmd_GLOBAL_SETUP:
        out_data->my_version = PF_VERSION(FILMLAB_MAJOR, FILMLAB_MINOR, FILMLAB_BUG,
                                          PF_Stage_DEVELOP, FILMLAB_MAJOR, FILMLAB_MINOR, FILMLAB_BUG);
        out_data->out_flags = PF_OutFlag_DEEP_COLOR_AWARE | PF_OutFlag_USE_OUTPUT_EXTENT;
        out_data->out_flags2 = PF_OutFlag2_FLOAT_COLOR_AWARE | PF_OutFlag2_SUPPORTS_SMART_RENDER |
                               PF_OutFlag2_SUPPORTS_THREADED_RENDERING;
        break;

    case PF_Cmd_PARAMS_SETUP:
        err = ParamsSetup(PF_ADD_PARAM, in_data, out_data);
        break;

    case PF_Cmd_RENDER:
        err = Render(in_data, out_data, params, output);
        break;

    default:
        break;
    }
    return err;
}
