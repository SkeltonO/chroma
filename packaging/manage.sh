#!/bin/bash
# Run as the current user. Only the system OFX folder may require elevation.
set -Eeuo pipefail
export PATH=/usr/bin:/bin:/usr/sbin:/sbin
cd "$(dirname "$0")"
payload=$PWD/Payload
action=$1
host=${2:-}
root=${CHROMA_TEST_ROOT:-}
home=${root:+$root/user}
home=${home:-$HOME}
support="$home/Library/Application Support"
data="$support/CHROMA"
lut="$support/Blackmagic Design/DaVinci Resolve/LUT"
media="$support/Adobe/Common/Plug-ins/7.0/MediaCore"
ofx="$root/Library/OFX/Plugins/FilmLab.ofx.bundle"
localofx="$home/Library/OFX/Plugins/FilmLab.ofx.bundle"
if [[ -n "$root" ]]; then localofx="$root/user/FilmLab.ofx.bundle"; fi

# Host compatibility declarations
SUPPORTED_RESOLVE_VERSIONS="21.*"
SUPPORTED_PREMIERE_VERSIONS="26.* (Apple Silicon)"
SUPPORTED_ARCH="arm64"

fail(){ echo "$*" >&2; exit 1; }

version(){ /usr/libexec/PlistBuddy -c 'Print :CFBundleShortVersionString' "$1/Contents/Info.plist" 2>/dev/null || echo missing; }

# Verify ownership before modifying
verify_ownership() {
    local path="$1"
    local desc="$2"
    if [[ -e "$path" ]]; then
        local owner=$(stat -f '%Su' "$path" 2>/dev/null || stat -c '%U' "$path" 2>/dev/null)
        local current_user=$(whoami)
        if [[ "$owner" != "$current_user" && "$owner" != "root" ]]; then
            fail "$desc at $path is owned by $owner, not $current_user or root. Refusing to modify."
        fi
    fi
}

# Pre-flight elevation check for system OFX
check_system_elevation() {
    if [[ -n "$root" ]]; then return 0; fi  # Test mode, no elevation needed
    if [[ -w "${ofx%/*}" ]]; then return 0; fi  # Writable, no elevation needed
    # Test macOS authorization
    /usr/bin/osascript -e 'do shell script "true" with administrator privileges' 2>/dev/null || \
        fail "Administrator rights required for system OFX folder. Please authenticate when prompted."
}

resolve=missing
premiere=missing
for app in "$root"/Applications/DaVinci\ Resolve*/DaVinci\ Resolve*.app; do
    if [[ -d "$app" ]]; then
        v=$(version "$app")
        if [[ $v == 21.* ]]; then resolve=$v; [[ $action != versions ]] || echo "Resolve $v"; fi
    fi
done
for app in "$root"/Applications/Adobe\ Premiere\ Pro*/Adobe\ Premiere\ Pro*.app; do
    if [[ -d "$app" ]]; then
        v=$(version "$app")
        if [[ $v == 26.* ]]; then premiere=$v; [[ $action != versions ]] || echo "Premiere $v"; fi
    fi
done
if [[ $action == versions ]]; then exit 0; fi
if [[ $action == status ]]; then
    echo "Resolve $resolve • CHROMA $(version "$ofx")"
    echo "Premiere Pro $premiere • CHROMA $(version "$media/CHROMAGrain.plugin")"
    [[ ! -d "$localofx" ]] || echo "User OFX $(version "$localofx") will be backed up."
    echo "Supported: Resolve $SUPPORTED_RESOLVE_VERSIONS, Premiere $SUPPORTED_PREMIERE_VERSIONS on $SUPPORTED_ARCH"
    exit 0
fi

case $action in Install|Update|Repair|Uninstall) ;; *) fail "Unknown action";; esac
case $host in Resolve|Premiere|Both) ;; *) fail "Unknown editor";; esac

# Host compatibility checks with clear declarations
if [[ $host != Premiere ]]; then
    [[ -n "$root" ]] || ! pgrep -x Resolve >/dev/null || fail "Quit Resolve first."
    [[ $action == Uninstall || ${resolve%%.*} == 21 ]] || fail "This build targets Resolve $SUPPORTED_RESOLVE_VERSIONS. Detected: $resolve"
fi
if [[ $host != Resolve ]]; then
    [[ -n "$root" ]] || ! pgrep -f '/Adobe Premiere Pro [^/]*.app/Contents/MacOS/Adobe Premiere' >/dev/null || fail "Quit Premiere first."
    [[ $action == Uninstall || ( ${premiere%%.*} == 26 && $(uname -m) == arm64 ) ]] || fail "This build targets Premiere $SUPPORTED_PREMIERE_VERSIONS. Detected: $premiere on $(uname -m)"
