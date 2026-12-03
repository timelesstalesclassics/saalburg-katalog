#!/bin/sh
# Schlankes QEMU für den VM-Läufer (Saalburg) aus dem Quelltext bauen.
#
#   bauen.sh <quellordner> <ziel> [<patch> …]
#
# Läuft in einer Alpine-Wurzel (musl) mit build-base, linux-headers, python3, meson, samurai,
# pkgconf, py3-setuptools/-wheel/-pip, bash, perl, bzip2, glib-dev, pixman-dev, zlib-dev,
# libslirp-dev. <quellordner> ist das entpackte
# QEMU-Archiv; die Patches (die von Alpine, in der Reihenfolge des APKBUILD) wendet dieses
# Skript an, danach die eigenen *.patch neben diesem Skript. Ergebnis in <ziel>:
#   bin/qemu-system-x86_64, bin/qemu-img   (gestrippt, ohne Debug-Infos)
#   share/qemu/<firmware>                   nur die Firmware, die die Geräte unten brauchen
# Danach kommen die gebrauchten Bibliotheken (außer musl) nach lib/, RUNPATH $ORIGIN per patchelf.
#
# Gebaut wird nur x86_64-softmmu, nur KVM und TCG, Usernet (libslirp), Bildpuffer (pixman,
# für screendump), Ton nur „wav“/„none“; ohne Oberflächen (GTK/SDL/VNC/Spice/curses), ohne
# Audio-Treiber, ohne Module, ohne 9p/vhost/Xen/TPM/Plugins, ohne die meisten Abbild-Formate
# (qemu-img kann raw und qcow2). Geräte: geraete.mak (--without-default-devices).
set -eu
Q="$1"
Z="$2"
shift 2
HIER="$(cd "$(dirname "$0")" && pwd)"
cd "$Q"
for p in "$@" "$HIER"/*.patch; do
  [ -f "$p" ] || continue
  echo "==> Patch $(basename "$p")"
  patch -p1 -s < "$p"
done
cp "$HIER/geraete.mak" configs/devices/x86_64-softmmu/saalburg.mak
mkdir -p b
cd b
../configure --prefix=/usr --libexecdir=/usr/lib/qemu --sysconfdir=/etc --localstatedir=/var \
  --python=/usr/bin/python3 --target-list=x86_64-softmmu \
  --without-default-features --without-default-devices --with-devices-x86_64=saalburg \
  --enable-kvm --enable-tcg --enable-slirp --enable-pixman --enable-tools --enable-pie \
  --audio-drv-list= --disable-docs --disable-debug-info --disable-werror \
  --disable-install-blobs --disable-download
ninja -j"$(nproc)" qemu-system-x86_64 qemu-img
mkdir -p "$Z/bin" "$Z/share/qemu"
strip -o "$Z/bin/qemu-system-x86_64" qemu-system-x86_64
strip -o "$Z/bin/qemu-img" qemu-img
# Firmware (Quelltext unter roms/ im QEMU-Archiv): SeaBIOS (bios-256k.bin, Start mit -kernel:
# linuxboot_dma.bin, kvmvapic.bin), OVMF/edk2 für UEFI, VGA-BIOS der Grafikkarten oben,
# iPXE-Option-ROMs der Netzkarten oben (QEMU lädt sie für jede Karte)
cd "$Q/pc-bios"
for f in bios-256k.bin kvmvapic.bin linuxboot_dma.bin vgabios-stdvga.bin vgabios-ati.bin vgabios-ramfb.bin \
         efi-e1000.rom efi-e1000e.rom efi-rtl8139.rom efi-virtio.rom; do
  cp "$f" "$Z/share/qemu/$f"
done
for f in edk2-x86_64-code.fd edk2-i386-vars.fd; do
  bzip2 -dc "$f.bz2" > "$Z/share/qemu/$f"
done
chmod 644 "$Z"/share/qemu/*
"$Z/bin/qemu-system-x86_64" --version | head -1
