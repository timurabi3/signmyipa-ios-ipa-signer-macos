#!/bin/bash
# Keep the release and its SHA-256 together. Never install a moving latest URL.
set -euo pipefail

url="https://github.com/timurabi3/signmyipa-ios-ipa-signer-macos/releases/download/v1.0.1/SignMyIPA-macOS.zip"
checksum="65bfa1c9ddac4730d10bc7022055201fafd30741d1c93bfe8d29aab3ea54ea85"
legacy_icon="259aea220ed030f84336272675829e8eba80c68de85262138b31fcd99fe3de39"
stage='' backup='' candidate_id='' committed=0

fail() { printf '%s\n' "$*" >&2; exit 1; }
absent() { [[ ! -e "$1" && ! -L "$1" ]]; }
identity() { stat -f '%d:%i' "$1"; }
digest() {
    local value
    value=$(shasum -a 256 < "$1") || return 1
    printf '%s' "${value%% *}"
}

# Rename on the same volume. Do not copy into an existing directory.
move_bundle() {
    absent "$2" || return 1
    /usr/bin/perl -e 'rename($ARGV[0], $ARGV[1]) or die "Cannot move app: $!\n"' "$1" "$2"
}

finish() {
    local result=$?
    trap - EXIT
    trap '' HUP INT TERM
    set +e
    if [[ $committed == 0 ]]; then
        if [[ -n "$candidate_id" && -d "$dest" && ! -L "$dest" ]] &&
            [[ "$(identity "$dest")" == "$candidate_id" ]]; then
            move_bundle "$dest" "$stage/rejected.app" ||
                printf 'Unable to move the rejected package from %s\n' "$dest" >&2
        fi
        if [[ -n "$backup" && -d "$backup/SignMyIPA.app" ]]; then
            move_bundle "$backup/SignMyIPA.app" "$dest" ||
                printf 'Previous app retained at %s/SignMyIPA.app\n' "$backup" >&2
        fi
        if [[ -n "$backup" ]]; then rmdir "$backup" 2>/dev/null; fi
    fi
    if [[ -n "$stage" ]]; then rm -rf -- "$stage"; fi
    rmdir "$lock" || printf 'Could not remove install lock %s\n' "$lock" >&2
    exit "$result"
}

idle() {
    local result
    if pgrep -x SignMyIPA >/dev/null; then
        fail "Quit SignMyIPA before installing."
    else
        result=$?
        [[ $result == 1 ]] || fail "Could not check whether SignMyIPA is running."
    fi
}

verify() {
    local info="$1/Contents/Info.plist"
    [[ -d "$1" && ! -L "$1" && -x "$1/Contents/MacOS/SignMyIPA" ]] ||
        fail "Missing SignMyIPA application."
    [[ "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$info")" == SignMyIPA &&
       "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleExecutable' "$info")" == SignMyIPA ]] ||
        fail "The package has an unexpected application identity."
    codesign --verify --deep --strict "$1"
}

# Accept only the current build, or the identical v1.0.0 files with its extra icon.
recognize() {
    local file count expected=8 extra="$1/Contents/Resources/AppIcon.icns"
    for file in Contents Contents/Resources Contents/MacOS Contents/_CodeSignature; do
        [[ -d "$1/$file" && ! -L "$1/$file" ]] || return 1
    done
    for file in Contents/Info.plist Contents/Resources/SignMyIPA.icns \
                Contents/MacOS/SignMyIPA Contents/_CodeSignature/CodeResources; do
        [[ -f "$1/$file" && ! -L "$1/$file" ]] || return 1
        cmp -s "$1/$file" "$source/$file" || return 1
    done
    if ! absent "$extra"; then
        [[ -f "$extra" && ! -L "$extra" && "$(digest "$extra")" == "$legacy_icon" ]] || return 1
        expected=9
    fi
    count=$(find "$1" -mindepth 1 -print | wc -l) || return 1
    [[ "$count" -eq "$expected" ]]
}

main() {
    local parent="${INSTALL_DIR:-/Applications}" existing=''
    [[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] ||
        fail "SignMyIPA requires macOS on Apple silicon."
    [[ "$parent" == /* && ! -L "$parent" ]] || fail "Use an absolute installation directory."
    mkdir -p "$parent"
    parent=$(cd -P -- "$parent" && pwd -P)
    dest="$parent/SignMyIPA.app"
    lock="$parent/.SignMyIPA.installing"
    mkdir -m 700 "$lock" || fail "Cannot acquire the install lock at $lock."
    trap finish EXIT
    trap 'exit 130' HUP INT TERM
    if ! absent "$dest"; then
        [[ -d "$dest" && ! -L "$dest" ]] || fail "Refusing to replace a file or link."
        existing=$(identity "$dest")
        idle
    fi

    stage=$(mktemp -d "$parent/.SignMyIPA.stage.XXXXXXXX")
    printf 'Downloading SignMyIPA package 1.0.1…\n'
    curl -q -fsSL --proto '=https' --proto-redir '=https' --connect-timeout 20 \
        --speed-limit 1024 --speed-time 60 --max-time 1800 "$url" -o "$stage/app.zip"
    [[ "$(digest "$stage/app.zip")" == "$checksum" ]] || fail "Download checksum mismatch."
    (umask 022; ditto -x -k "$stage/app.zip" "$stage/extracted")
    source="$stage/extracted/SignMyIPA.app"
    verify "$source"
    candidate_id=$(identity "$source")

    if [[ -n "$existing" ]]; then
        [[ -d "$dest" && ! -L "$dest" && "$(identity "$dest")" == "$existing" ]] ||
            fail "The installed app changed during download."
        recognize "$dest" || fail "Existing files differ from known builds. Nothing replaced."
        if absent "$dest/Contents/Resources/AppIcon.icns"; then
            verify "$dest"
            printf 'This package is already installed.\n'
            committed=1
        else
            idle
            backup=$(mktemp -d "$parent/.SignMyIPA.backup.XXXXXXXX")
            move_bundle "$dest" "$backup/SignMyIPA.app"
            if [[ "$(identity "$backup/SignMyIPA.app")" != "$existing" ]] ||
                ! recognize "$backup/SignMyIPA.app"; then
                fail "Existing copy changed before replacement."
            fi
        fi
    fi
    if [[ $committed == 0 ]]; then
        move_bundle "$source" "$dest" || fail "Could not install at $dest."
        [[ "$(identity "$dest")" == "$candidate_id" ]] || fail "Unexpected installed copy."
        verify "$dest"
        committed=1
        printf 'Installed %s\n' "$dest"
        if [[ -n "$backup" ]]; then printf 'Previous app saved in %s\n' "$backup"; fi
    fi
    if [[ "${NO_OPEN:-0}" != 1 ]]; then open "$dest"; fi
}

main
