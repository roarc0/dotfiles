#!/usr/bin/env sh
# Run as root: sudo ./fix-bluetooth.sh
# Allows the HA container to access bluez over system DBus.
set -e

tee /etc/dbus-1/system.d/homeassistant-bluetooth.conf > /dev/null << 'EOF'
<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-BUS Bus Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig>
  <policy context="default">
    <allow send_destination="org.bluez"/>
    <allow send_interface="org.freedesktop.DBus.ObjectManager"/>
    <allow send_interface="org.bluez.GattCharacteristic1"/>
    <allow send_interface="org.bluez.GattDescriptor1"/>
  </policy>
</busconfig>
EOF

systemctl reload dbus
echo "done — restart homeassistant: systemctl --user restart homeassistant"
