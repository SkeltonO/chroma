"""Build docs/FilmLab-Guide.pdf.

Run by ./build.sh. tools/guide_figs.py refreshes the plates. The PDF writer is in filmlab/pdfwrite.py.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pathlib import Path
from filmlab import __version__, pdfwrite  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "FilmLab-Guide.pdf")

LABELS = {
    "look": ("SOURCE", "50% MIX", "100% MIX"),
    "stocks": ("500T / 2383", "PORTRA 400", "HP5"),
    "push": ("PULL  -1", "NORMAL", "PUSH  +1"),
    "bleach": ("NORMAL", "NEGATIVE  80%", "BOTH  80%"),
    "colour": ("STOCK", "SATURATION  0.5", "EXPANSION  0.6"),
    "lookdev": ("BASE", "SPLIT TONE", "SOFT CONTRAST"),
    "stages": ("SOURCE", "DENSITY PREVIEW", "PRINT"),
    "printer": ("POWER  -0.7", "POWER  0", "POWER  +0.7"),
    "halation": ("CLEAN", "HALATION", "HALATION + WRAP"),
}

BLOCKS = [
    ("cover", "cover"),
    ("page", None),
    ("h1", "Installation"),
    ("p", f"This guide covers CHROMA {__version__}. Open Resolve once to create its folders, then quit. Back up an existing CHROMA bundle before upgrading. Choose the installer for your system."),
    ("h2", "macOS"),
    ("p", "Open the universal .pkg on your startup disk. Click Continue, then Install. Authorize the installation while logged in as the person who uses Resolve."),
    ("h2", "Windows"),
    ("p", "Extract the Setup ZIP. Open setup.cmd, leave OpenFX selected and click Install. Approve the administrator prompt."),
    ("h2", "Linux"),
    ("p", "Extract the Setup archive and run ./setup.run. Choose Full installation. The graphical installer requires Zenity and sudo."),
    ("p", "Then quit and reopen DaVinci Resolve. OFX plugins are scanned only at launch, so a "
          "running Resolve will not see the bundle until it restarts. DCTLs appear after "
          "Project Settings > Colour Management > Refresh LUTs."),
    ("p", "You will find the plugin under OpenFX, in a folder called CHROMA. Nine effects are "
          "inside: Light, Studio, Lab, Lens, Look Development, Negative, Print, Diffusion and Negative Space."),
    ("h2", "Where the installer puts things"),
    ("mono", [
        "macOS    /Library/OFX/Plugins/FilmLab.ofx.bundle",
        "         ~/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT",
        "         ~/Library/Application Support/CHROMA  (guide, licence)",
        "",
        "Windows  C:\\Program Files\\Common Files\\OFX\\Plugins\\FilmLab.ofx.bundle",
        "         %APPDATA%\\Blackmagic Design\\DaVinci Resolve\\Support\\LUT",
        "         %LOCALAPPDATA%\\CHROMA  (guide, licence)",
        "",
        "Linux    /usr/OFX/Plugins/FilmLab.ofx.bundle",
        "         ~/.local/share/DaVinciResolve/LUT",
        "         ~/.local/share/CHROMA  (guide, licence)",
    ]),
    ("p", "If Resolve lives somewhere else, point FILMLAB_OFX_DIR, FILMLAB_LUT_DIR and "
          "FILMLAB_DATA_DIR at your folders before running the installer."),
    ("page", None),
    ("h1", "Choose a workflow"),
    ("p", "On the Color page, select a serial node and drag an effect from the CHROMA group onto it. Use Light, Studio or Lab for a complete look in one node. For individual stages, use Lens, Look Development, Negative and Print in that order. Skip either of the first two if you do not need it."),
    ("small", "Compare each strip from left to right at the same magnification. Lens and Look Development use approximate optical and colour models. Other examples use the CHROMA Python renderer."),
    ("h2", "CHROMA Light  /  Set the strength"),
    ("fig", "look"),
    ("caption", "Source, 50% Look amount and 100% Look amount. Check the shadow under the chin before committing to the stronger mix."),
    ("p", "For an sRGB source, choose Negative stock, then Print stock (still films have a fixed finish), and set Look amount to 100% while judging the exposure. Negative offers only negative stocks and Print only print stocks; pick each independently. The selectors group Cine, Photo, B&W and Old Cine families with readable names and a search filter, and every still finish is available in the editor. Reduce the amount to mix some of the source back in. For log footage use Studio with a matching input setting."),
    ("fig", "stocks"),
    ("caption", "Vision3 500T with Kodak 2383, Portra 400 and HP5. Compare the cheek highlights and the folds in the jacket."),
    ("p", "Use the same stock across a scene. Match individual shots with Exposure before changing contrast or texture. Bypass the node to check skin and shadow detail."),
    ("page", None),
    ("h1", "CHROMA Studio  /  Balance the shot"),
    ("p", "Start in Camera and Film. Match Input colour space to the incoming image. Choose the display target in Print and Output. Set Exposure first. Use Exposure compensation to adjust projected brightness after development. A one-stop increase doubles projected light before highlight handling."),
    ("fig", "push"),
    ("caption", "Development at -1, 0 and +1 stop. Watch the spacing of dark and light tones as contrast changes."),
    ("p", "Use push or pull to change the tonal separation. Compare midtones after each change. Use Print saturation to adjust colour intensity independently of the dye interaction."),
    ("h2", "CHROMA Lab  /  Shape the emulsion"),
    ("fig", "bleach"),
    ("caption", "Normal development, 80% negative bleach bypass, then 80% on both stages. The examples exaggerate the effect."),
    ("p", "Start with a small negative bleach adjustment. Change Silver tone only after deciding how much retained silver you want. Adjust one layer gamma at a time with a neutral ramp in view."),
    ("fig", "colour"),
    ("caption", "Stock settings, saturation at 0.5 and chroma expansion at 0.6. Each example starts from the same stock."),
    ("page", None),
    ("h1", "CHROMA Lens  /  Work from the edges"),
    ("p", "Place Lens before the film stages. Match its encoding to the incoming image. Reset to neutral and look for straight edges near the corners before adjusting distortion."),
    ("fig", "lens"),
    ("caption", "Clockwise from top left: original street, distortion with falloff, edge fringing with outer distortion, and a softer vignette with swirl."),
    ("p", "Start with one of 54 profiles. Use crop compensation to fit distorted corners. Defocus softens the centre too. Stretch the aperture for oval lights and use cat-eye compression near the edges. Aperture detail 0, 1 and 2 use 12, 24 and 48 samples."),
    ("h2", "CHROMA Diffusion  /  Optical FX"),
    ("p", "CHROMA Diffusion provides named optical filter presets with highlight emphasis, fine falloff, veil, and tint controls."),
    ("h2", "CHROMA Look Development  /  Separate tones"),
    ("fig", "lookdev"),
    ("caption", "Unchanged source grade, cooler shadows with warmer highlights, then lower contrast and saturation with added density. All three use the same film pairing."),
    ("p", "Preserve color blends channel contrast into luminance contrast. The contrast graph spans eight stops either side of the pivot. Low, mid and high sat shape chroma, while Split saturation targets brightness with Strength, Pivot and Lo vs Hi. Hue Focus targets higher saturation. Split adds Curve Start and End, Floor and Peak Divergence, Invert Sat Mask and Highlight Mode. Density groups the opposing colour axes with a master control beside Exposure."),
    ("p", "Match Working space to the clip. Enable switches bypass whole sections without losing trims. Reset restores one group. Negative masks select lows, positive masks select highs. Disable section curves, Show curve and Highlight mode before exporting. All three are rendered into the image."),
    ("page", None),
    ("h1", "CHROMA Negative  /  Develop the image"),
    ("p", "Add Negative and Print on consecutive serial nodes. Choose Vision3 500T on Negative and Kodak 2383 on Print. Match the Negative input setting to the upstream signal. Adjust exposure while viewing Print."),
    ("fig", "stages"),
    ("caption", "Source, simulated negative preview and final print. The middle panel visualises the negative. The actual OFX connection carries raw optical density in float RGB."),
    ("p", "Keep the link floating point. A display transform, LUT or ordinary grading node between the pair can clip or reinterpret density. Put scene corrections before Negative."),
    ("h2", "CHROMA Print  /  Time the print"),
    ("fig", "printer"),
    ("caption", "Printer power at -0.7, 0 and +0.7. More printer light produces a denser, darker print."),
    ("p", "Match Negative Calibration to any changes made upstream. Enable Gang printer points for a neutral trim. Turn it off to adjust one channel. Set Output colour space to the timeline space."),
    ("fig", "halation"),
    ("caption", "Negative halation off, strong halation, then added light wrap. Keep Use negative texture only enabled on Print to avoid a second texture pass."),
    ("page", None),
    ("h1", "Texture comparisons"),
    ("fig", "texture"),
    ("caption", "Top row: clean reference and grain. Bottom row: MTF shaping and optical diffusion. Inspect the dark gaps between signs and the edges of the lettering at full resolution."),
    ("p", "Balance colour with textures disabled. Add one process at a time. Check grain in motion and judge diffusion near small lights. For slower machines, use a reduced preview resolution while grading and return to Full for final inspection."),
    ("h2", "Fine adjustments"),
    ("p", "Drag Exposure within two stops of neutral for a first pass. Type a value for larger corrections. Use Printer power to finish the shot, then trim individual channels. Save a still before each pass and compare at full resolution."),
    ("h2", "Photographs"),
    ("small", "Pexels  /  Cover 33003462     Portrait 1681010     Street 1486222     Night 2506923"),
    ("small", "Find each original at pexels.com/photo/ followed by its number. The photographs are cropped and graded for this edition. They are excluded from the software licence."),
    ("page", None),
    ("h1", "Your presets and LUTs"),
    ("p", "Open Factory Looks & Presets and select a Workflow or Effect entry in Factory look. Negative Space uses file presets. For creative changes in Studio or Lab, use Factory look with Creative Only. On existing grades, check the saved settings before applying a workflow again."),
    ("p", "In any CHROMA effect, open Preset files and choose a file name. Save preset stores current settings in a .flpreset file. Load preset restores them on the same effect. Disable diagnostic charts and overlays before saving. Animation tracks stay in Resolve."),
    ("p", "Choose Export 33³ LUT for a colour-only .cube beside the preset. Use a fresh file name. Lens, Diffusion, grain, halation and other spatial effects require a preset. A combined film node is the simplest way to include spectral colour in one LUT."),
    ("p", "In the stock editor, Save preset keeps an editable look. Export JSON shares it. Download .cube writes a 17, 33 or 65 point colour transform to Downloads. The companion preview runs independently of Resolve."),
    ("page", None),
    ("h1", "Film Stock Editor"),
    ("p", "Studio, Lab, Negative and Print each carry an Open Film Stock Editor button. The editor "
          "opens on the stock pair already selected in that node, and a Print node opens on the "
          "Print tab, so you are never hunting for the stock you just picked."),
    ("p", "On macOS, leave Live stock checked to send stocks, curves, exposure and printer power to the launching CHROMA node. Use the active Clip or Timeline graph. Pause on the Color page with local scripting enabled for automatic refresh. Frame rendered confirms the node processed a frame. If the toolbar says Preview only, the editor was not launched from a CHROMA node and changes only the local still. If it says Node not responding, check that the launching node is on the active timeline and that Resolve has evaluated it. Windows and Linux use Copy master curves and paste into Master curves on the matching node."),
    ("fig", "editor"),
    ("caption", "Negative HD curve for Kodak Vision2 5218 500T. Each puck moves on two axes: the "
                "diagonal sets the value, the cross axis trims it. Drag and the photograph follows; "
                "release and it refines at full size."),
    ("p", "The chart is the editor. View switches between the Negative and the Print. Chart switches "
          "between the HD curve, Sensitivity and Dye. The B, G and R buttons choose which layer a "
          "curve edits, and Handles shows or hides the pucks. Hold Shift for fine movement. The "
          "sliders below the chart stay where you leave them, so a value you set by hand is not "
          "snapped back on the next redraw."),
    ("p", "Open still loads your own frame, or use the photograph the editor ships with. Split draws "
          "a handle across the preview: drag it to compare the graded image against the source. "
          "Preview toggles the grade on and off. Overview returns to the full curve set."),
    ("page", None),
    ("fig", "dye"),
    ("caption", "Print dye curves for Fuji Eterna-CP 3523XD. Yellow, magenta and cyan peak where the "
                "datasheet puts them. Height and shift are per layer."),
    ("p", "The preview renders locally on a still, independently of Resolve playback. On macOS "
          "with a linked node, Live stock updates that node; Copy master curves still transfers "
          "HD, sensitivity and dye edits manually to Master curves. Name the preset and Save "
          "preset to keep it. Export to Resolve writes a 33-point colour LUT: refresh LUTs, then "
          "apply it on a clean node. Grain and the optical effects stay separate, in the plugin. "
          "Python 3 with NumPy is required."),
    ("p", "The 1.1.0 catalogue holds 65 camera profiles, 27 prints and 74 photo finishes, with 29 "
          "presets. New finishes include Portra 800 Push 1 and Push 2, Verita 200D, Fujifilm C200, "
          "X-Tra 400, Kodak Ektachrome 100, Violet Shift, Kodak Kodachrome 100, Fuji Velvet 100, Fuji "
          "Chrome 100F, Eastman XX / Kodak 2302, Fuji Eterna 8563 250D and Ilford Ilfobrom Galerie "
          "FB 1K. The expanded CHROMA approximations cover FilmBox, Genesis and PhotoChemist "
          "names and are independently modelled, not measured copies. The editor says so where "
          "the curves are an RGB projection rather than a nine-sample fit."),
    ("h2", "Natural v1 · optional SDR rendering"),
    ("p", "Enable Natural v1 under Digital Negative Space and Texture. For a split pair enable "
          "it on both nodes. DNS is independent. Natural keeps signed camera coordinates during "
          "decoding and rolls highlights into display white. Explicit linear, AP1, DWG and AP0 "
          "outputs skip that shoulder for downstream viewing. Leave Natural off for legacy grades."),
    ("h2", "Limits worth knowing"),
    ("p", "The preview is a still, not your clip: it does not follow the Resolve viewer, so judge "
          "the curve on a frame you choose rather than on the shot you are grading. Wavelength "
          "edits project nine spectral samples back into RGB, which is why the editor marks them "
          "approximate. A 33-point LUT carries tone and colour only, so grain, halation, MTF and "
          "diffusion stay in the plugin node, where they belong."),
    ("page", None),
    ("h1", "Exposure and timing"),
    ("h2", "Printer power and printer points"),
    ("p", "Printer power is the whole print light: more power activates the print stock harder, so "
          "the image prints denser and darker, and less gives a thinner, more faded print. The "
          "per-channel printer points are trims on it, which is how a printer works: one lamp, three "
          "timing lights."),
    ("p", "25 is neutral. One point is 1/12 of a stop. The direction feels backwards until you "
          "remember what the printer does: more light means more print exposure, so a HIGHER "
          "number prints DARKER. Lower a light to print brighter."),
    ("p", "Calibration is a separate offset that rides on top. Balance a stock once with "
          "calibration and your grading points stay free for timing."),
    ("h2", "Push and pull"),
    ("p", "Development in stops. Pushing steepens the straight line, raises the ceiling and lifts "
          "the base fog, because that is what more time in the developer does."),
    ("h2", "Bleach bypass"),
    ("p", "Retained silver replaces dye, so the three layers pull toward a common density and the "
          "image goes neutral and firm. Silver tone tints that retained silver warm or cool. The print "
          "has its own bleach bypass, because real labs bleached both stages and the print's silver is "
          "a different look from the negative's."),
    ("h2", "Halation, on each side of the film"),
    ("p", "Light scatters in the base and re-exposes the emulsion around a highlight. Red carries "
          "furthest because it penetrates deepest. The weights let you change that balance; the "
          "threshold keeps small speculars clean."),
    ("p", "The negative and the print each carry their own bleed, grain and MTF, because a print is "
          "a second emulsion: it blurs, it grains, and it blooms once more. Sync neg/print gangs "
          "them, so one texture set is applied in the negative and the print block mirrors it. Turn "
          "Sync off to give the print its own, which is what doubles the texture the way a real "
          "negative-plus-print does."),
    ("h2", "Light wrap"),
    ("p", "A second, wider glow with its own tint, separate from halation: it reads as light wrapping "
          "around an edge rather than bleeding through the base. Off by default, because it is a lens "
          "and gate effect, not something every look wants."),
    ("h2", "MTF"),
    ("p", "Real film does not just lose sharpness at high frequencies; it overshoots in the mid "
          "frequencies first, which is what gives an edge its bite. Acutance is that overshoot, "
          "softness is the roll-off. Both act on luminance, so they cannot invent colour."),
    ("h2", "Diffusion"),
    ("p", "Optical diffusion is a mist filter, not emulsion: a wide neutral blur mixed back over the "
          "frame. It lifts the blacks and softens local contrast evenly, and it is the stage to reach "
          "for when a print feels too crisp. Halation is the other one, and they are not the same "
          "thing: halation is light scattered in the base, weighted toward red and driven by bright "
          "areas, while diffusion acts on everything and carries no colour of its own. It runs on the "
          "digital path too, because a mist filter exists whether or not there is film."),
    ("h2", "Digital Negative Space"),
    ("p", "Enable the 81-band process on a combined node or on both Negative and Print. Keep the two nodes adjacent. The negative sends grey-relative densities to Print. Dye separation compensates colour overlap. Use a display transform after ACES2065-1 output. Turn reference charts off before delivery."),
    ("p", "Use Resolve frame captures a graded still for local preview. Save preset keeps your editable look. Export JSON writes a portable copy in Downloads. Import JSON restores it. Copy master curves transfers HD, sensitivity and dye adjustments. Paste into Master curves on the matching node. The companion LUT omits the OFX spectral process."),
    ("h2", "The Stock Lab"),
    ("p", "Six controls in Studio and Lab reshape the stock you picked, against the datasheet fit it "
          "was built from: toe softness, shoulder softness and base density, once for the negative and "
          "once for the print. The fit is 1.0 and 0.0; higher toe holds shadow detail longer, higher "
          "shoulder holds highlights before the ceiling, and base density moves the floor the image is "
          "printed from. The calibration re-solves with them, so mid-grey stays where the stock put it."),
    ("p", "This is the shape half of a film stock editor, and it is the half that needs no "
          "explanation: drag a toe and watch the shadows open. The Film Stock Editor’s Sensitivity "
          "and Dye tabs go further, redrawing three response lobes across 400-720 nm in 40 nm "
          "steps. Those lobes are illustrative and the edits are projected back into RGB against "
          "a fixed three-channel basis, so they behave like a spectral re-solve without being "
          "one. The stock’s own calibration, the part that came from its datasheet, stays exactly "
          "where the fit put it."),
    ("h2", "Two paths: photochemical and digital"),
    ("p", "Neg to Print runs the film chain. Digital Look skips it entirely: exposure, white balance, "
          "camera filter and input conditioning still apply, then a digital contrast about a pivot, "
          "chroma expansion, blue vs yellow, black point and the soft highlight roll-off shape the "
          "light directly. No grain, no halation, no MTF, because those are film properties and this "
          "path is not pretending to be film. Use it when the brief is a clean grade rather than a "
          "stock, or as the digitally-graded middle of a film sandwich."),
    ("h2", "Processing mode and the camera filter"),
    ("p", "Neg to Print runs the whole chain. Scanned Negative stops at the developed "
          "negative, which is the fastest way to see what the stock is actually doing. "
          "Print Only treats the input as an already-scanned negative, so the plugin "
          "matches the by-stage DCTLs."),
    ("p", "The camera filter sits in front of the film, before exposure, because that is "
          "where a real filter sits. Drop a tungsten stock into daylight and pick 85; "
          "there is no need to rebalance in a second node."),
    ("h2", "Printer calibration and the lamp ceiling"),
    ("p", "One white lamp is split into three valves. The ceiling is how far a valve can open before "
          "its light rolls back toward white: a hard trim with the lamp pinned goes pale instead of "
          "clipping to a colour, and the softness sets how early that roll starts. 50 points is full "
          "open, 25 pins the valve at neutral."),
    ("p", "Turn on the mid-grey test pattern, read the centre band on a waveform, and move "
          "the R/G/B calibration until it is neutral. Calibration rides outside your "
          "grading printer points, so balancing a stock costs you nothing."),
    ("h2", "Black point and blue vs yellow"),
    ("p", "Two controls worth knowing. Black point lifts or crushes the floor. Blue vs "
          "yellow moves the whole image along the single axis white balance is judged on, "
          "which is quicker than three channel gains."),
    ("h2", "Input conditioning"),
    ("p", "Maps the scene's stops into the stock's usable window before exposure. A 16-stop "
          "capture compressed into a 6-stop stock keeps its highlights on the curve instead of "
          "crashing through the shoulder."),
    ("p", "Saturation awareness decides how that compression treats colour. At 0 every layer is "
          "stretched by its own factor, which flattens saturated colour as the range squeezes; at "
          "1 the luminance is rescaled and each channel keeps its ratio to it, so a red stays as "
          "red as it was."),
    ("rule", None),

    ("h1", "Colour management"),
    ("p", "The engine works in scene-linear light with mid-grey at 0.18."),
    ("mono", [
        "Resolve, OFX     choose Scene-linear for linear Rec.709 input",
        "                 choose sRGB for sRGB input",
        "DCTL             always scene-linear in and out",
        "CLI              images arrive sRGB, converted on the way in and out",
    ]),
    ("p", "In Light, Studio, Lab or Print, set Output colour space to the next node. For a DaVinci Wide Gamut timeline choose DaVinci Intermediate / Wide Gamut. For ACEScct choose ACEScct / AP1. For a direct SDR 2.4 display choose Rec.709 Gamma 2.4. Remove only the matching output CST. Legacy preserves existing grades."),
    ("rule", None),

    ("page", None),
    ("h1", "The DCTL folders"),
    ("p", "Two sets ship, for two different workflows."),
    ("h2", "By stock"),
    ("p", "One node, whole look. The filename is the stock: portra400, vision3_500t, hp5, and so "
          "on. Each carries live sliders for exposure, printer lights, saturation, bleach, look "
          "amount, grain and seed."),
    ("h2", "By stage"),
    ("mono", [
        "FilmLab_NEG     scene-linear -> negative density (0..1 = density / 4)",
        "FilmLab_PRINT   negative density -> scene-linear",
        "FilmLab_GRAIN   scene-linear -> scene-linear, with grain",
    ]),
    ("p", "NEG and PRINT are a matched pair. Place NEG, then PRINT, and you can grade between "
          "them. The negative carries no print timing, so mid-grey is trimmed with the printer "
          "lights, which is exactly what a real printer does."),
    ("p", "That is a working chain, not a calibrated one. For an exact render that matches the "
          "engine, use a by-stock DCTL or the OFX plugin."),
    ("p", "There is no halation DCTL on purpose. A shader reads one pixel and cannot see its "
          "neighbours, so a halation shader would have to fake the spread. For the same reason the "
          "DCTLs carry the negative's texture only: the print's bleed and MTF need a whole frame, "
          "which is what the OFX plugin's second pass is for."),
    ("rule", None),

    ("page", None),
    ("h1", "Troubleshooting"),
    ("h2", "The plugin is not in the menu"),
    ("p", "Resolve scans OpenFX only at launch. Quit it fully and reopen. Check the bundle is at "
          "/Library/OFX/Plugins and that its binary is a Mach-O bundle, not a dylib."),
    ("h2", "The image did not change"),
    ("p", "Check the stock is not already neutral for that plate, and that halation and grain are "
          "enabled. On a linear timeline, confirm Input is scene-linear matches your timeline."),
    ("h2", "Everything looks washed out"),
    ("p", "That is almost always a colour management mismatch. If the timeline is linear and the "
          "plugin is treating the input as sRGB, mid-grey lands in the wrong place."),
    ("h2", "Grain looks like video noise"),
    ("p", "Too much amount. Back off toward 0.1 to 0.3 and raise the density response so the "
          "grain sits in the mid-tones instead of crawling through the blacks."),
    ("rule", None),

    ("h1", "Where the numbers come from"),
    ("p", "Every stock is built on a manufacturer datasheet. Three of them are FITTED to the "
          "published characteristic curve - Portra 400, Portra 160 and Ektar 100, at 0.002 to "
          "0.005 density RMSE. The rest are modelled within the published family, with the "
          "publication named, because no curve was digitised for that exact stock."),
    ("p", "Run filmlab sources to print the table, or read reference/SOURCES.md, which maps "
          "every calibrated value to the document it came from. A test fails if a stock is "
          "added without a source."),
    ("p", "Two numbers do most of the work. Stills print on paper, so mid-grey is a paper density "
          "of 0.82. Cinema prints on film for projection, so mid-grey is 1.06, because the LAD "
          "patch prints to a neutral 1.0 visual density. That single difference is why a Vision3 "
          "look does not resemble a Portra look before anyone touches a colour wheel."),
    ("p", "Kodak, Portra, Ektar, Gold, Vision and Vision3 are trademarks of Eastman Kodak "
          "Company. Fujicolor, Pro 400H and Eterna are trademarks of Fujifilm. HP5 is a trademark "
          "of Harman Technology. Names identify which document a value came from. This project is "
          "not affiliated with, endorsed by, or licensed by any of them."),
]


PLATE_MAX_HEIGHT = {"editor": 340.0, "dye": 320.0}


def main():
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    figures = {}
    for path in Path(ROOT, "docs/plates").glob("*.jpg"):
        key, width, height = path.stem.split("-")
        figures[key] = {"jpeg": path.read_bytes(), "w": int(width), "h": int(height)}
        if key in PLATE_MAX_HEIGHT:
            figures[key]["max_height"] = PLATE_MAX_HEIGHT[key]
    blocks = [("image", dict(figures[value], labels=LABELS.get(value), cover=kind == "cover"))
              if kind in ("fig", "cover") else (kind, value) for kind, value in BLOCKS]
    pdfwrite.write_pdf(OUT, blocks, title=f"CHROMA v1  /  {__version__}")
    size = os.path.getsize(OUT)
    print(f"  {OUT} ({size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
