# Hardware Guide

## AI-Thinker ESP32-CAM Pin Map

### Camera (Fixed, do not reassign)
- **PWDN:** 32
- **XCLK:** 0
- **SIOD (SDA):** 26
- **SIOC (SCL):** 27
- **Y9..Y2:** 35, 34, 39, 36, 21, 19, 18, 5
- **VSYNC:** 25
- **HREF:** 23
- **PCLK:** 22

### microSD (SPI Mode)
- **CS:** 13
- **SCK:** 14 ⚠️ *(See GPIO 14 Conflict below)*
- **MOSI:** 15
- **MISO:** 2

### Other
- **White Flash LED:** 4 *(Also SD DATA1)*
- **Red Status LED:** 33 *(Inverted logic)*
- **Safe ADC1 Inputs:** 32, 33, 34, 35, 36, 39

---

## ⚠️ The GPIO 14 Conflict
GPIO 14 is the SD card clock (SCK). Early designs attempted to use it as a wake button for the Doorbell app. However, a pressed button can short the SPI clock during bus activity, causing intermittent, seemingly random SD mount failures.

**Resolution:** The Doorbell app now uses the **RST/EN** button as the trigger. This produces a clean, reliable hardware reset that the lemariva firmware handles perfectly. No GPIO is claimed for wake by default.

---

## Doorbell Button Wiring
To use the device as a doorbell, wire a momentary button to trigger a hardware reset:
```text
RST pad ──┬── [ momentary button ] ──┬── GND
          │   (external, panel mount) │
     (onboard RST button still works)
```
Each press = one full cycle (capture → SD → MQTT → deep sleep).

---

## Battery Voltage Divider
The ESP32-CAM has no built-in battery sense. Add a voltage divider to an **ADC1** pin (GPIO 35 is recommended, as ADC2 pins fail while WiFi is active on the lemariva firmware).

```text
Battery (+) ────[ 100 kΩ ]────┬────[ 100 kΩ ]──── GND
                              │
                              └──── GPIO 35  (ADC1_CH7)
```
- Two equal resistors → `divider_ratio: 2.0` in `config.json`.
- 4.2V battery → 2.1V at the pin (safe for the 3.3V ADC).
- 100 kΩ keeps quiescent drain minimal (~21 µA).

---

## Power Requirements
The ESP32-CAM draws ~180 mA idle, and **300–400 mA peaks** during WiFi TX with the flash LED on.
- **Recommended:** 5V / 2A wall adapter into the 5V pin, or a high-quality MB USB baseboard.
- **Avoid:** PC USB ports with long, thin cables, or powering via the 3.3V pin from a weak USB-TTL regulator. These cause brownout resets during camera init or WiFi connect.
- **Pro Tip:** Solder a 470 µF electrolytic capacitor across the 5V and GND pins close to the board to smooth out TX spikes.

---

## Flashing Wiring (USB-TTL, no MB baseboard)

| USB-TTL | ESP32-CAM |
|---|---|
| 5V | 5V |
| GND | GND |
| TX | U0R (GPIO 3) |
| RX | U0T (GPIO 1) |
| — | **GPIO 0 → GND** (flash mode) |

Sequence: jumper GPIO 0 to GND → power on → flash → **remove the jumper** → press RST.
