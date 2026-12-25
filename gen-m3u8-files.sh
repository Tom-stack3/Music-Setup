#!/bin/bash
# Generate <Folder>.m3u8 for each playlist folder in Spotify order (see gen-m3u8-files.py)
exec python3 "$(dirname "$0")/gen-m3u8-files.py" "$@"
