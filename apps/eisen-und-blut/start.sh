#!/bin/sh
# Start unter Saalburg: mit einer Radeon-Grafikkarte über Vulkan (Stufe Ultra möglich, Treiber liegt im
# Paket), sonst über OpenGL. Klappt ein Start mit Vulkan nicht, nimmt der nächste OpenGL.
cd "$(dirname "$0")" || exit 1
zeichen="$HOME/vulkan-start"
radeon=nein
for d in /sys/class/drm/renderD*/device/vendor; do
  [ -r "$d" ] && read -r h < "$d" && [ "$h" = 0x1002 ] && radeon=ja
done
# Bibliotheken des Systems, die der Treiber braucht; eine neuere Saalburg-Fassung kann andere haben
for l in libLLVM.so.22.1 libSPIRV-Tools.so libdisplay-info.so.3 libdrm_amdgpu.so.1; do [ -e "/usr/lib/$l" ] || radeon=nein; done
if [ "$radeon" = ja ] && [ -f vulkan/libvulkan_radeon.so ]; then
  if [ -e "$zeichen" ]; then
    rm -f "$zeichen"
    echo "Letzter Start mit Vulkan ist nicht fertig geworden, diesmal OpenGL"
  else
    : > "$zeichen"
    export EUB_MERKZEICHEN="$zeichen" VK_DRIVER_FILES="$PWD/vulkan/radeon_icd.json"
    exec ./eisen-und-blut --main-pack eisen-und-blut.pck --display-driver wayland --rendering-method forward_plus --rendering-driver vulkan -- --fenster "$@"
  fi
fi
exec ./eisen-und-blut --main-pack eisen-und-blut.pck --display-driver wayland --rendering-method gl_compatibility --rendering-driver opengl3_es -- --fenster "$@"
