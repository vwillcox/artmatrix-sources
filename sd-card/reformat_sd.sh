#!/bin/bash
# Reformat the Art Matrix's SD card to its full size, keeping the Art Matrix files. For macOS.
#
# The card is a 32 GB Raspberry Pi OS card: partition 1 is a 256 MB FAT32 boot partition
# (the only part the Art Matrix can see; the plugin folders live there) and partition 2 is a
# 31.6 GB Linux root it can't read. This turns it into one FAT32 partition over the whole card.
#
# Run it on the Mac with the card in its reader (not in the Art Matrix). Over SSH, use -t so
# sudo and the "type the name" question can ask you:
#     scp reformat_sd.sh mac:          then      ssh -t mac ./reformat_sd.sh
#     ./reformat_sd.sh                 finds the card itself
#     ./reformat_sd.sh disk4           or name the card yourself (diskutil list shows it)
#     CHECK_ONLY=1 ./reformat_sd.sh    backs up and shows what would be copied back, erases nothing
#     FULL_IMAGE=1 ./reformat_sd.sh    also keeps a gzipped image of the whole card first
#                                      (reads all 32 GB, Raspberry Pi OS included; slow;
#                                      press Ctrl-T to see how far it has got)
#
# What it does, stopping at the first problem:
#   1. copies every file on the FAT partition to ~/artmatrix-sd-backup/<date-time>/files and
#      checks the copy against the card with SHA-256
#   2. asks you to type the card's name before erasing anything
#   3. erases the card: one MBR partition, FAT32 (not exFAT: the Art Matrix can't read exFAT),
#      32 KB clusters as the SD standard uses at 32 GB, label ARTMATRIX
#   4. copies the Art Matrix files back (everything except the Raspberry Pi boot files, which
#      stay in the backup) and checks them against the backup with SHA-256
#   5. tidies away the Mac's hidden files and ejects the card, ready for the Art Matrix
set -euo pipefail

LABEL=ARTMATRIX
BACKUP_ROOT="$HOME/artmatrix-sd-backup"
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

say() { printf '\n== %s\n' "$*"; }
die() { printf '\nSTOPPED: %s\n' "$*" >&2; exit 1; }

[ "$(uname)" = Darwin ] || die "this is the macOS version; run it on the Mac"

# Raspberry Pi boot files and the Mac's own hidden files: kept in the backup, not copied back.
leave_out() {
  case "$1" in
    bootcode.bin | start*.elf | fixup*.dat | kernel*.img | *.dtb | overlays | config.txt | \
    cmdline.txt | issue.txt | COPYING.linux | LICENCE.broadcom | LICENSE.oracle | ssh | \
    userconf.txt | wpa_supplicant.conf | "System Volume Information" | \
    ._* | .DS_Store | .Spotlight-V100 | .fseventsd | .Trashes | .TemporaryItems | \
    .metadata_never_index) return 0 ;;
  esac
  return 1
}

info() { # disk key -> value from `diskutil info`, empty if missing
  diskutil info -plist "$1" > "$TMP/info.plist" 2> /dev/null || return 0
  /usr/libexec/PlistBuddy -c "Print :$2" "$TMP/info.plist" 2> /dev/null || true
}

partition_count() { diskutil list "$1" | awk '$1 ~ /^[1-9][0-9]*:$/' | wc -l | tr -d ' '; }

looks_like_card() { # disk -> true if removable/external/SD, 8-130 GB, physical
  local size
  [ "$(info "$1" WholeDisk)" = true ] || return 1
  [ "$(info "$1" VirtualOrPhysical)" != Virtual ] || return 1
  size=$(info "$1" Size)
  [ -n "$size" ] && [ "$size" -ge 8000000000 ] && [ "$size" -le 130000000000 ] || return 1
  [ "$(info "$1" Internal)" = false ] || [ "$(info "$1" RemovableMedia)" = true ] ||
    [ "$(info "$1" BusProtocol)" = "Secure Digital" ]
}

