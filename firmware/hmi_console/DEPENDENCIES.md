# HMI prototype dependencies — build not verified

UNVERIFIED: this sketch has not been compiled, flashed or bench-tested. It adds control-side I2C inputs/display only; it does not replace the guarded measurement firmware or implement independent electrical protection. One ESP32 remains the application controller. Do not wire energy drivers to this prototype.

VERIFIED upstream licence text reviewed: [Adafruit SSD1306](https://github.com/adafruit/Adafruit_SSD1306/blob/master/license.txt) uses BSD-3-Clause; [Adafruit GFX](https://github.com/adafruit/Adafruit-GFX-Library/blob/master/license.txt) uses BSD-2-Clause; [ArduinoJson 7](https://github.com/bblanchon/ArduinoJson/blob/7.x/LICENSE.txt) uses MIT. Library source is not vendored here. Preserve applicable notices when bundling dependencies. Transitive dependency review, exact version pinning and the final firmware licence audit remain OPEN before a reproducible build/redistribution.

Required Arduino libraries: Adafruit SSD1306 and its GFX/BusIO dependencies; ArduinoJson major 7; Espressif Arduino-ESP32 (Wire/ESP system APIs). Exact release combination is UNVERIFIED, not an approved build environment.

Target hardware: ESP32-WROOM DevKitC GPIO21 SDA/GPIO22 SCL, MCP23017-E/SP at 0x20 and 3.3 V SSD1306 128x64 I2C module at 0x3c. Encoders use GPA0/1/2 and GPA3/4/5. Both push switches close to CTRL_0. STOP is independent of this expander and display. OLED module pin order and voltage tolerance must be checked on the actual purchased board.
