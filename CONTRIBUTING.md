# Contributing

Thank you for considering a contribution! This project was built against the **lemariva/micropython-camera-driver** firmware by hitting real hardware failures and documenting them. Contributions that continue this tradition of robustness are highly valued.

## Highest-Value Contributions
1. **Firmware Compatibility:** Testing on newer MicroPython camera builds and reporting which legacy workarounds (e.g., deep-sleep wake, camera re-init) can be safely removed.
2. **Fix the OTA Uploader:** Rewrite `_handle_api_upload` to read `Content-Length`, drain the socket, parse multipart as bytes, and stream to disk safely.
3. **Apply NTP Timezone Offset:** Implement the RTC offset sketch noted in `KNOWN_ISSUES.md` and verify it on hardware.
4. **Non-Destructive Settings Save:** Deep-merge the posted JSON in `/api/settings` instead of replacing it, and derive a stable `client_id` from the MAC address.

## Ground Rules
These rules exist because violating them causes immediate crashes on the lemariva firmware:
- **GPL-3.0-or-later header** on every new file.
- **WiFi before Camera.** Always initialize WiFi before the camera to avoid DMA conflicts.
- **Never `camera.deinit()` then `camera.init()`.** Switch resolution with `framesize()`.
- **Positional args only** on `camera.init()` and built-in methods like `decode()`.
- **Memory Discipline:** `gc.collect()` before captures, `del` large buffers promptly, and stream files in chunks.
- **SD Save First:** Always write to the SD card before attempting network delivery.
- **Graceful Degradation:** Catch narrow exceptions, log them, and degrade functionality rather than crashing.

## Pull Request Checklist
- [ ] Tested on real hardware (state board + firmware version in PR description).
- [ ] Serial log included showing the feature working.
- [ ] No new keyword-arg calls on built-ins.
- [ ] No camera re-init cycles.
- [ ] Memory discipline followed (`gc.collect()`, `del`).
- [ ] `finally:` cleanup present for camera, SD, WiFi, and LED.
- [ ] Documentation updated (`CONFIGURATION.md` for new keys, `API.md` for new endpoints).
- [ ] New limitations added to `KNOWN_ISSUES.md`.

## License
By contributing, you agree that your contributions will be licensed under the GPL-3.0-or-later.
