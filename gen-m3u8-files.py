#!/usr/bin/env python3
"""Generate <Folder>.m3u8 for each playlist folder, in Spotify playlist order.

Songs are matched to files by the Spotify track URL that spotdl embeds in each mp3
(so renamed artists don't matter), ordered by `list_position` from <Folder>.spotdl.
mp3s not in the Spotify playlist (manual downloads) are appended alphabetically.

Usage: gen-m3u8-files.py [Folder ...]   (default: every folder with a <Folder>.spotdl)
"""
import json
import os
import sys

from mutagen.mp3 import MP3

BASE_DIR = os.path.expanduser("~/Music")


def track_id(mp3):
    tags = mp3.tags or {}
    urls = [v.url for k, v in tags.items() if k.startswith("WOAS")]
    return urls[0].rsplit("/", 1)[-1] if urls else None


def loose(name):
    return "".join(c for c in name.lower() if c.isalnum())


def generate(folder):
    target_dir = os.path.join(BASE_DIR, folder)
    spotdl_file = os.path.join(target_dir, f"{folder}.spotdl")
    if not os.path.isfile(spotdl_file):
        print(f"[-] '{spotdl_file}' not found, skipping")
        return

    songs = json.load(open(spotdl_file, encoding="utf-8"))["songs"]
    order = [s["song_id"] for s in sorted(songs, key=lambda s: s["list_position"])]

    by_id, durations, extras = {}, {}, []
    for f in sorted(os.listdir(target_dir)):
        if not f.lower().endswith(".mp3"):
            continue
        mp3 = MP3(os.path.join(target_dir, f))
        durations[f] = int(mp3.info.length)
        tid = track_id(mp3)
        if tid and tid not in by_id:
            by_id[tid] = f
        else:
            extras.append(f)

    # Fall back to the file name for songs whose Spotify ID changed since download
    unmatched = {loose(f[:-4]): f for f in extras + list(by_id.values())}
    names = {s["song_id"]: f"{', '.join(s['artists'])} - {s['name']}" for s in songs}

    entries, seen, missing = [], set(), []
    for tid in order:
        f = by_id.pop(tid, None)  # pop: a song listed twice is written once
        if not f and tid not in seen:
            f = unmatched.pop(loose(names[tid]), None)
            if f in extras:
                extras.remove(f)
            elif f:
                by_id = {k: v for k, v in by_id.items() if v != f}
        if not f and tid not in seen and loose(names[tid]) not in (loose(e[:-4]) for e in entries):
            missing.append(names[tid])
        seen.add(tid)
        if f and f not in entries:  # Spotify may list the same song under two IDs
            entries.append(f)
    entries += sorted(list(by_id.values()) + extras)  # local-only songs at the end

    playlist = os.path.join(target_dir, f"{folder}.m3u8")
    with open(playlist, "w", encoding="utf-8") as out:
        out.write("#EXTM3U\n")
        for f in entries:
            out.write(f"#EXTINF:{durations[f]},{f[:-4]}\n{f}\n")
    print(f"[+] {playlist}: {len(entries)} songs"
          + "".join(f"\n    not downloaded: {m}" for m in missing))


def main():
    folders = sys.argv[1:] or sorted(
        d for d in os.listdir(BASE_DIR)
        if os.path.isfile(os.path.join(BASE_DIR, d, f"{d}.spotdl")))
    for folder in folders:
        generate(folder)


if __name__ == "__main__":
    main()
