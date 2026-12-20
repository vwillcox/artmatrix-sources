#!/usr/bin/env bash
# Reformat the Art Matrix's SD card to its full size, keeping the Art Matrix files. For Linux
# (this Omarchy PC); reformat_sd.sh is the macOS version.
#
# The card is a 32 GB Raspberry Pi OS card: partition 1 is a 256 MB FAT32 boot partition
# (the only part the Art Matrix can see; the plugin folders live there) and partition 2 is a
# 31.6 GB Linux root it can't read. This turns it into one FAT32 partition over the whole card.
#
# Run it in a terminal, with the card in a card reader (not in the Art Matrix):
#     ./reformat_sd_linux.sh                 finds the card itself
#     ./reformat_sd_linux.sh /dev/sdX        or name the card yourself
#     CHECK_ONLY=1 ./reformat_sd_linux.sh    backs up and shows what would be copied back, erases nothing
#     FULL_IMAGE=1 ./reformat_sd_linux.sh    also keeps a compressed image of the whole card first
#
# What it does, stopping at the first problem:
#   1. copies every file on the FAT partition to ~/artmatrix-sd-backup/<date-time>/files and
#      checks the copy against the card with SHA-256
#   2. asks you to type the card's name before erasing anything
#   3. erases the card: one MBR partition from 4 MiB to the end, FAT32 (not exFAT: the Art
#      Matrix can't read exFAT), 32 KB clusters as the SD standard uses at 32 GB, label ARTMATRIX
#   4. copies the Art Matrix files back (everything except the Raspberry Pi boot files, which
#      stay in the backup) and checks them against the backup with SHA-256
#   5. unmounts and powers the card off, ready to go back in the Art Matrix
set -euo pipefail

LABEL=ARTMATRIX
BACKUP_ROOT="$HOME/artmatrix-sd-backup"

say() { printf '\n== %s\n' "$*"; }
die() { printf '\nSTOPPED: %s\n' "$*" >&2; exit 1; }

for tool in lsblk findmnt udisksctl rsync sha256sum parted wipefs mkfs.fat partprobe udevadm; do
  command -v "$tool" > /dev/null || die "$tool is not installed"
done

# Raspberry Pi boot files and other systems' hidden files: kept in the backup, not copied back.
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

part() { if [[ $1 =~ [0-9]$ ]]; then echo "${1}p$2"; else echo "$1$2"; fi; }
mountpoint_of() { findmnt -no TARGET --source "$1" 2> /dev/null | head -n 1; }
partitions_of() { lsblk -nlpo NAME,TYPE "$1" | awk '$2 == "part" {print $1}'; }

ensure_mounted() { # device [mount options]
  local m
  m=$(mountpoint_of "$1")
  if [ -z "$m" ]; then
    udisksctl mount -b "$1" ${2:+-o "$2"} > /dev/null || die "could not mount $1"
    m=$(mountpoint_of "$1")
  fi
  [ -n "$m" ] || die "could not find where $1 is mounted"
  echo "$m"
}

unmount_all() {
  local p
  for p in $(partitions_of "$1"); do
    if [ -n "$(mountpoint_of "$p")" ]; then
      udisksctl unmount -b "$p" > /dev/null || die "could not unmount $p (is a window open on it?)"
    fi
  done
}

# ---- 1. find the card -------------------------------------------------------------------
DEV="${1:-}"
if [ -z "$DEV" ]; then
  # whole disks that are removable, on USB or an SD slot, between 8 and 130 GB
  # (empty slots of a multi-card reader show as 0 B disks and are skipped)
  mapfile -t found < <(lsblk -dnpb -o NAME,SIZE,RM,TYPE,TRAN |
    awk '$4 == "disk" && ($3 == 1 || $5 == "usb" || $1 ~ /mmcblk/) && $2 >= 8e9 && $2 <= 1.3e11 {print $1}')
  [ "${#found[@]}" -gt 0 ] || die "no SD card found. Put it in a card reader, wait a few seconds and run this again."
  [ "${#found[@]}" -eq 1 ] || die "more than one possible card (${found[*]}). Run it again with the card's name, e.g. $0 ${found[0]}"
  DEV="${found[0]}"
