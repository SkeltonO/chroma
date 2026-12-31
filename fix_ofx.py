# Read the file
with open('ofx/src/filmlab_ofx.cpp', 'r') as f:
    content = f.read()

# Find the target location - current version has 8 modes
old = '''    if (gDepth>0) {
        defineGauge(set, P_TEX_FORMAT, "Film format");
        defineChoice(set, P_MODE, "Rendering mode", split ? 5 : 8,
                     (const char *[]){"Neg to Print", "Scanned Negative", "Print Only",
                                      "Digital Look", "Technicolor 3-strip (estimated)",
                                      "Technicolor 2-strip (estimated)", "Process III / six-band (model)", "Process IV / six-band (model)"});
    }
    if (split)
        defineChoice(set, P_SPLIT_PROCESS, "Process (match both nodes)", 3,
                     (const char *[]){"Film stock", "Process III / two records (model)", "Process IV / three records (model)"});
    defineChoice(set, P_PRINT_STOCK, "Print / paper", std::size(kPrintMenu), kPrintMenu);'''

new = '''    if (gDepth>0) {
        defineGauge(set, P_TEX_FORMAT, "Film format");
        defineChoice(set, P_MODE, "Rendering mode", split ? 5 : 8,
                     (const char *[]){"Neg to Print", "Scanned Negative", "Print Only",
                                      "Digital Look", "Technicolor 3-strip (estimated)",
                                      "Technicolor 2-strip (estimated)", "Process III / six-band (model)", "Process IV / six-band (model)"});
        // Transfer block (Process III/IV)
        defineDouble(set,recordIds[0],"Red record (stops)",0,-2,2,.01);
        defineDouble(set,recordIds[1],"Green / blue-green record (stops)",0,-2,2,.01);
        defineDouble(set,recordIds[2],"Blue record (stops)",0,-2,2,.01);
        defineDouble(set,P_TRANSFER_DENSITY,"Transfer density (log10)",0,-.5,.5,.01);
        defineDouble(set,P_TRANSFER_CHROMA,"Transfer chroma",1,0,2,.01);
        // Advanced dye transfer controls (Process III/IV only, Lab depth)
        defineDouble(set, P_RECORD_SEPARATION, "Record separation", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_RECORD_CONTRAST_R, "Record contrast R", 1.0, 0.2, 3.0, 0.01);
        defineDouble(set, P_RECORD_CONTRAST_G, "Record contrast G", 1.0, 0.2, 3.0, 0.01);
        defineDouble(set, P_RECORD_CONTRAST_B, "Record contrast B", 1.0, 0.2, 3.0, 0.01);
        defineDouble(set, P_DYE_PURITY, "Dye purity", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_DENSITY_SATURATION, "Density saturation", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_SHADOW_SEPARATION, "Shadow separation", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_HIGHLIGHT_COMPRESSION, "Highlight compression", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_NEUTRAL_LOCK, "Neutral lock", 0.0, 0.0, 1.0, 0.01);
        defineDouble(set, P_PRINT_DENSITY_TRIM_R, "Print density trim R (stops)", 0.0, -1.0, 1.0, 0.01);
        defineDouble(set, P_PRINT_DENSITY_TRIM_G, "Print density trim G (stops)", 0.0, -1.0, 1.0, 0.01);
        defineDouble(set, P_PRINT_DENSITY_TRIM_B, "Print density trim B (stops)", 0.0, -1.0, 1.0, 0.01);
        defineDouble(set, P_GAMUT_CONTAIN, "Gamut containment", 0.0, 0.0, 1.0, 0.01);
    }
    if (split)
        defineChoice(set, P_SPLIT_PROCESS, "Process (match both nodes)", 3,
                     (const char *[]){"Film stock", "Process III / two records (model)", "Process IV / three records (model)"});
    defineChoice(set, P_PRINT_STOCK, "Print / paper", std::size(kPrintMenu), kPrintMenu);'''

if old in content:
    content = content.replace(old, new)
    with open('ofx/src/filmlab_ofx.cpp', 'w') as f:
        f.write(content)
    print("Replacement successful!")
else:
    print("Old string not found!")
    # Debug: find the actual text
    idx = content.find('if (gDepth>0) {')
    if idx >= 0:
        print("Found at index:", idx)
        print("Context:")
        print(content[idx:idx+800])