mounted_at() { info "$1" MountPoint; }

# ---- 1. find the card -------------------------------------------------------------------
DISK="${1:-}"
DISK="${DISK#/dev/}"
if [ -z "$DISK" ]; then
  found=()
  for d in $(diskutil list physical | awk '/^\/dev\/disk[0-9]+ / {sub("/dev/", "", $1); print $1}'); do
    if looks_like_card "$d"; then found+=("$d"); fi
  done
  [ "${#found[@]}" -gt 0 ] || die "no SD card found. Put it in the reader, wait a few seconds and run this again (diskutil list shows what the Mac sees)."
  [ "${#found[@]}" -eq 1 ] || die "more than one possible card (${found[*]}). Run it again with the card's name, e.g. ./reformat_sd.sh ${found[0]}"
  DISK="${found[0]}"
fi

[[ $DISK =~ ^disk[0-9]+$ ]] || die "give the whole card, like disk4 (not disk4s1)"
looks_like_card "$DISK" || die "$DISK doesn't look like an SD card (removable, 8-130 GB); refusing to touch it"
[ "$DISK" != "$(info / ParentWholeDisk)" ] || die "$DISK is the Mac's own disk"

SIZE=$(info "$DISK" Size)
GB=$(awk -v b="$SIZE" 'BEGIN {printf "%.1f", b / 1e9}')
NAME=$(info "$DISK" MediaName)
P1="${DISK}s1"

say "Card: /dev/$DISK, $GB GB${NAME:+, $NAME}"
diskutil list "$DISK"

[ "$(info "$P1" FilesystemType)" = msdos ] ||
  die "partition 1 of $DISK is not FAT, so this doesn't look like the Art Matrix card. Nothing was changed."

P1_SIZE=$(info "$P1" Size)
if [ "$(partition_count "$DISK")" -eq 1 ] && [ "$P1_SIZE" -gt $((SIZE / 10 * 9)) ] && [ -z "${FORCE:-}" ]; then
  die "the card is already one FAT partition over its whole size. Nothing to do (FORCE=1 redoes it anyway)."
fi

# ---- 2. back it up ----------------------------------------------------------------------
SRC=$(mounted_at "$P1")
if [ -z "$SRC" ]; then
  diskutil mount readOnly "$P1" > /dev/null || die "could not mount $P1"
  SRC=$(mounted_at "$P1")
fi
[ -n "$SRC" ] || die "could not find where $P1 is mounted"
ls "$SRC" > /dev/null 2>&1 || die "macOS won't let this session read the card. Over SSH: on the Mac open System Settings > General > Sharing > Remote Login (i), turn on \"Allow full disk access for remote users\", then run this again."

BK="$BACKUP_ROOT/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BK/files"
USED_K=$(du -sk "$SRC" | cut -f1)
FREE_K=$(df -k "$BACKUP_ROOT" | awk 'NR == 2 {print $4}')
[ "$FREE_K" -gt $((USED_K * 2)) ] || die "not enough space in $BACKUP_ROOT for the backup"

say "Backing up $((USED_K / 1000)) MB from the card to $BK/files"
diskutil list "$DISK" > "$BK/old-layout.txt"
COPYFILE_DISABLE=1 rsync -rt "$SRC"/ "$BK/files"/
(cd "$SRC" && find . -type f -exec shasum -a 256 {} +) > "$BK/card.sha256"
(cd "$BK/files" && shasum -a 256 --status -c "$BK/card.sha256") ||
  die "the backup doesn't match the card. Nothing was erased; try again."
echo "backup checked: $(wc -l < "$BK/card.sha256" | tr -d ' ') files match the card"

