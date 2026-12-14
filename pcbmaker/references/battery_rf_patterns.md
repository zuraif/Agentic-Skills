# Battery, Power, MCU & RF Design Patterns

Reference recipes for common embedded hardware architectures (LiPo battery management, LDO dropout, MCU strapping pins, inductive/piezo drivers, and Wi-Fi/LoRa/GPS RF layout).

---

## 1. LiPo Power Budget, Dropout & Back-Feed Isolation

- **Regulator Dropout Check:** Check worst-case load transients (e.g., RF `+20 dBm` TX bursts, motors, GPS lock) against regulator dropout. Never feed a standard `AMS1117-3.3` (`~1.1 V` dropout) directly from a `3.7 V` LiPo (`3.0–4.2 V`) without either a boost/buck-boost stage or an LDO swap (`≤ 250 mV` dropout).
- **USB vs. Battery Back-Feed Isolation:** Isolate MCU USB `5 V` from battery rails with a series Schottky diode (`1N5819`) + optional shunt jumper (`JP`) for bench-safe vs. field-efficiency mode.
- **TP4056 + DW01A Protection Modules:** When using `TP4056 + DW01A` protection modules, **keep `B-` (`/BATT_NEG`) strictly isolated from `GND` (`OUT-`)** so the low-side over-discharge MOSFETs remain active.
- **Battery Connectors & Switches:** Use keyed connectors (`JST-PH`) for batteries and an accessible power slide/toggle switch on the protected `OUT+` rail.

---

## 2. MCU Strapping Pins & I/O Protection

- **ESP32 Strapping & ADC Pins:** Audit every assigned pin against MCU boot strapping rules (e.g., ESP32 `GPIO 0, 2, 12, 15`), input-only ADC pins (`GPIO 34–39`), and shared buses.
- **Inductive / Capacitive / High-Current Loads:** Drive piezo buzzers, relays, and solenoids through an NPN/MOSFET driver (`BC547` + base resistor + parallel bleed resistor for passive piezos) rather than directly from `3.3 V` GPIOs.
- **ADC Decoupling:** Add an `RC` filter (`100 nF`) close to voltage-divider ADC pins.

---

## 3. RF Keep-Outs & Counterpoise Rules

- **PCB/Chip/Monopole Antennas (Wi-Fi / BLE / LoRa):** Block copper pour, tracks, and vias on **all copper layers** (`SetDoNotAllowPads(False)`, `SetDoNotAllowFootprints(False)`).
- **Ceramic GPS Patch Antennas:** Pour a **solid, unbroken `GND` counterpoise** on `B.Cu` beneath the patch, while creating a `rule_area` with `SetDoNotAllowCopperPour(False)` and `SetDoNotAllowTracks(True)` / `SetDoNotAllowVias(True)` so no noisy SPI/I2C/PWM traces pass underneath.