fi

[ -b "$DEV" ] || die "$DEV is not a disk"
[ "$(lsblk -dno TYPE "$DEV")" = disk ] || die "$DEV is a partition; give the whole card, e.g. /dev/sdb not /dev/sdb1"
read -r SIZE RM TRAN < <(lsblk -dnb -o SIZE,RM,TRAN "$DEV" | awk '{print $1, $2, ($3 == "" ? "-" : $3)}')
if [ "$RM" != 1 ] && [ "$TRAN" != usb ] && [[ $DEV != /dev/mmcblk* ]]; then
  die "$DEV is not a removable disk; this only works on a card in a card reader"
fi
[ "$SIZE" -ge 8000000000 ] && [ "$SIZE" -le 130000000000 ] || die "$DEV is not 8-130 GB, so it isn't the SD card"
# never anything holding this computer's own system, swap, encryption or LVM
if lsblk -nlo TYPE,MOUNTPOINTS "$DEV" | grep -Eq '^(crypt|lvm)|[[:space:]](/|/boot|/boot/efi|/efi|/home|/var|\[SWAP\])$'; then
  die "$DEV holds part of this computer's system; refusing to touch it"
fi
GB=$(awk -v b="$SIZE" 'BEGIN {printf "%.1f", b / 1e9}')
MODEL=$(lsblk -dno MODEL "$DEV" | sed 's/[[:space:]]*$//')

say "Card: $DEV, $GB GB${MODEL:+, $MODEL}"
lsblk -o NAME,SIZE,FSTYPE,LABEL,MOUNTPOINTS "$DEV"

P1=$(part "$DEV" 1)
[ -b "$P1" ] && [ "$(lsblk -no FSTYPE "$P1")" = vfat ] ||
  die "partition 1 of $DEV is not FAT, so this doesn't look like the Art Matrix card. Nothing was changed."

PARTS=$(partitions_of "$DEV" | wc -l)
P1_SIZE=$(lsblk -dnbo SIZE "$P1")
if [ "$PARTS" -eq 1 ] && [ "$P1_SIZE" -gt $((SIZE * 9 / 10)) ] && [ -z "${FORCE:-}" ]; then
  die "the card is already one FAT partition over its whole size. Nothing to do (FORCE=1 redoes it anyway)."
fi

# ---- 2. back it up ----------------------------------------------------------------------
BK="$BACKUP_ROOT/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$BK/files"
SRC=$(ensure_mounted "$P1" ro)
USED=$(du -sb "$SRC" | cut -f1)
FREE=$(df -B1 --output=avail "$BACKUP_ROOT" | tail -n 1)
[ "$FREE" -gt $((USED * 2)) ] || die "not enough space in $BACKUP_ROOT for the backup"

say "Backing up $((USED / 1000000)) MB from the card to $BK/files"
lsblk -o NAME,SIZE,FSTYPE,LABEL "$DEV" > "$BK/old-layout.txt"
rsync -rt --info=progress2 "$SRC"/ "$BK/files"/ ||
  die "reading the card failed part-way (the reader or card gave read errors). Nothing was erased. Try reseating the card, or another reader."
(cd "$SRC" && find . -type f -print0 | sort -z | xargs -0 -r sha256sum) > "$BK/card.sha256" ||
  die "reading the card failed while checking the backup. Nothing was erased."
(cd "$BK/files" && sha256sum -c --quiet "$BK/card.sha256") ||
  die "the backup doesn't match the card. Nothing was erased; try again."
echo "backup checked: $(wc -l < "$BK/card.sha256") files match the card"

