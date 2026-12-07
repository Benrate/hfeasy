# hfeasy
Firmware for devices using the HF-LPx100 or LPB130 modules.

> **This fork's current version (v1.3) is specific to the LPB130 module.** It adds periodic ARP
> announcements (workaround for a WiFi router that stops delivering ARP broadcasts) and a
> control page for several modules. It has not been built or tested for the other targets.
> What changed and why: [docs/v1.3-lpb130.md](docs/v1.3-lpb130.md), [RELEASE_NOTES.md](RELEASE_NOTES.md).

You can contribute to this project by:
- Developing code and submit PR's
- Posting photos/info to support new devices
- Sending beer money to Revolut tag [@ljalves](http://revolut.me/ljalves) (or click)

# Implemented Features:
* MQTT client
* HTTP config, control and status webpages

After flashing hfeasy, open web page:
  * http://\<deviceip\>/
* HTTP control:
  * status: http://\<deviceip\>/state
  * on: http://\<deviceip\>/state?sw=1
  * off: http://\<deviceip\>/state?sw=0
* Timers:
  * http://\<deviceip\>/timer
* Export the whole configuration (HFeasy settings, WiFi, IP, NTP, crontab...) as JSON:
  * http://\<deviceip\>/export (also the *Export config* link on the main page)
  * the WiFi SSID and keys are not exported; the file still contains the MQTT and web login passwords in clear text: keep it safe
* Import a configuration exported by `/export`:
  * http://\<deviceip\>/import (select the JSON file; network settings - WiFi mode, IP, DNS, access point, web login - are only imported if the box is checked)
  * nothing is written to flash until you click *Save to flash and restart*
* Export the module web pages partition ("customized webpage" of the module web server):
  * http://\<deviceip\>/webexport (downloads `hfeasy-webpage.bin`)

# Recovery mode
  * The device will reset config options and change to AP mode so that you can re-configure it.
    * Module: Toggle the switch 6 or more times within 3 sec
    * Plug: Press and hold the switch for more than 3 sec

# Known supported devices
* Wifi Plug ([Ankuoo REC](http://www.lumitek.cn/en/productsd.php?pid=1095), [Ankuoo NEO](https://www.ankuoo.com/products/?sort=1))

![Wifi Plug](http://www.lumitekgroup.com/upload/2015062911265369.jpg)

* Wifi Module (http://www.lumitek.cn/en/productsd.php?pid=1093)
![Wifi Module](http://www.lumitekgroup.com/upload/2015062315503112.jpg)

* US Wall Dimmer (AW51011D)
<img src="https://images-na.ssl-images-amazon.com/images/I/413UPchrIfL._SL1000_.jpg" width="400">

* US Wall Switch (AW51011) (https://github.com/ljalves/hfeasy/issues/12)

* G-Homa (https://github.com/ljalves/hfeasy/issues/26)

* Any LPB100/LPT100F/LPB130 device should be supported using the custom config option


# Devices supported with manual config:

* Orvibo S20 WiWo-S20-E2 (https://github.com/ljalves/hfeasy/issues/21)

# Building

Linux or WSL (Debian/Ubuntu), no root needed. From the repository root:

```
bash tools/build.sh --setup     # once: arm-none-eabi-gcc 7-2018-q2, make, 32bit loader
bash tools/build.sh             # build
bash tools/build.sh --name HFEASY_WEB_UPGRADE_LPB130_V11.bin   # custom name for the web upgrade file
bash tools/build.sh --songs   # with the buzzer melodies (they do not fit the LPB130 flash: the size check fails there; for other modules)
```

Output in `projects/build_lpxx30/`:
* `HFEASY.bin`: serial upload image
* `HFEASY_UPGRADE.bin` (or the `--name` file): image to upload through the web interface

Tools are installed in `~/.hfeasy-tools` (override with `HFEASY_TOOLS`). The build runs in a temporary copy, so a repository path containing spaces is fine.
# Firmware
* [Releases](https://github.com/ljalves/hfeasy/releases/)

* [Old download place](https://drive.google.com/open?id=1HWl-QiYM2u8lW9TAv1M6Kr9DPkj1_wRG)
* hfeasy 0v7
  * Changes:
    * MQTT fixes: Publish state when sub and pub topics are different
* hfeasy 0v6
  * Changes:
    * Added WiFi LED config option (under /config)
    * US wall dimmer module is now supported
* hfeasy 0v5
  * Changes:
    * Due to limited webpage size, config was split in 2 pages (/config and /config_mqtt)
    * Added "HTTP auth" config option (sets authentication ON for all webpages)
    * Increased switch debounce time (should fix random turn ons/offs)
    * /state webpage changed to JSON format - if your setup parses the previous webpage output, you need to change it.
* hfeasy 0v4
  * Changes:
    * Added more status (hostname and uptime)
    * Fixed missing HTTP headers
    * More robust switch debouncer for on/off module
* hfeasy 0v3
  * Changes:
    * Added MQTT QoS setting
    * Added module hostname setting
    * Added on/off countdown timers (http://\<ip\>/timer)
* hfeasy 0v2
  * Changes:
    * Added MQTT authentication
    * Added recovery mode for both devices: press the switch 6 times withing 2 sec and the device enters AP mode and resets config
    * Added buzzer driver (for on/off module only). Right now just for fun, try: http://\<ip\>/state?tone=3 (dont go > 21)
* haeasy 0v1
  * Initial release

* Original firmware:
  * Also available on the gdrive folder + factory webpage .bin

# Device info
All devices have a hard-coded firmware flash webpage at: http://\<deviceip\>/iweb.html

This webpage allows to configure the device wifi parameters and flash new firmware.
No matter which firmware you flash, this webpage is always there (make the device almost "unbrickable").

There is another webpage at: http://\<deviceip\>/

In here you can setup the wifi parameters, change the access user/pass and flash new firmware too.
The access to there webpages is password protected.
The user/pass defaults to admin/admin.
If you upgrade to the latest official firmware, the user/pass is changed to admin/Lumlink@100

# TODO
* Add dayly/weekly timers (configurable by webpage)
* ... and suggestions are welcome (open an issue)

## Default module web pages

`web/hfeasy-webpage.bin` is a backup of the default web partition of the module (see `web/README.md`), to restore a module whose web access was broken by "Upgrade customized webpage".

## Controlling several modules from one page (v1.3, LPB130)

`tools/hfeasy_control.html` is a standalone page (open the file in a browser, no server) that
lists your modules with their ON/OFF state and lets you turn the selected modules on/off or
apply the same crontab to all of them. Modules are added, edited and removed from the page.
On every module, in `/config`, tick **Enable CORS** and leave **HTTP auth** unticked.

If a module stops answering although it shows as connected to the WiFi (seen with a TP-Link
Archer MR600 on 2.4GHz: the router no longer delivers ARP broadcasts to the client), v1.3
announces itself by ARP every 5 minutes (`/config_network`, *Refresh ARP frequency*, 1 to 1440
minutes), and the page generates the commands that pin the modules' MAC addresses on the PC
you open it from (*ARP* / *Commandes ARP*).

All the details (design, limits, Android, upgrade procedure): [docs/v1.3-lpb130.md](docs/v1.3-lpb130.md).

## Putting WiFi on a module in factory state (SmartLink)

A module still running the manufacturer firmware (for example the Chacon 53012 plug) and
not configured for WiFi can be set up without the manufacturer app, if it is in
SmartLink mode (press its button until the WiFi LED blinks fast):

```
python tools/hf_smartlink.py --ssid MyNetwork --password MyKey --local-ip <PC IP on that WiFi>
```

The PC must be connected by WiFi to the 2.4GHz network. When the LED stops blinking fast the
module joined it: find its IP in the router, open `http://<IP>/iweb.html` (login `admin` /
`Lumlink@100` on Chacon units) and upload the HFeasy `*_UPGRADE.bin` with *Upgrade software*.
See the header of `tools/hf_smartlink.py` for the protocols used (SmartLink v7 multicast,
Airkiss, SmartLink v3), reverse engineered from the Chacon Home app.
