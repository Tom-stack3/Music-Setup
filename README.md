# Music Setup

Download Spotify playlists with `spotdl`, and copy only the new songs to a phone or USB drive.

## Requirements

- [`spotdl`](https://github.com/spotDL/spotify-downloader), a version that supports `--prompt-missing`
- `ffmpeg`
- Python 3 with `mutagen` (`pip install mutagen`)
- For copying to an Android phone: Linux with `gio` and MTP support (GVfs)

## Usage

1. Add songs to your playlists on Spotify.
2. Download the new songs and update the playlist files:
   ```bash
   ./sync.sh
   ```
   If a song can't be found, paste a YouTube link, or press Enter to skip it.
3. Connect the phone (unlocked, in file transfer mode) and/or plug in a USB drive.
4. Copy the new songs:
   ```bash
   ./transfer.py --dry-run   # preview
   ./transfer.py             # copy to everything that is connected
   ```

If the devices already have all your current songs, run `./transfer.py --baseline` once before the first transfer.

### Transfer options

| Command | What it does |
| --- | --- |
| `./transfer.py phone` | Only the phone |
| `./transfer.py usb` | Only USB drives |
| `./transfer.py usb --all` | Ignore the log, for a new or emptied drive |
| `./transfer.py --dest DIR` | Copy into a specific directory |
| `./transfer.py --baseline` | Mark all current songs as already on every device |

### Troubleshooting

- **Phone not found:** unlock it, choose file transfer in its USB settings, wait a few seconds and try again.
- **A deleted song isn't copied again:** it is still in the log. Use `--all`.

## Scripts

- `sync.sh` to sync all playlist music folders with the corresponding Spotify playlist, then run `gen-m3u8-files.sh`
    - Note that songs that are no longer present in the Spotify playlist will not be deleted (`--sync-without-deleting`). This allows to download additional songs that are not present in Spotify or not found by `spotdl` automatically.
    - Songs whose name changed on Spotify are recognized by the Spotify link stored in the mp3 (`--scan-for-songs`), so they are not downloaded again
- `spotdl-cached.py` is used by `sync.sh` to make syncing fast: it runs `spotdl`, but only looks up songs that aren't in the `.spotdl` file yet
- `gen-m3u8-files.sh` to generate `<Folder>.m3u8` for each folder that has a `<Folder>.spotdl` (or only the folders given as arguments)
    - Songs are in Spotify playlist order, matched to files by the Spotify track URL embedded in each mp3, so renamed artists don't break it. mp3s not in the Spotify playlist are appended at the end.
- `transfer.py` to copy only the new songs to a connected phone and/or USB drives
    - What was copied to each device is logged in `transferred.tsv` (in `Music/`), so songs are never transferred twice. Nothing is ever deleted from the devices.

To download a song that `spotdl` isn't able to download automatically, use:
```bash
spotdl download "https://www.youtube.com/watch?v=dQw4w9WgXcQ|https://open.spotify.com/track/4PTG3Z6ehGkBFwjybzWkR8"
```

## Configuration file

`sync.sh` uses a configuration file named `playlists.conf`, in the `Music` folder, in the following format:
```
<Playlist name>=<Spotify playlist id>
```

For example:
```
Cool=7djoSwkPCKfWpNUpB447c2
Cool2=1uaPGipCTy3BmDJmS6Csjd
```

## Folder structure

```bash
Music/
├── music-setup
│   ├── gen-m3u8-files.py
│   ├── gen-m3u8-files.sh
│   ├── README.md
│   ├── spotdl-cached.py
│   ├── sync.sh
│   └── transfer.py
├── playlists.conf
├── transferred.tsv
├── Playlist-1
└── Playlist-2
```

## References

- [spotdl repository](https://github.com/spotDL/spotify-downloader)
    - Quating from it:
    > Note Users are responsible for their actions and potential legal consequences. We do not support unauthorized downloading of copyrighted material and take no responsibility for user actions.
