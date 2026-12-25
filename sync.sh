#!/bin/bash

# Configuration
CONFIG_FILE="playlists.conf"
BASE_DIR="$HOME/Music"
RETRY_COUNT=1
BITRATE="192k"
SPOTIFY_PREFIX="https://open.spotify.com/playlist/"

# Check if spotdl is installed
if ! command -v spotdl &> /dev/null; then
    echo "[-] spotdl is not installed. Exiting."
    exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Python that spotdl is installed with, needed by spotdl-cached.py
SPOTDL_PYTHON="$(head -n 1 "$(command -v spotdl)" | sed 's/^#!//; s/ .*//')"

# Go back from music-setup folder
cd "$SCRIPT_DIR/.." || exit 1
echo "Working from directory: $PWD"

# Check config file
if [[ ! -f "$CONFIG_FILE" ]]; then
    echo "[-] Configuration file '$CONFIG_FILE' not found!"
    exit 1
fi

# Sync playlists (the config is read on fd 3, so spotdl prompts can read the keyboard)
while read -r line <&3 || [[ -n "$line" ]]; do
    [[ -z "$line" || "$line" =~ ^# ]] && continue

    # sleep 10
    echo "[+] Starting sync iteration..."

    folder="${line%%=*}"
    playlist_id="${line#*=}"

    playlist_url="${SPOTIFY_PREFIX}${playlist_id}"

    target_dir="$BASE_DIR/$folder"
    mkdir -p "$target_dir"
    cd "$target_dir" || continue

    spotdl_file_name="$target_dir/$folder.spotdl"

    echo "[+] Syncing playlist '$playlist_url' into '$target_dir'"

    attempt=1
    while [[ $attempt -le $RETRY_COUNT ]]; do
        echo "[+] Attempt $attempt..."

        if [[ ! -f "$spotdl_file_name" ]]; then
            echo "[+] Spotdl sync file '$spotdl_file_name' not found"
            spotdl --prompt-missing --scan-for-songs --sync-without-deleting --bitrate "$BITRATE" --save-file "$spotdl_file_name" sync "$playlist_url"
        else
            echo "[+] Using Spotdl sync file '$spotdl_file_name' found"
            "$SPOTDL_PYTHON" "$SCRIPT_DIR/spotdl-cached.py" --prompt-missing --scan-for-songs --sync-without-deleting --bitrate "$BITRATE" sync "$spotdl_file_name"
        fi
        exit_code=$?

        if [[ $exit_code -eq 0 ]]; then
            echo "[+] Success on attempt $attempt"
            break
        else
            echo "[-] Failed attempt $attempt"
            ((attempt++))
            sleep 2
        fi
    done

    if [[ $exit_code -ne 0 ]]; then
        echo "[-] Failed to sync playlist '$playlist_url' after $RETRY_COUNT attempts"
    fi

    echo
done 3< "$CONFIG_FILE"

# Update the playlist files, in Spotify order
echo "[+] Generating m3u8 files..."
"$SCRIPT_DIR/gen-m3u8-files.sh"
