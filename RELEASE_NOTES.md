# Release notes

## v1.3 (LPB130 build)

**This version is specific to the LPB130 module** (`__LPXX30__` target, SDK 1.52, image sized
for the LPB130). It has not been built or tested for the other targets. Full details and the
reasons for each change: [docs/v1.3-lpb130.md](docs/v1.3-lpb130.md).

### Why
Modules (and a WiFi printer) shown as connected to the WiFi became unreachable from the PCs
until the router (TP-Link Archer MR600, 2.4GHz) was rebooted. A static ARP entry on the PC
made them reachable again and the modules were missing from the router's WiFi client list:
the router stops delivering ARP broadcasts to a WiFi client. A router defect that the
modules can only work around.

### New
- **Periodic ARP announcements** (`src/arp.c`): a gratuitous ARP and an ARP request to the
  gateway, 2 s after the module gets its address and then every *Refresh ARP frequency*
  (default 5 minutes). Sent by the module, so independent of the broken direction. Static IP
  and DHCP. Effectiveness on the Archer MR600 not yet proven; a PC whose ARP entry expired
  (module off for a long time) may still need a permanent entry.
- **Refresh ARP frequency** on `/config_network`: 1 to 1440 minutes, applied at once, kept in
  flash and in the exported config (`arp_period`). Stored at the end of the config structure:
  modules upgraded from v1.2 keep their settings.
- **`tools/hfeasy_control.html`**: standalone page to drive all the modules (states, bulk
  ON/OFF, same crontab on the selection, add/edit/remove modules, spinner per module, ARP
  commands to pin the modules' MAC addresses on the PC). Needs *Enable CORS* ticked and
  *HTTP auth* unticked on the modules. See the README and the document above.

### Build
- Image 598 768 / 602 112 bytes (margin 3 344 bytes).

## v1.2

### Fixes
- **Cron starts after the NTP sync.** At boot the crontab is no longer loaded
  before the clock is valid. Guards: if NTP is disabled (`AT+NTPEN`) the cron
  starts right away; if no sync happens within 120 s, it starts anyway. The web
  interface is never blocked by the wait. Actions never run while the clock is
  not valid.
- Fixed garbage system time on the SDK 4.13 / gcc 7 toolchain (64-bit
  `time_t`): the time is now read directly (`hf_time()`).
- The `/log` page keeps more history (3 KB ring buffer, oldest lines dropped).
- Fixed the build with gcc-arm-none-eabi 7-2018-q2 (`AR`, missing `unistd.h`).

### New
- **Export config** (main page): downloads a JSON file with the HFeasy
  settings, GPIO configuration, IP/NTP/access point settings, crontab and the
  date and time of the export. The Wi-Fi SSID and keys are **not** exported.
  File name: `hfeasy-config_<name>_<YYYYMMDD-HHMMSS>.json`.
- **Import config**: restores such a file. Network settings (Wi-Fi mode, IP,
  DNS, access point, web login) are only applied when the option is checked.
  Nothing is written to flash until "Save to flash and restart" is clicked.
- **Export module web pages**: downloads the web partition of the module as a
  `.zip`, to restore a module broken by "Upgrade customized webpage". The
  default pages are provided in `web/` (see `web/README.md`).
- **Crontab** up to 299 characters (was 99), edited through a POST form.
  New examples on `/timer`: Mon-Fri and Sat-Sun slots, with the reminder that
  times are UTC + the timezone set on the NTP page.
- **Upgrade page** (`/upgrade`) with a clear warning: "Upgrade customized
  webpage" replaces the default upgrade page and can make the module
  unreachable.
- Build date shown on the main page and in the export.
- `tools/hf_smartlink.py`: sends the WiFi credentials to a Hi-Flying module in
  SmartLink mode (factory firmware, no manufacturer app needed), see README.
- `tools/build.sh`: reproducible build and web upgrade image on Linux/WSL
  (`--setup`, `--name`, `--songs`).
- `tools/hf_smartlink.py`: sends the WiFi credentials to a Hi-Flying module in
  SmartLink mode (factory firmware, no manufacturer app needed), see README.

### Notes
- The LPB130 code area is 588 KB: the image is checked by `tools/build.sh`
  (larger images are silently refused by the module upgrade). Buzzer melodies
  do not fit and are disabled by default; use `tools/build.sh --songs` or
  `make BUZZER_SONGS=1` for other modules.
- After a failed upgrade, power-cycle the module before trying again.
- Stored configuration is unchanged (same layout, `cron_more` appended at the
  end): upgrading keeps the existing settings.
