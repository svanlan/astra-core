# ATLAS provisioning

This profile is for Samsung SM-X230, Android user 0. Install the signed ASTRA
build in place before applying it. Build 54 adds an opt-in Home activity.
SOVEREIGN must not use this profile.

From this directory use `./optimize.sh apply SERIAL ABSOLUTE_STATE_DIRECTORY`.
The script records original package enablement, the Home activity, and ASTRA's
battery exemption in the state directory. Keep that directory on the
maintenance Mac. Reapplying uses the original saved values. Only the packages
explicitly listed in `packages.txt` are disabled. Existing display timeout
and charging settings are preserved.

To enter Android settings, use the system quick settings gear or authorized
ADB with `adb -s SERIAL shell am start -a android.settings.SETTINGS`.
Use `./optimize.sh rollback SERIAL ABSOLUTE_STATE_DIRECTORY` to restore
the prior Home, package and battery settings without clearing ASTRA data.
Keep Android's existing lock-screen security. Android starts the selected
Home app when the user can enter the device after boot.
