#!/bin/sh
# CHROMA installer for macOS and Linux.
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
CHROMA installer for macOS and Linux.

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
        *)           echo "CHROMA installer: unknown option $1" >&2; usage >&2; exit 1 ;;
    esac
    shift
done

case "$(uname -s)" in
    Darwin)
        ARCH=MacOS
        OFX_DIR=${FILMLAB_OFX_DIR:-/Library/OFX/Plugins}
        LUT_DIR=${FILMLAB_LUT_DIR:-"$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/LUT"}
        DATA_DIR=${FILMLAB_DATA_DIR:-"$HOME/Library/Application Support/CHROMA"}
        ;;
    Linux)
        ARCH=Linux-x86-64
        OFX_DIR=${FILMLAB_OFX_DIR:-/usr/OFX/Plugins}
        LUT_DIR=${FILMLAB_LUT_DIR:-"${XDG_DATA_HOME:-$HOME/.local/share}/DaVinciResolve/LUT"}
        DATA_DIR=${FILMLAB_DATA_DIR:-"${XDG_DATA_HOME:-$HOME/.local/share}/CHROMA"}
        ;;
    *)
        echo "CHROMA installer: $(uname -s) is not handled here. On Windows run install.ps1." >&2
        exit 1
        ;;
esac

BUNDLE="$ROOT/FilmLab.ofx.bundle"
DCTL_SRC="$ROOT/dctl"

say() {
    printf '%s\n' "$*"
}

# A package can leave a root-owned bundle in a user-writable plugin directory.
# Keep the same privilege through the swap, even after moving the old bundle.
protected_bundle=0
if [ -d "$OFX_DIR/FilmLab.ofx.bundle" ] && [ ! -w "$OFX_DIR/FilmLab.ofx.bundle" ]; then
    protected_bundle=1
fi
need_root() {
    [ "$(id -u)" -ne 0 ] || return 1
    [ "$protected_bundle" -eq 0 ] || return 0
    if [ -d "$OFX_DIR" ]; then
        [ -w "$OFX_DIR" ] && return 1
        return 0
    fi
    [ -w "$(dirname "$OFX_DIR")" ] && return 1
    return 0
}

plugin_command() {
    if need_root; then sudo "$@"; else "$@"; fi
}

