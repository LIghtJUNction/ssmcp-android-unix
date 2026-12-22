#!/system/bin/sh
# A runtime-only companion. No service, privileged wrapper, or policy changes.
[ "$ARCH" = arm64 ] && [ "$API" -ge 26 ] || abort "SSMCP Unix requires ARM64 Android 8+ (API 26)"
for f in bash busybox jq rg; do
    [ -s "$MODPATH/bin/$f" ] && [ -f "$MODPATH/bin/$f" ] && [ ! -L "$MODPATH/bin/$f" ] ||
        abort "Missing runtime binary: $f"
    set_perm "$MODPATH/bin/$f" 0 0 0755
done
[ "$(cat "$MODPATH/runtime-api")" = 1 ] || abort "Unsupported runtime API"
set_perm "$MODPATH" 0 0 0755
set_perm "$MODPATH/bin" 0 0 0755
set_perm "$MODPATH/runtime-api" 0 0 0644
ui_print "SSMCP Unix companion installed. Reboot to activate; SSMCP shell policy unchanged."