fi

cd "$payload"
shasum -a 256 -c ../payload.sha256 >/dev/null || fail "Installer payload verification failed."

# Pre-flight elevation check for actions that touch system OFX
if [[ $host != Premiere && $action != Uninstall ]]; then
    check_system_elevation
fi

backup="$data/Backups/$(date +%Y%m%d-%H%M%S)-$$"
mkdir -p "$backup"

# Move only known destinations. Each replaced item has a distinct recovery path.
destinations=()
sources=()

queue(){
    local src=$1 dst=$2 parent=$2
    while [[ "$parent" != / ]]; do
        [[ ! -L "$parent" ]] || fail "Refusing symlink $parent"
        parent=${parent%/*}; parent=${parent:-/}
    done
    if [[ -e "$dst" && "$action" == Install && ( "$dst" == *.plugin || "$dst" == *.bundle ) ]]; then
        fail "CHROMA already installed. Choose Update or Repair."
    fi
    # Verify ownership of existing destinations before queuing
    if [[ -e "$dst" ]]; then
        verify_ownership "$dst" "destination"
    fi
    sources+=("$src"); destinations+=("$dst")
}

if [[ $host != Resolve ]]; then
    for src in Premiere/*.plugin; do
        [[ -d "$src" ]] || fail "Missing Premiere payload"
        [[ ! -e "$root/Library/Application Support/Adobe/Common/Plug-ins/7.0/MediaCore/${src##*/}" ]] || fail "Remove the system duplicate of ${src##*/} first."
        queue "$src" "$media/${src##*/}"
    done
fi
if [[ $host != Premiere ]]; then
    if [[ -e "$localofx" ]]; then queue "" "$localofx"; fi
    for src in Resolve/dctl/*.dctl; do
        dst="$lut/${src##*/}"
        if [[ $action == Uninstall && -f "$dst" ]] && ! cmp -s "$src" "$dst"; then continue; fi
        queue "$src" "$dst"
    done
    queue Resolve/Library "$data/Library-1.2.1"
    queue Resolve/FilmLab.ofx.bundle "$ofx"
fi

# System operations are restricted to the OFX bundle. Never run the whole installer as root.
system_cmd(){
    if [[ -n "$root" || -w "${ofx%/*}" ]]; then "$@"; return; fi
    /usr/bin/osascript - "$@" <<'APPLESCRIPT'
on run argv
    set cmd to ""
    repeat with arg in argv
        set cmd to cmd & " " & quoted form of arg
    end repeat
    do shell script cmd with administrator privileges
end run
APPLESCRIPT
}

# Transactional state
completed=0
rollback(){
    trap - ERR
    set +e
    echo "Operation failed, rolling back $completed operations..." >&2
    while ((completed>0)); do
        completed=$((completed-1)); dst=${destinations[completed]}
        op=(command); if [[ "$dst" == "$ofx" ]]; then op=(system_cmd); fi
        # Move any partially written file to .partial
        if [[ -e "$dst" ]]; then "${op[@]}" /bin/mv "$dst" "$backup/$completed.partial" 2>/dev/null || true; fi
        # Restore from backup if exists
        if [[ -e "$backup/$completed" ]]; then "${op[@]}" /bin/mv "$backup/$completed" "$dst" 2>/dev/null || true; fi
    done
    fail "Operation failed. Check recovered files in $backup."
}
trap rollback ERR

for i in "${!destinations[@]}"; do
    dst=${destinations[i]}; src=${sources[i]}
    op=(command); if [[ "$dst" == "$ofx" ]]; then op=(system_cmd); fi
    printf '%s\t%s\n' "$i" "$dst" >>"$backup/locations.tsv"
    if [[ -e "$dst" ]]; then "${op[@]}" /bin/mv "$dst" "$backup/$i"; fi
    completed=$((i+1))
    if [[ $action != Uninstall && -n "$src" ]]; then
        [[ -d "${dst%/*}" ]] || "${op[@]}" /bin/mkdir -p "${dst%/*}"
        if [[ -f "$src" ]]; then /bin/cp "$src" "$dst"
        else "${op[@]}" /usr/bin/ditto "$PWD/$src" "$dst"; fi
        diff -qr "$src" "$dst" >/dev/null || fail "Verification failed: $dst does not match source"
    fi
done

# Clear trap on success
trap - ERR

echo "$action complete for $host. Backups and recovery paths are in $backup."
echo "Supported hosts: Resolve $SUPPORTED_RESOLVE_VERSIONS, Premiere $SUPPORTED_PREMIERE_VERSIONS on $SUPPORTED_ARCH"