keep=()
left=0
while IFS= read -r -d '' entry; do
  name=${entry#./}
  if leave_out "$name"; then left=$((left + 1)); else keep+=("$name"); fi
done < <(cd "$BK/files" && find . -mindepth 1 -maxdepth 1 -print0)

say "Will copy back to the new card (the Art Matrix files):"
if [ "${#keep[@]}" -gt 0 ]; then printf '  %s\n' "${keep[@]}"; else echo "  (nothing)"; fi
echo "Raspberry Pi boot files left in the backup only: $left items"

if [ -n "${FULL_IMAGE:-}" ]; then
  diskutil unmountDisk "/dev/$DISK" > /dev/null
  say "Saving an image of the whole card to $BK/whole-card.img.gz (reads all $GB GB; Ctrl-T shows progress)"
  sudo dd if="/dev/r$DISK" bs=4m | gzip -1 > "$BK/whole-card.img.gz"
fi

if [ -n "${CHECK_ONLY:-}" ]; then
  diskutil unmountDisk "/dev/$DISK" > /dev/null
  say "CHECK_ONLY: backup made in $BK, nothing erased."
  exit 0
fi

# ---- 3. erase and format ----------------------------------------------------------------
diskutil unmountDisk "/dev/$DISK" > /dev/null || die "could not unmount the card (is a Finder window or app using it?)"
printf '\nThis ERASES everything on /dev/%s (%s GB%s), including the Raspberry Pi OS on its\n' "$DISK" "$GB" "${NAME:+, $NAME}"
printf 'second partition. The files above are safe in %s.\n' "$BK"
printf 'Type %s to erase and reformat it, or anything else to stop: ' "$DISK"
read -r answer
[ "$answer" = "$DISK" ] || die "nothing was erased."

sudo -v
say "Reformatting /dev/$DISK as one FAT32 partition"
sudo diskutil eraseDisk FAT32 "$LABEL" MBRFormat "/dev/$DISK" > /dev/null
# diskutil picks its own cluster size; redo the file system with 32 KB clusters
diskutil unmount "$P1" > /dev/null 2>&1 || true
sudo newfs_msdos -F 32 -c 64 -v "$LABEL" "/dev/r$P1" > /dev/null
[ -n "$(mounted_at "$P1")" ] || diskutil mount "$P1" > /dev/null ||
  die "could not mount the new partition; the backup is safe in $BK"
NEW=$(mounted_at "$P1")
[ -n "$NEW" ] || die "could not find the new partition; the backup is safe in $BK"
touch "$NEW/.metadata_never_index"   # keep Spotlight off the card
diskutil list "$DISK"

# ---- 4. copy the Art Matrix files back --------------------------------------------------
if [ "${#keep[@]}" -gt 0 ]; then
  say "Copying the Art Matrix files back"
  : > "$BK/restored.sha256"
  for name in "${keep[@]}"; do
    (cd "$BK/files" && cp -RX "./$name" "$NEW/")
    (cd "$BK/files" && find "./$name" -type f -exec shasum -a 256 {} +) >> "$BK/restored.sha256"
  done
  (cd "$NEW" && shasum -a 256 --status -c "$BK/restored.sha256") ||
    die "the copied-back files don't match the backup. The backup is safe in $BK."
  echo "copy checked: $(wc -l < "$BK/restored.sha256" | tr -d ' ') files match the backup"
fi

# ---- 5. tidy up and eject ---------------------------------------------------------------
find "$NEW" \( -name '._*' -o -name .DS_Store \) -type f -delete 2> /dev/null || true
rm -rf "$NEW/.Spotlight-V100" "$NEW/.fseventsd" "$NEW/.Trashes" "$NEW/.TemporaryItems" 2> /dev/null || true
sync
df -h "$NEW" | awk 'NR == 2 {print "new card: " $2 " total, " $4 " free"}'
diskutil eject "/dev/$DISK" > /dev/null || die "could not eject; eject it in Finder before taking it out"
say "Done. The card is ejected and safe to take out. Put it back in the Art Matrix."
echo "Backup kept on the Mac in $BK"
