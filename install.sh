#!/bin/sh
# FilmLab installer for macOS and Linux.
#
#   ./install.sh              install the OpenFX bundle, the DCTLs and the guide
#   ./install.sh --user       DCTLs and guide for this user only; no password
#   ./install.sh --dry-run    print every copy and removal, change nothing
#   ./install.sh --uninstall  remove the files this installer placed
#   ./install.sh --help
#
# Run it from the unzipped release, next to FilmLab.ofx.bundle/ and dctl/.
# Windows uses install.ps1, or the install.cmd wrapper beside it.
#
# Search paths can be pointed elsewhere in the environment:
#   FILMLAB_OFX_DIR   plugin folder  (macOS /Library/OFX/Plugins, Linux /usr/OFX/Plugins)
#   FILMLAB_LUT_DIR   Resolve's user LUT folder
#   FILMLAB_DATA_DIR  where the guide and backups are kept

set -e

ROOT=$(cd "$(dirname "$0")" && pwd)
MODE=install
USER_ONLY=0
DRY=0

usage() {
    cat <<'EOF'
FilmLab installer for macOS and Linux.

  ./install.sh              install the OpenFX bundle, the DCTLs and the guide
  ./install.sh --user       DCTLs and guide for this user only; no password
  ./install.sh --dry-run    print every copy and removal, change nothing
  ./install.sh --uninstall  remove the files this installer placed
  ./install.sh --help

Run it from the unzipped release, next to FilmLab.ofx.bundle/ and dctl/.
Windows uses install.ps1, or the install.cmd wrapper beside it.

Search paths can be pointed elsewhere in the environment:
  FILMLAB_OFX_DIR   plugin folder  (macOS /Library/OFX/Plugins, Linux /usr/OFX/Plugins)
  FILMLAB_LUT_DIR   Resolve's user LUT folder
  FILMLAB_DATA_DIR  where the guide and backups are kept
EOF
}

while [ $# -gt 0 ]; do
    case "$1" in
        --user)      USER_ONLY=1 ;;
        --dry-run)   DRY=1 ;;
        --uninstall) MODE=uninstall ;;
        --help|-h)   usage; exit 0 ;;
        *)           echo "FilmLab installer: unknown option $1" >&2; usage >&2; exit 1 ;;
    esac
    shift
done

case "$(uname -s)" in
    Darwin)
        OFX_DIR=${FILMLAB_OFX_DIR:-/Library/OFX/Plugins}
        LUT_DIR=${FILMLAB_LUT_DIR:-"$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"}
        DATA_DIR=${FILMLAB_DATA_DIR:-"$HOME/Library/Application Support/FilmLab"}
        ;;
    Linux)
        OFX_DIR=${FILMLAB_OFX_DIR:-/usr/OFX/Plugins}
        LUT_DIR=${FILMLAB_LUT_DIR:-"${XDG_DATA_HOME:-$HOME/.local/share}/DaVinciResolve/LUT"}
        DATA_DIR=${FILMLAB_DATA_DIR:-"${XDG_DATA_HOME:-$HOME/.local/share}/FilmLab"}
        ;;
    *)
        echo "FilmLab installer: $(uname -s) is not handled here. On Windows run install.ps1." >&2
        exit 1
        ;;
esac

BUNDLE="$ROOT/FilmLab.ofx.bundle"
DCTL_SRC="$ROOT/dctl"

say() {
    printf '%s\n' "$*"
}

# Root is only used when the plugin folder is outside this user's reach.
need_root() {
    [ "$(id -u)" -ne 0 ] || return 1
    if [ -d "$OFX_DIR" ]; then
        [ -w "$OFX_DIR" ] && return 1
        return 0
    fi
    [ -w "$(dirname "$OFX_DIR")" ] && return 1
    return 0
}

install_bundle() {
    if need_root; then
        sudo mkdir -p "$OFX_DIR"
        sudo rm -rf "$OFX_DIR/FilmLab.ofx.bundle"
        sudo cp -R "$BUNDLE" "$OFX_DIR/FilmLab.ofx.bundle"
        sudo chown -R 0:0 "$OFX_DIR/FilmLab.ofx.bundle"
    else
        mkdir -p "$OFX_DIR"
        rm -rf "$OFX_DIR/FilmLab.ofx.bundle"
        cp -R "$BUNDLE" "$OFX_DIR/FilmLab.ofx.bundle"
    fi
}

remove_bundle() {
    if need_root; then
        sudo rm -rf "$OFX_DIR/FilmLab.ofx.bundle"
    else
        rm -rf "$OFX_DIR/FilmLab.ofx.bundle"
    fi
}

if [ "$DRY" -eq 1 ]; then
    say "(dry run - nothing is written)"
fi