install_bundle() {
    plugin_command mkdir -p "$OFX_DIR"
    stage=$(plugin_command mktemp -d "$OFX_DIR/.filmlab.XXXXXXXX")
    target="$OFX_DIR/FilmLab.ofx.bundle"
    plugin_command cp -R "$BUNDLE" "$stage/new"
    if need_root; then plugin_command chown -R 0:0 "$stage/new"; fi
    plugin_command cmp "$BUNDLE/Contents/$ARCH/FilmLab.ofx" "$stage/new/Contents/$ARCH/FilmLab.ofx"
    if [ -d "$target" ]; then plugin_command mv "$target" "$stage/old"; fi
    if ! plugin_command mv "$stage/new" "$target"; then
        if plugin_command test -d "$stage/old"; then plugin_command mv "$stage/old" "$target"; fi
        return 1
    fi
    plugin_command rm -rf "$stage"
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

# Only traverse the known release directories. Check links before any writes.
for dir in "$ROOT/Tools/filmlab/_defusedxml" "$DATA_DIR/Tools/filmlab/_defusedxml" "$DATA_DIR" "$ROOT/ofx" "$ROOT/Tools" "$DATA_DIR/Tools" \
           "$ROOT/Tools/filmlab" "$ROOT/Tools/presets" \
           "$DATA_DIR/Tools/filmlab" "$DATA_DIR/Tools/presets"; do
    if [ -L "$dir" ] || { [ -e "$dir" ] && [ ! -d "$dir" ]; }; then
        echo "CHROMA installer: expected a directory, not a link or file: $dir" >&2
        exit 2
    fi
done

companion_files() {
    for src in "$ROOT"/Tools/* "$ROOT"/Tools/filmlab/*.py "$ROOT"/Tools/filmlab/_defusedxml/*.py "$ROOT"/Tools/filmlab/_defusedxml/LICENSE "$ROOT"/Tools/presets/*.json "$ROOT/ofx/LICENSE.md"; do
        if [ -L "$src" ]; then
            echo "CHROMA installer: refusing linked source $src" >&2
            exit 2
        fi
        [ -f "$src" ] || continue
        rel=${src#"$ROOT"/}
        [ "$rel" != ofx/LICENSE.md ] || rel=OpenFX-LICENSE.md
        dest="$DATA_DIR/$rel"
        if [ -L "$dest" ] || { [ -e "$dest" ] && [ ! -f "$dest" ]; }; then
            echo "CHROMA installer: refusing linked or non-file destination $dest" >&2
            exit 2
        fi
        [ "$1" != check ] && [ "$DRY" -eq 0 ] || continue
        if [ "$MODE" = uninstall ]; then
            if [ -f "$dest" ] && cmp -s "$src" "$dest"; then rm -f "$dest"; fi
            continue
        fi
        case "$rel" in
            Tools/presets/*)
                if [ -f "$dest" ] && ! cmp -s "$src" "$dest"; then
                    say "Left custom preset in place: $dest"
                    continue
                fi ;;
        esac
        mkdir -p "$(dirname "$dest")"
        rm -f "$dest"
        cp "$src" "$dest"
        cmp -s "$src" "$dest" || { echo "Verification failed: $dest" >&2; exit 3; }
    done
}
companion_files check

DCTL_COUNT=0
for f in "$DCTL_SRC"/*.dctl; do
    [ -f "$f" ] || continue
    if [ -L "$f" ]; then
        echo "CHROMA installer: $f is a symlink; refusing to install from it." >&2
        exit 2
    fi
    DCTL_COUNT=$((DCTL_COUNT + 1))
done

if [ "$MODE" = uninstall ]; then
    # Check elevation first: a denied password must not leave the DCTLs
    # already deleted while the bundle is still installed.
    if [ "$USER_ONLY" -eq 0 ] && [ "$DRY" -eq 0 ]; then
        if [ -e "$OFX_DIR/FilmLab.ofx.bundle" ] || [ -L "$OFX_DIR/FilmLab.ofx.bundle" ]; then
            if need_root && ! sudo -v; then
                echo "CHROMA installer: administrator rights are needed to remove the OpenFX bundle." >&2
                exit 1
            fi
        fi
    fi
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
        src="$ROOT/$name"
        if [ "$name" = FilmLab-Guide.pdf ]; then src="$ROOT/docs/$name"; fi
        if [ -f "$target" ] && [ "$DRY" -eq 0 ] && cmp -s "$src" "$target"; then
            rm -f "$target"
        fi
    done
    companion_files apply
    say "Docs       removed from $DATA_DIR (backups kept in $DATA_DIR/Backups)"
    say
    say "Done. Restart DaVinci Resolve if it is running."
    exit 0
fi

if [ "$DCTL_COUNT" -eq 0 ]; then
    echo "CHROMA installer: no DCTLs next to this script at $DCTL_SRC" >&2
    exit 2
fi
if [ "$USER_ONLY" -eq 0 ] && [ ! -d "$BUNDLE" ]; then
    echo "CHROMA installer: FilmLab.ofx.bundle not found next to this script." >&2
    echo "  $BUNDLE" >&2
    exit 2
fi
if [ "$USER_ONLY" -eq 0 ] && { [ -L "$BUNDLE" ] || [ -n "$(find "$BUNDLE" -type l 2>/dev/null)" ]; }; then
    echo "CHROMA installer: $BUNDLE contains symlinks; refusing to install it." >&2
    exit 2
fi
if [ ! -d "$LUT_DIR" ]; then
    echo "CHROMA installer: Resolve's LUT folder was not found at:" >&2
    echo "  $LUT_DIR" >&2
    echo "Launch DaVinci Resolve once so it creates its folders, then run this again." >&2
    echo "Or point FILMLAB_LUT_DIR at your Resolve LUT folder." >&2
    exit 2
fi

if [ "$USER_ONLY" -eq 0 ]; then
    if [ ! -s "$BUNDLE/Contents/$ARCH/FilmLab.ofx" ]; then
        echo "CHROMA installer: missing $ARCH binary. Download the archive for this operating system." >&2
        exit 2
    fi
    if [ -L "$OFX_DIR/FilmLab.ofx.bundle" ]; then
        echo "CHROMA installer: refusing to replace a linked bundle." >&2
        exit 2
    fi
    if [ "$DRY" -eq 0 ] && need_root; then sudo -v; fi
fi

# DCTLs always go to the user's LUT folder, which needs no password.
if [ "$DRY" -eq 0 ]; then
    for f in "$DCTL_SRC"/*.dctl; do
        [ -f "$f" ] || continue
        target="$LUT_DIR/$(basename "$f")"
        # unlink first: cp would follow a destination symlink and overwrite
        # whatever it points at
        rm -f "$target"
        cp "$f" "$target"
    done
fi
say "DCTLs      -> $LUT_DIR  ($DCTL_COUNT files)"

if [ "$USER_ONLY" -eq 0 ]; then
    if [ -d "$OFX_DIR/FilmLab.ofx.bundle" ]; then
        stamp=$(date +%Y%m%d-%H%M%S)
        backup="$DATA_DIR/Backups/FilmLab.ofx.bundle-$stamp"
        n=1
        while [ -e "$backup" ]; do
            backup="$DATA_DIR/Backups/FilmLab.ofx.bundle-$stamp-$n"
            n=$((n + 1))
        done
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
        target="$DATA_DIR/$(basename "$rel")"
        if [ -L "$target" ]; then rm -f "$target"; fi
        cp "$ROOT/$rel" "$target"
    done
fi
companion_files apply
if [ -d "$ROOT/Tools" ]; then say "Tools      -> $DATA_DIR/Tools"; fi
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
        echo "CHROMA installer: verification failed, $installed of $DCTL_COUNT DCTLs landed." >&2
        exit 3
    fi
    say "Verified   $installed/$DCTL_COUNT DCTLs match this release"

    if [ "$USER_ONLY" -eq 0 ]; then
        source_bin=$(find "$BUNDLE/Contents" -type f -name FilmLab.ofx 2>/dev/null | head -n 1)
        target_bin=$(find "$OFX_DIR/FilmLab.ofx.bundle/Contents" -type f -name FilmLab.ofx 2>/dev/null | head -n 1)
        if [ -z "$source_bin" ] || [ -z "$target_bin" ] || ! cmp -s "$source_bin" "$target_bin"; then
            echo "CHROMA installer: verification failed, the OpenFX binary is missing or differs." >&2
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
