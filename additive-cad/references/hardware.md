# Hardware Reference Library

Dimensions are in millimetres. Use a revision-matched drawing for mounting coordinates and connector clearances. Unlinked dimensions below are historical planning estimates. Module stacks, headers, clone boards and printer settings require their own evidence.

## Board Dimensions & Mounting Holes

Origin convention: bottom-left corner of PCB, component side up.

### Raspberry Pi 3 Model B Rev 1.2

- PCB: 85.0 × 56.0 × 1.4mm
- 4× M2.5 mounting holes (2.75mm diameter)
- Hole spacing: 58.0mm × 49.0mm
- Hole positions from bottom-left: (3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)
- Max height top: 16mm (USB/Ethernet stack), bottom: 2.5mm (SD card)
- GPIO: 2×20 pin header, 2.54mm pitch, along top edge
- USB-A/Ethernet overhang right edge ~2mm
- SD card slot protrudes ~2mm past left edge (bottom side)
- The 85 × 56 mm outline and 58 × 49 mm mounting pattern apply to this drawing. Check other revisions separately. [Raspberry Pi 3B Rev 1.2 mechanical drawing](https://pip-assets.raspberrypi.com/categories/520-raspberry-pi-3-b-mechanical-drawing.pdf)

### ESP32-CAM (AI-Thinker NA570)

- The Ai-Thinker ESP32-CAM specification lists a 40.5 × 27 × 4.5 mm module. Camera, headers and carrier-board stack heights need separate clearance measurements. [Ai-Thinker module specification](https://d229kd5ey79jzj.cloudfront.net/1205/ESP32-CAM%20Product%20Specification.pdf)
- **NO mounting holes** — friction fit, clips, or cradle only
- Pin header: 2×8 DIP, 2.54mm pitch, on both long edges
- Row spacing: 22.86mm (0.9 inch) between pin rows
- Camera FPC connector on top short edge (~24mm wide)
- LED flash on top surface near camera
- microSD slot on bottom surface
- No USB — requires FTDI adapter or programmer board

### NodeMCU V3 ESP8266 (LoLin CH340)

- PCB: 58.0 × 32.0mm (LoLin variant; USB-C revisions exist, verify)
- Amica variant: 49.0 × 26.0mm (narrower)
- Check the mounting holes on the exact LoLin or Amica revision before designing posts.
- Pin header: 2×15, 2.54mm pitch
- LoLin row spacing: 27.94mm (1.1 inch)
- Amica row spacing: 22.86mm (0.9 inch)
- USB connector on bottom short edge

### ESP-01 / ESP-01S (ESP8266)

- PCB: 24.8 × 14.3 × 3.0mm (total with pins: 11.2mm)
- **NO mounting holes**
- Pin header: 2×4 DIP, 2.54mm pitch, on one short edge
- PCB antenna on opposite end — keep 10mm+ clearance from metal/walls
- 3.3V only

### Arduino UNO R3

- PCB: 68.6 × 53.4 × 1.6mm
- 4× mounting holes, 3.2mm diameter (M3 or UNC 4-40)
- **NON-RECTANGULAR hole pattern** (Arduino's infamous design quirk)
- Positions from bottom-left (USB on left, barrel jack bottom-left):
  - (13.97, 2.54) — near power jack
  - (15.24, 50.80) — near digital pins (VERY close to headers — skip if tight)
  - (66.04, 7.62) — near analog pins
  - (66.04, 35.56) — near ICSP header
- Max height top: 11mm (USB-B connector)
- USB-B overhangs left edge ~2mm
- Confirm the coordinate origin and orientation against the A000066 mechanical drawing before fixing post positions. [Arduino UNO R3 datasheet, mechanical information](https://docs.arduino.cc/resources/datasheets/A000066-datasheet.pdf)

### BTT SKR Mini E3 V3.0

- PCB: 103.75 × 70.25 × 1.6mm
- BIGTREETECH specifies a 103.75 × 70.25 mm outline and directs designers to its V3.0 size drawing for mounting locations. Check the mounting pattern and underside clearance against the target enclosure. [BIGTREETECH SKR Mini E3 documentation](https://github.com/bigtreetech/docs/blob/master/docs/SKR%20MINI%20E3.md)
- Heatsink clip protrudes ~4mm through bottom — need 4.5mm+ clearance underneath
- Connectors: screw terminals (power/motors) on top edge, micro USB + SD on right edge
- TFT connector on bottom edge

### HC-SR04 Ultrasonic Sensor

- PCB: 45.0 × 20.0 × 1.6mm
- Mounting-hole count and spacing depend on the module revision. Use the actual carrier drawing or measure the board.
- Two transducers: 16mm diameter each, protrude 12mm from PCB

### 0.96" I2C OLED (SSD1306 128×64)

- PCB: ~27 × 27mm (varies by manufacturer)
- Display active area: 21.7 × 10.9mm
- Mounting-hole count, diameter and spacing depend on the display carrier. Identify it separately from the SSD1306 controller.
- Pin header: 1×4 (GND, VCC, SCL, SDA), 2.54mm pitch

---

## Metric Fastener Reference (FDM-optimized)

### Hole Diameters

| Size | Tap (self-tap FDM) | Clearance | Close clearance |
|------|-------------------|-----------|-----------------|
| M2   | 1.6mm             | 2.2mm     | 2.1mm           |
| M2.5 | 2.0mm             | 2.7mm     | 2.6mm           |
| M3   | 2.5mm             | 3.2mm     | 3.1mm           |
| M4   | 3.3mm             | 4.3mm     | 4.1mm           |

### Counterbore Dimensions (ISO 4762 Socket Head)

| Size | CB Diameter | CB Depth (head height) |
|------|-------------|----------------------|
| M2   | 4.4mm       | 2.0mm                |
| M2.5 | 5.0mm       | 2.5mm                |
| M3   | 6.0mm       | 3.0mm                |
| M4   | 7.6mm       | 4.0mm                |

### Nut Dimensions

| Size | Width across flats | Nut height | Trap width (flats + 0.5mm) | Trap depth |
|------|-------------------|-----------|---------------------------|-----------|
| M2   | 4.0mm             | 1.6mm     | 4.5mm                     | 1.7mm     |
| M2.5 | 5.0mm             | 2.0mm     | 5.5mm                     | 2.1mm     |
| M3   | 5.5mm             | 2.4mm     | 6.0mm                     | 2.5mm     |
| M4   | 7.0mm             | 3.2mm     | 7.5mm                     | 3.3mm     |

### Heat-Set Insert Pockets

Select the exact insert model before sizing the pocket and boss. The
[heat-set insert template](threads.md#heat-set-insert-pocket-template) lists supported Ruthex models,
including separate standard and short M3 and M4 variants. Use the manufacturer's installation bore and
minimum wall thickness for the selected model. [Ruthex RX-series datasheet, page 1](https://www.igo3d.com/mediafiles/Sonstiges/Ruthex/ruthex_Datenblatt_RX-Serie.pdf#page=1)

---

## FDM Design Rules

| Parameter | Value |
|-----------|-------|
| Nozzle diameter | 0.4mm |
| Min wall (2 perimeters) | 0.8mm |
| Recommended wall (3 perimeters) | 1.2mm |
| Structural wall (4 perimeters) | 1.6mm |
| Press fit clearance | 0.1mm per side |
| Snug fit clearance | 0.15mm per side |
| Slip fit clearance | 0.3mm per side |
| Loose fit clearance | 0.5mm per side |
| Lid/box clearance | 0.3mm per side |
| Safe overhang angle | 45° from vertical |
| Max unsupported bridge | 10mm |
| Min printable hole (practical) | 2.0mm diameter |
| Min printable hole (absolute) | 0.8mm diameter |
| Hole size compensation | OFF by default (model the stated nominal size); offer +0.1mm radius once, apply only if asked |
| Embossed text min height | 0.6mm |
| Debossed text min depth | 0.4mm |
| Min readable font size (emboss/deboss) | 8mm |

### Layer Height Options

| Quality | Height | Use case |
|---------|--------|----------|
| Draft | 0.28mm | Fast prototypes, non-visible parts |
| Standard | 0.20mm | Default for functional parts |
| Quality | 0.12mm | Detailed parts, smooth surfaces |
| Fine | 0.08mm | Maximum detail (very slow) |

---

## Printer Bed Constraints

Set `ADDITIVE_CAD_PRINTERS` to a private profile outside the project. Without it,
the gate checks the skill folder for `printers.json`, then uses `printers.example.json`.
List each usable rectangular volume in millimetres as `[X, Y, Z]`. Use the space available after accounting
for clips, wipe areas and probe offsets. The gate preserves the STL's build Z and tests the exported XY footprint
at 0° and 90° about Z. It reports a quarter-turn when needed. A rejected footprint may require a manual diagonal
layout in the slicer. Allow for brims, supports and other slicer-generated geometry when setting usable volumes.


---

## Common Filament Properties

| Material | Density (g/cm³) | Nozzle (°C) | Bed (°C) |
|----------|----------------|-------------|----------|
| PLA | 1.24 | 210 | 60 |
| PETG | 1.27 | 235 | 80 |
| ABS | 1.04 | 240 | 100 |
| TPU | 1.21 | 225 | 50 |
| ASA | 1.07 | 245 | 100 |
