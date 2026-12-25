#!/usr/bin/env python3
"""Copy only the songs a device doesn't have yet, and remember what was copied.

Usage:
  transfer.py                 copy new songs to every connected phone / USB drive
  transfer.py phone|usb       only the phone, or only USB drives
  transfer.py --dry-run       show what would be copied, change nothing
  transfer.py --all           ignore the log (for a new or emptied device);
                              files already on the device are still skipped
  transfer.py --dest DIR      copy into this directory instead of detecting devices
  transfer.py --baseline      record every current song as already on all devices

The log is ~/Music/transferred.tsv. Each device has its own entries; entries with
device "*" (made by --baseline) count for every device.
Only folders with a <Folder>.spotdl are transferred.
"""
import argparse
import datetime
import filecmp
import getpass
import glob
import os
import shutil
import subprocess
import sys
import unicodedata

BASE_DIR = os.environ.get("MUSIC_DIR", os.path.expanduser("~/Music"))
LOG_FILE = os.path.join(BASE_DIR, "transferred.tsv")
HEADER = "transferred\tdevice\tdownloaded\tsong\n"


def norm(path):
    return unicodedata.normalize("NFC", path)


def playlist_folders():
    return sorted(d for d in os.listdir(BASE_DIR)
                  if os.path.isfile(os.path.join(BASE_DIR, d, f"{d}.spotdl")))


def local_songs(folders):
    return [os.path.join(d, f) for d in folders
            for f in sorted(os.listdir(os.path.join(BASE_DIR, d)))
            if f.lower().endswith(".mp3")]


def read_log():
    """Return {device: {song, ...}}."""
    done = {}
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, encoding="utf-8") as log:
            next(log, None)
            for line in log:
                parts = line.rstrip("\n").split("\t", 3)
                if len(parts) == 4:
                    done.setdefault(parts[1], set()).add(parts[3])
    return done


def write_log(device, songs):
    new = not os.path.exists(LOG_FILE)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(LOG_FILE, "a", encoding="utf-8") as log:
        if new:
            log.write(HEADER)
        for song in songs:
            mtime = os.path.getmtime(os.path.join(BASE_DIR, song))
            day = datetime.date.fromtimestamp(mtime)
            log.write(f"{now}\t{device}\t{day}\t{norm(song)}\n")


def find_phones():
    for mount in glob.glob(f"/run/user/{os.getuid()}/gvfs/mtp:host=*"):
        name = os.path.basename(mount).split("=", 1)[1]
        try:
            storages = sorted(os.listdir(mount))
        except OSError:
            storages = []
        roots = [os.path.join(mount, s, "Music") for s in storages]
        roots = [r for r in roots if os.path.isdir(r)]
        if roots:
            yield f"phone:{name}", roots[0]
        else:
            print(f"[-] Phone '{name}' has no readable Music folder. "
                  "Is it unlocked and set to file transfer?")


def find_usbs(folders):
    for mount in sorted(glob.glob(f"/run/media/{getpass.getuser()}/*")):
        if not os.path.ismount(mount):
            continue
        uuid = subprocess.run(["findmnt", "-no", "UUID", mount],
                              capture_output=True, text=True).stdout.strip()
        # Use the place that already holds the playlists: the drive itself or Music/
        in_music = any(os.path.isdir(os.path.join(mount, "Music", d)) for d in folders)
        root = os.path.join(mount, "Music") if in_music else mount
        yield f"usb:{os.path.basename(mount)}:{uuid}", root


def copy(src, dst):
    if "/gvfs/" in dst:  # ordinary writes are unreliable over MTP, gio's are not
        if not os.path.isdir(os.path.dirname(dst)):
            subprocess.run(["gio", "mkdir", os.path.dirname(dst)], check=True)
        subprocess.run(["gio", "copy", src, dst], check=True)
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    part = dst + ".part"
    try:
        shutil.copyfile(src, part)
        os.replace(part, dst)
    finally:
        if os.path.exists(part):
            os.remove(part)


def same_size(src, dst):
    return os.path.isfile(dst) and os.path.getsize(src) == os.path.getsize(dst)


def transfer(device, root, folders, done, args):
    print(f"[+] {device} -> {root}")
    known = set() if args.all else done.get("*", set()) | done.get(device, set())
    new = [s for s in local_songs(folders) if norm(s) not in known]
    copied = present = failed = 0
    for song in new:
        src, dst = os.path.join(BASE_DIR, song), os.path.join(root, song)
        try:
            exists = same_size(src, dst)
            if args.dry_run:
                print(f"    {'already there' if exists else 'would copy'}: {song}")
            elif not exists:
                print(f"    copying: {song}")
                copy(src, dst)
            if not args.dry_run and norm(song) not in done.get(device, set()):
                write_log(device, [song])
            present += exists
            copied += not exists
        except (OSError, subprocess.CalledProcessError) as e:
            failed += 1
            print(f"[-] Failed: {song}: {e}")

    playlists = 0
    for d in folders:
        name = os.path.join(d, f"{d}.m3u8")
        src, dst = os.path.join(BASE_DIR, name), os.path.join(root, name)
        try:
            if not os.path.isfile(src) or (
                    os.path.isfile(dst) and filecmp.cmp(src, dst, shallow=False)):
                continue
            if not args.dry_run:
                copy(src, dst)
            playlists += 1
        except (OSError, subprocess.CalledProcessError) as e:
            failed += 1
            print(f"[-] Failed: {name}: {e}")

    if not args.dry_run and "/gvfs/" not in root:
        print("    finishing writes...")
        os.sync()
    verb = "to copy" if args.dry_run else "copied"
    print(f"[+] {copied} new songs {verb}, {present} already there, "
          f"{playlists} playlist files {verb}, {failed} failed\n")
    return failed == 0


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("kind", nargs="?", choices=["phone", "usb"])
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--all", action="store_true")
    p.add_argument("--dest")
    p.add_argument("--baseline", action="store_true")
    args = p.parse_args()

    folders = playlist_folders()
    done = read_log()
    if args.baseline:
        songs = [s for s in local_songs(folders) if norm(s) not in done.get("*", set())]
        if not args.dry_run:
            write_log("*", songs)
        print(f"[+] {len(songs)} songs {'to mark' if args.dry_run else 'marked'} "
              "as already transferred")
        return 0

    if args.dest:
        if not os.path.isdir(args.dest):
            print(f"[-] '{args.dest}' is not a directory")
            return 1
        dest = os.path.abspath(args.dest)
        devices = [(f"dir:{dest}", dest)]
    else:
        devices = []
        if args.kind != "usb":
            devices += find_phones()
        if args.kind != "phone":
            devices += find_usbs(folders)
    if not devices:
        print("[-] No phone or USB drive found. Connect it and open it in the file manager.")
        return 1
    results = [transfer(dev, root, folders, done, args) for dev, root in devices]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
