"""Run spotdl, reusing the song details already stored in the .spotdl sync file.

On every sync, spotdl looks up each song of the playlist on Spotify again, one by one,
even when it was downloaded long ago. This only looks up songs that are new to the
sync file. Takes the same arguments as spotdl; run by sync.sh with spotdl's own Python.
"""
import json
import sys

from spotdl import console_entry_point
from spotdl.types.song import Song
from spotdl.utils import search

NEEDED = ("name", "artists", "genres", "disc_count", "tracks_count", "track_number",
          "album_id", "album_artist")


def load_cache(args):
    cache = {}
    for path in args:
        if path.endswith(".spotdl"):
            try:
                with open(path, encoding="utf-8") as f:
                    songs = json.load(f)["songs"]
            except (OSError, ValueError, KeyError, TypeError):
                continue
            for song in songs:
                if all(song.get(key) is not None for key in NEEDED):
                    cache[song["url"]] = song
    return cache


def use_cache(cache):
    lookup = search.reinit_song  # spotdl's own function: asks Spotify

    def reinit_song(song):
        known = cache.get(song.url)
        if known is None:
            return lookup(song)
        # Same rule as spotdl: the playlist's data wins, the rest is filled in
        data = song.json
        for key in data:
            if data[key] is None and key != "download_url":
                data[key] = known.get(key)
        return Song(**data)

    search.reinit_song = reinit_song


if __name__ == "__main__":
    use_cache(load_cache(sys.argv[1:]))
    sys.argv[0] = "spotdl"
    sys.exit(console_entry_point())