DCTL_COUNT=0
for f in "$DCTL_SRC"/*.dctl; do
    [ -f "$f" ] || continue
    DCTL_COUNT=$((DCTL_COUNT + 1))
done

if [ "$MODE" = uninstall ]; then
    removed=0
    if [ -d "$LUT_DIR" ]; then
        for f in "$DCTL_SRC"/*.dctl; do
            [ -f "$f" ] || continue
            target="$LUT_DIR/$(basename "$f")"
            [ -f "$target" ] || continue
            if cmp -s "$f" "$target"; then
                if [ "$DRY" -eq 0 ]; then rm -f "$target"; fi
                removed=$((removed + 1))
            else
                say "Left modified DCTL in place: $target"
            fi
        done
    fi
    say "DCTLs      removed $removed from $LUT_DIR"

    if [ "$USER_ONLY" -eq 0 ] && [ -d "$OFX_DIR/FilmLab.ofx.bundle" ]; then
        if [ "$DRY" -eq 0 ]; then
            remove_bundle
        fi
        say "OpenFX     removed $OFX_DIR/FilmLab.ofx.bundle"
    fi

    for name in FilmLab-Guide.pdf README.md LICENSE NOTICE; do
        target="$DATA_DIR/$name"
        if [ -f "$target" ] && [ "$DRY" -eq 0 ]; then
            rm -f "$target"
        fi
    done
    say "Docs       removed from $DATA_DIR (backups kept in $DATA_DIR/Backups)"
    say
    say "Done. Restart DaVinci Resolve if it is running."
    exit 0
fi

if [ "$DCTL_COUNT" -eq 0 ]; then
    echo "FilmLab installer: no DCTLs next to this script at $DCTL_SRC" >&2
    exit 2
fi
if [ "$USER_ONLY" -eq 0 ] && [ ! -d "$BUNDLE" ]; then
    echo "FilmLab installer: FilmLab.ofx.bundle not found next to this script." >&2
    echo "  $BUNDLE" >&2
    exit 2
fi
if [ ! -d "$LUT_DIR" ]; then
    echo "FilmLab installer: Resolve's LUT folder was not found at:" >&2
    echo "  $LUT_DIR" >&2
    echo "Launch DaVinci Resolve once so it creates its folders, then run this again." >&2
    echo "Or point FILMLAB_LUT_DIR at your Resolve LUT folder." >&2
    exit 2
fi

# DCTLs always go to the user's LUT folder, which needs no password.
if [ "$DRY" -eq 0 ]; then
    for f in "$DCTL_SRC"/*.dctl; do
        cp "$f" "$LUT_DIR/"
    done
fi
say "DCTLs      -> $LUT_DIR  ($DCTL_COUNT files)"

if [ "$USER_ONLY" -eq 0 ]; then
    if [ -d "$OFX_DIR/FilmLab.ofx.bundle" ]; then
        stamp=$(date +%Y%m%d-%H%M%S)
        backup="$DATA_DIR/Backups/FilmLab.ofx.bundle-$stamp"
        if [ "$DRY" -eq 0 ]; then
            mkdir -p "$DATA_DIR/Backups"
            cp -Rp "$OFX_DIR/FilmLab.ofx.bundle" "$backup"
        fi
        say "Backup     -> $backup"
    fi
    if [ "$DRY" -eq 0 ]; then
        install_bundle
    fi
    say "OpenFX     -> $OFX_DIR/FilmLab.ofx.bundle"
else
    say "OpenFX     skipped (--user); run ./install.sh without --user to add the plugin"
fi

if [ "$DRY" -eq 0 ]; then
    mkdir -p "$DATA_DIR"
    for rel in docs/FilmLab-Guide.pdf README.md LICENSE NOTICE; do
        [ -f "$ROOT/$rel" ] || continue
        cp "$ROOT/$rel" "$DATA_DIR/$(basename "$rel")"
    done
fi
say "Guide      -> $DATA_DIR"

if [ "$DRY" -eq 0 ]; then
    installed=0
    for f in "$DCTL_SRC"/*.dctl; do
        [ -f "$f" ] || continue
        if cmp -s "$f" "$LUT_DIR/$(basename "$f")"; then
            installed=$((installed + 1))
        fi
    done
    if [ "$installed" -ne "$DCTL_COUNT" ]; then
        echo "FilmLab installer: verification failed, $installed of $DCTL_COUNT DCTLs landed." >&2
        exit 3
    fi
    say "Verified   $installed/$DCTL_COUNT DCTLs match this release"

    if [ "$USER_ONLY" -eq 0 ]; then
        source_bin=$(find "$BUNDLE/Contents" -type f -name FilmLab.ofx 2>/dev/null | head -n 1)
        target_bin=$(find "$OFX_DIR/FilmLab.ofx.bundle/Contents" -type f -name FilmLab.ofx 2>/dev/null | head -n 1)
        if [ -z "$source_bin" ] || [ -z "$target_bin" ] || ! cmp -s "$source_bin" "$target_bin"; then
            echo "FilmLab installer: verification failed, the OpenFX binary is missing or differs." >&2
            exit 3
        fi
        say "Verified   OpenFX bundle and binary are in place"
    fi
fi

say
say "Done."
say "  Restart DaVinci Resolve to load the OpenFX plugin."
say "  DCTLs appear after: Project Settings > Colour Management > Refresh LUTs"
say "  Guide: $DATA_DIR/FilmLab-Guide.pdf"
