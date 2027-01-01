#!/usr/bin/env python3
"""
Extract CPU dye transfer helpers and generate Metal-compatible versions.
"""
import re

# Read CPU headers
dye_transfer = open('ofx/src/dye_transfer.h').read()
dye_transfer_filmlab = open('ofx/src/dye_transfer_filmlab.h').read()

def extract_namespace(text, namespace, end_marker=None):
    """Extract content from a namespace."""
    start = text.find(f'namespace {namespace} {{')
    if start == -1:
        return ''
    start = text.find('{', start) + 1
    if end_marker:
        end = text.find(end_marker, start)
        if end == -1:
            end = len(text)
    else:
        # Find matching closing brace
        depth = 1
        end = start
        while depth > 0 and end < len(text):
            if text[end] == '{':
                depth += 1
            elif text[end] == '}':
                depth -= 1
            end += 1
    return text[start:end]

def transform_to_metal(text):
    """Transform C++ template code to Metal-compatible float code."""
    # Remove template declarations
    text = re.sub(r'template\s*<class\s+[^>]*>\s*', '', text)
    text = re.sub(r'template\s*<typename\s+[^>]*>\s*', '', text)
    text = re.sub(r'\bT\b', 'float', text)
    text = re.sub(r'\bU[1-4]\b', 'float', text)
    
    # Replace std:: with precise::
    text = text.replace('std::', 'precise::')
    
    # Replace cbrt with chromaCbrt
    text = re.sub(r'\bstd::cbrt\s*\(', 'chromaCbrt(', text)
    text = re.sub(r'\bcbrt\s*\(', 'chromaCbrt(', text)
    
    # Replace std::cbrt, std::exp, std::log, etc.
    for fn in ['exp', 'log', 'log2', 'exp2', 'pow', 'sqrt', 'sin', 'cos', 'tan', 
               'asin', 'acos', 'atan', 'atan2', 'sinh', 'cosh', 'tanh',
               'floor', 'ceil', 'fabs', 'fmod', 'max', 'min', 'clamp', 'abs',
               'cbrt', 'exp2f', 'log2f', 'logf', 'expf', 'sqrtf', 'powf',
               'sinf', 'cosf', 'tanf', 'asinf', 'acosf', 'atanf', 'atan2f',
               'floorf', 'ceilf', 'fabsf', 'fmodf', 'roundf', 'truncf', 'rintf']:
        text = re.sub(r'\bstd::' + fn + r'\b', f'precise::{fn}', text)
        text = re.sub(r'\b' + fn + r'f\b', fn, text)
    
    # Replace fmaxf/fminf with max/min
    text = text.replace('fmaxf(', 'max(').replace('fminf(', 'min(')
    text = text.replace('fmax(', 'max(').replace('fmin(', 'min(')
    
    # Replace *f functions with non-f versions
    for fn in ['sqrtf', 'logf', 'expf', 'powf', 'sinf', 'cosf', 'tanf', 
               'asinf', 'acosf', 'atanf', 'atan2f', 'floorf', 'ceilf', 
               'fabsf', 'fmodf', 'roundf', 'truncf', 'rintf', 'exp2f', 'log2f']:
        text = text.replace(f'{fn}(', f'{fn[:-1]}(')
    
    # Add thread/constant qualifiers where needed
    text = text.replace('const float *', 'thread const float *')
    text = text.replace('float *', 'thread float *')
    text = text.replace('const TransferControls &', 'thread const TransferControls &')
    
    # Fix constexpr -> constant
    text = text.replace('constexpr ', 'constant ')
    
    # Fix clamp -> clamp (Metal has clamp)
    # Already handled by std::clamp -> precise::clamp
    
    # Fix cbrt -> chromaCbrt
    text = re.sub(r'\bprecise::cbrt\s*\(', 'chromaCbrt(', text)
    text = re.sub(r'\bcbrt\s*\(', 'chromaCbrt(', text)
    
    # Remove constexpr from variable declarations
    text = re.sub(r'constexpr\s+(float|int)\s+', r'constant \1 ', text)
    
    # Fix constexpr arrays
    text = re.sub(r'constexpr\s+float\s+(\w+)\[', r'constant float \1[', text)
    text = re.sub(r'constexpr\s+int\s+(\w+)\[', r'constant int \1[', text)
    
    return text

# Extract dye_detail namespace
dye_detail = extract_namespace(dye_transfer, 'dye_detail')
# Extract dye_transfer namespace
dye_transfer_ns = extract_namespace(dye_transfer_filmlab, 'dye_transfer', '} // namespace dye_transfer')

print("=== dye_detail (transformed) ===")
print(transform_to_metal(dye_detail))
print("\n=== dye_transfer (transformed) ===")
print(transform_to_metal(dye_transfer_ns))