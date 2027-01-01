#!/bin/bash
# CHROMA v1.1.1 Post-Release Cleanup
# Run from /Users/osamazassir/PROJECTS/Plugins/filmlab AFTER successful publication

set -euo pipefail

echo "=== CHROMA v1.1.1 Post-Release Cleanup ==="
echo "This will remove obsolete files. Review before running!"
echo ""
read -p "Continue? (y/N) " -n 1 -r
echo ""
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "Aborted."
    exit 1
fi

# Remove obsolete debug builds
echo "Removing obsolete debug builds..."
rm -f build/debug_abi build/debug_trace build/debug_trace2
rm -f build/test_controls build/test_depth build/test_diffusion
rm -f build/test_fnws build/test_lens build/test_load
rm -f build/test_pixel build/test_metal build/test_transfer_metal
rm -f build/test_elements build/test_filmelements_cpu
rm -f build/test_filmelements_fidelity build/test_filmelements_fidelity_main
rm -f build/saturation_sweep build/split_probe
rm -f build/FilmLabWindow

# Remove redundant temporary packages
echo "Removing temporary packages..."
rm -rf build/_quarantine-*
rm -rf build/astra-run build/astra-validate build/benchmarks
rm -rf build/browserqa build/deepseek build/grade-check
rm -rf build/master-check build/natural build/omega*
rm -rf build/photo-test build/private-photo build/v103 build/v110
rm -rf build/visual-transfer build/cross

# Remove superseded local backups
echo "Removing superseded local backups..."
rm -rf build/final103 build/finish build/deploy-102
rm -rf build/migration build/resume build/secure
rm -rf build/rc102.*

# Remove temporary test outputs and benchmark artifacts
echo "Removing test outputs and benchmarks..."
rm -rf build/qa3 build/qa4 build/qa5 build/qa6 build/qa7
rm -rf build/temporal build/stages build/astra
rm -rf build/creative-closure build/ci-closure build/closure*
rm -rf build/flagship-111 build/dctl-ofx-fidelity
rm -rf build/omega* build/natural* build/private*
rm -rf build/preset-test-*.flpreset*

# Remove debug/test/fix scripts from root
echo "Removing root debug scripts..."
rm -f debug_test.py debug_test_pixel.py debug_trace.py
rm -f fix3.py fix4.py fix_auto.py fix_fmin.py fix_gen_metal.py fix_ns.py fix_ofx.py fix_step2.py
rm -f check_braces.py check_counts.py check_params.py test_compile.py

# Remove obsolete agent worktrees
echo "Removing obsolete agent worktrees..."
cd /Users/osamazassir/PROJECTS/Plugins/filmlab
git worktree list | grep -v 'main\|nvidia/v111' | awk '{print $1}' | while read wt; do
    if [[ -n "$wt" && "$wt" != "/Users/osamazassir/PROJECTS/Plugins/filmlab" ]]; then
        echo "  Removing worktree: $wt"
        git worktree remove "$wt" --force 2>/dev/null || true
    fi
done

# Stop obsolete processes
echo "Stopping obsolete processes..."
pkill -f 'test_pixel' 2>/dev/null || true
pkill -f 'test_metal' 2>/dev/null || true
pkill -f 'debug_' 2>/dev/null || true
pkill -f 'test_filmelements' 2>/dev/null || true
pkill -f 'test_transfer' 2>/dev/null || true
pkill -f 'saturation_sweep' 2>/dev/null || true
pkill -f 'split_probe' 2>/dev/null || true

echo ""
echo "=== Cleanup complete ==="
echo "Remaining build/ size: $(du -sh build 2>/dev/null | cut -f1)"
echo "Remaining root size: $(du -sh . --exclude=build --exclude=.git 2>/dev/null | cut -f1)"
