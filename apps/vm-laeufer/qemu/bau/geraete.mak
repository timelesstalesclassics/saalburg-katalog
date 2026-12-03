# Geräteauswahl des QEMU im VM-Läufer (Saalburg): configs/devices/x86_64-softmmu/saalburg.mak,
# gebaut mit --without-default-devices --with-devices-x86_64=saalburg (bauen.sh).
# Nur, was die Test-VMs von Saalburg, die Bau-VM und die kleinen VMs der KVM-Prüfungen nutzen.
# Was hier fehlt, gibt es im Läufer-QEMU nicht: braucht ein Test ein neues Gerät, wird es hier
# eingetragen, QEMU neu gebaut und die Läufer-Version erhöht.

# Maschine: nur Q35 (ICH9, AHCI mit IDE-Bus ide.0–5, PS/2, ISA-Seriell, fw_cfg mit DMA, ramfb)
CONFIG_Q35=y
# HPET wie auf echten PCs (Zeitgeber im Gast wie auf dem Mini-PC)
CONFIG_HPET=y

# Grafik: Standard-VGA (Vorgabe von q35), virtio-gpu-pci (Wayland/dmabuf-Tests), ati-vga (test_pc)
CONFIG_VGA_PCI=y
CONFIG_ATI_VGA=y
CONFIG_VIRTIO_PCI=y
CONFIG_VIRTIO_GPU=y

# Bau-VM: virtio-blk, virtio-net, virtio-rng
CONFIG_VIRTIO_BLK=y
CONFIG_VIRTIO_NET=y
CONFIG_VIRTIO_RNG=y

# Netzkarten der Tests (-nic user,model=…): e1000e (Vorgabe), e1000, rtl8139 (test_pc)
CONFIG_E1000_PCI=y
CONFIG_E1000E_PCI_EXPRESS=y
CONFIG_RTL8139_PCI=y

# Platten: NVMe (Test-SSD), USB-Stick/-Platte (usb-storage, usb-uas mit scsi-hd)
CONFIG_NVME_PCI=y
CONFIG_USB_XHCI_PCI=y
CONFIG_USB_STORAGE_CLASSIC=y
CONFIG_USB_STORAGE_UAS=y

# Eingabe und Ton: usb-kbd/usb-mouse, Intel HDA (ich9-intel-hda, hda-duplex), USB-Lautsprecher
CONFIG_USB_HID=y
CONFIG_USB_AUDIO=y
CONFIG_HDA=y