keep=()
left=0
while IFS= read -r -d '' entry; do
  name=${entry#./}
  if leave_out "$name"; then left=$((left + 1)); else keep+=("$name"); fi
done < <(cd "$BK/files" && find . -mindepth 1 -maxdepth 1 -print0 | sort -z)

say "Will copy back to the new card (the Art Matrix files):"
if [ "${#keep[@]}" -gt 0 ]; then printf '  %s\n' "${keep[@]}"; else echo "  (nothing)"; fi
echo "Raspberry Pi boot files left in the backup only: $left items"

if [ -n "${FULL_IMAGE:-}" ]; then
  command -v zstd > /dev/null || die "zstd is not installed (needed for FULL_IMAGE)"
  unmount_all "$DEV"
  say "Saving an image of the whole card to $BK/whole-card.img.zst (this reads all $GB GB)"
  sudo dd if="$DEV" bs=4M status=progress | zstd -T0 -3 -q -o "$BK/whole-card.img.zst"
fi

if [ -n "${CHECK_ONLY:-}" ]; then
  unmount_all "$DEV"
  say "CHECK_ONLY: backup made in $BK, nothing erased."
  exit 0
fi

# ---- 3. erase and format ----------------------------------------------------------------
unmount_all "$DEV"
printf '\nThis ERASES everything on %s (%s GB%s), including the Raspberry Pi OS on its\n' "$DEV" "$GB" "${MODEL:+, $MODEL}"
printf 'second partition. The files above are safe in %s.\n' "$BK"
printf 'Type %s to erase and reformat it, or anything else to stop: ' "$(basename "$DEV")"
read -r answer
[ "$answer" = "$(basename "$DEV")" ] || die "nothing was erased."

sudo -v
say "Reformatting $DEV as one FAT32 partition"
for p in $(partitions_of "$DEV"); do sudo wipefs -a -q "$p"; done
sudo wipefs -a -q "$DEV"
sudo parted -s -a optimal "$DEV" mklabel msdos mkpart primary fat32 4MiB 100% set 1 lba on
sudo partprobe "$DEV" 2> /dev/null || true
sudo udevadm settle
for _ in $(seq 20); do [ -b "$P1" ] && break; sleep 0.5; done
[ -b "$P1" ] || die "the new partition $P1 didn't appear. Unplug the reader, plug it back in, and copy the files from $BK/files by hand."
[ -z "$(mountpoint_of "$P1")" ] || udisksctl unmount -b "$P1" > /dev/null
sudo mkfs.fat -F 32 -s 64 -n "$LABEL" "$P1" > /dev/null ||
  die "formatting failed (the reader may be giving write errors). The backup is safe in $BK."
sudo udevadm settle
lsblk -o NAME,SIZE,FSTYPE,LABEL "$DEV"

# ---- 4. copy the Art Matrix files back --------------------------------------------------
NEW=$(ensure_mounted "$P1")
if [ "${#keep[@]}" -gt 0 ]; then
  say "Copying the Art Matrix files back"
  (cd "$BK/files" && rsync -rtR --info=progress2 -- "${keep[@]/#/./}" "$NEW"/)
  sync
  (cd "$BK/files" && find "${keep[@]/#/./}" -type f -print0 | sort -z | xargs -0 -r sha256sum) > "$BK/restored.sha256"
  # read back from the card itself, not the page cache
  udisksctl unmount -b "$P1" > /dev/null
  NEW=$(ensure_mounted "$P1")
  (cd "$NEW" && sha256sum -c --quiet "$BK/restored.sha256") ||
    die "the copied-back files don't match the backup. The backup is safe in $BK."
  echo "copy checked: $(wc -l < "$BK/restored.sha256") files match the backup"
fi
sync

# ---- 5. done ----------------------------------------------------------------------------
df -h --output=size,avail "$NEW" | tail -n 1 | awk '{print "new card: " $1 " total, " $2 " free"}'
udisksctl unmount -b "$P1" > /dev/null
udisksctl power-off -b "$DEV" > /dev/null 2>&1 || true
say "Done. The card is safe to take out. Put it back in the Art Matrix."
echo "Backup kept in $BK"
