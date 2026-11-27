# Design

Nothing on this page is built yet. Figures are estimates from datasheets and
vendor listings, not measurements.

## Reference: Tapo T150

The device this project copies in spirit:

- 24 GHz mmWave radar, 6 m range, 150° coverage, detects people sitting still
- PIR motion, temperature, humidity and light sensors
- 2×AAA, rated "up to 3 years"
- "Fusion" (radar + PIR) and "pure radar" modes
- Needs a Tapo hub (Matter through the hub)

Here the ESP32 receiver plays the part of the hub, and Home Assistant replaces the
Tapo app.

## Block diagram

```
            2×AA (1.8–3.2 V)
                 │
           TPS610995 boost ──► 3.3 V rail (always on, ~1 µA quiescent)
                 │
   ┌─────────────┼───────────────┬──────────────┬───────────────┐
   │             │               │              │               │
 AM312 PIR    ATtiny84A       SHT40 +       load switch      STX882
 (always on)  (asleep         VEML7700        (TPS22916)     433 MHz TX
   │           unless          on I²C           │
   └─OUT──►   woken)                        LD2410S radar
                 ▲                              │
                 └──────────── OUT ─────────────┘
```

The battery voltage is read through a divider on the raw cells, ahead of the
boost converter. The ATtiny's own Vcc is a fixed 3.3 V, so the EnvSensor
"measure Vcc against the bandgap" method won't work here.

## Part choices

| Part | Choice | Why |
|---|---|---|
| MCU | **ATtiny84A** | The ATtiny85 has only 5 usable pins and this needs 10. The ATtiny84 is already used by AtTinyWeatherStation, so the toolchain, USI I²C code and ISP programming carry over. An ATtiny1614 (UPDI, hardware UART) is the alternative if radar setup over UART turns out to be needed at run time |
| Radar | **HLK-LD2410S** | The low-power version of the LD2410: about 0.1 mA average at a 1 Hz report rate (0.04–0.6 mA depending on scene and settings), against ~70 mA for the plain LD2410. It needs 3.0–3.6 V, hence the boost converter. It has an OUT pin for presence, so the firmware only needs one GPIO. Sensitivity and range gates are set once over UART from a PC before fitting |
| PIR | **AM312** (cheap, ~15 µA) or **Panasonic EKMC1601111** (~1 µA, dearer) | Wakes the MCU on entry. The EKMC saves about 120 mAh a year |
| T/H | **SHT40** | Same driver as the EnvSensor `sht40` build |
| Light | **VEML7700** | I²C on the same bus, gives lux directly, ~0.5 µA when shut down. A light-dependent resistor on an ADC pin is the cheap fallback, but it can only give a rough level |
| Power | **2×AA + TPS610995** (3.3 V boost, ~1 µA quiescent, works down to 0.7 V in) | Keeps the radar inside its supply range for the whole cell life. 2×AAA as on the T150 would fit a smaller case, at about half the life. A rechargeable **single 18650** is the alternative: see [Power option: 18650](#power-option-18650) |
| Radar switch | **TPS22916** load switch (or a P-MOSFET) | Removes the radar's power completely when the room is empty |
| Radio | **STX882** | Same as the EnvSensor nodes |

## ATtiny84A pin plan

| Pin | Use |
|---|---|
| PA0 (ADC0) | Battery voltage, through a 220 k / 100 k divider (a third of the cell voltage, for the 1.1 V reference). The 18650 option uses a different divider: see [below](#battery-voltage-measurement) |
| PA1 | Divider low side: driven low only while measuring, so it draws no current the rest of the time. Spare in the 18650 option |
| PA2 (PCINT2) | PIR OUT: wakes the MCU |
| PA3 (PCINT3) | Radar OUT |
| PA4 (USCK) | I²C SCL, also ISP SCK |
| PA5 (MISO) | STX882 data, also ISP MISO |
| PA6 (DI/SDA) | I²C SDA, also ISP MOSI |
| PA7 | Radar load switch enable |
| PB0, PB1 | Radar UART (TX, RX), brought out to a header so the radar can be set up from a PC in circuit. Inputs in normal running |
| PB2 | Spare |
| PB3 | RESET (ISP) |

## Firmware behaviour

States:

| State | Radar | What wakes the MCU | Leaves when |
|---|---|---|---|
| **Clear** | Off | PIR edge, watchdog (status report) | PIR fires → send *occupied*, go to Occupied |
| **Occupied** | On | PIR edge, radar OUT edge, watchdog | Radar OUT low **and** no PIR for `CLEAR_DELAY_S` (default 60 s) → send *clear*, go to Clear |

Notes:

- *Occupied* goes out within about 150 ms of the PIR firing (the first of the
  three repeats), quick enough to switch lights.
- The radar needs time to start up after it is powered (to be measured). The
  PIR covers that gap, because it has just seen someone.
- A **pure radar** build option keeps the radar on all the time, for a USB-powered
  sensor or a room where the PIR can't see the whole area (a bath, a desk round a
  corner).
- Every 5 minutes the node sends a status report: the current
  occupancy, temperature, humidity, light and battery. With no acknowledgement on
  the 433 MHz link, a lost *clear* frame would otherwise leave Home Assistant
  showing the room occupied until the next change. This way it is wrong for
  5 minutes at most.
- Light is measured with each status report and also when the room becomes
  occupied, so a "turn on the light if it's dark" automation has a fresh value.
- A maximum occupied time (e.g. 2 hours with no PIR at all) switches the radar off
  anyway, in case something like a fan or curtain keeps it triggered.

## Protocol additions

The packet format in `common/protocol.h` takes two new reading types. Receivers
already skip types they don't know, so old receivers ignore them safely.

| Type | Name | Value | Home Assistant |
|---|---|---|---|
| `0x08` | Occupancy | uint8 flags. Bit 0: occupied (PIR or radar). Bit 1: PIR currently sees motion. Bit 2: radar currently sees someone | `binary_sensor`, device class `occupancy` (plus `motion` from bit 1) |
| `0x49` | Illuminance | uint16, lux (saturates at 65535) | `sensor`, device class `illuminance`, lx |

An event packet holds only the header and Occupancy (13 bytes on air, ~105 ms per
frame). A status report adds temperature, humidity and illuminance (22 bytes,
~177 ms per frame).

`0x47`/`0x48` are left free for the weather station.

Receiver changes:

- Add a `binary_sensor` discovery path (the receiver only publishes `sensor`
  entities today).
- Publish occupancy changes as soon as they're decoded. Retain the state topic,
  so Home Assistant has it after a restart.
- Optionally set an `expire_after` of about 15 minutes on the occupancy entity,
  so a node with a flat battery shows as unavailable rather than stuck.

## Power budget (2×AA via boost)

Assumes the room is occupied 6 hours a day, 40 occupied/clear changes a day,
and a status report every 5 minutes.

| Item | Current | Per year |
|---|---|---|
| ATtiny84A power-down + watchdog | ~4.5 µA | ~40 mAh |
| AM312 PIR, always on | ~13 µA | ~115 mAh |
| Boost converter quiescent | ~1 µA | ~9 mAh |
| SHT40 + VEML7700 idle | ~0.6 µA | ~5 mAh |
| Radar on 6 h/day at ~0.12 mA | | ~265 mAh |
| Status report every 5 min (22-byte frame, vs 17 on EnvSensor) | | ~115 mAh |
| Events: 40 a day, short frames | | ~7 mAh |
| MCU awake time | | ~10 mAh |
| **Subtotal at 3.3 V** | | **~565 mAh/year** |
| **From the cells** (boost ~85% efficient, ~1.1 V/cell average ⇒ ×~1.8 current ratio) | | **~1000 mAh/year** |

2×AA alkaline give ~2500 mAh down to 0.9 V a cell (the boost converter can use
almost all of it). That's **about 2–2.5 years**, in line with the T150's
"up to 3 years" on AAA.

What changes it most:

| Change | Effect |
|---|---|
| Panasonic EKMC PIR instead of AM312 | Saves ~105 mAh at 3.3 V (~190 mAh from the cells) |
| Status report every 10 min instead of 5 | Saves ~58 mAh at 3.3 V |
| Radar left on all the time ("pure radar") | Adds ~800 mAh at 3.3 V: about 1 year on AA. Use USB power instead |
| Busy room (radar on 12 h/day) | Adds ~265 mAh at 3.3 V |
| 2×AAA instead of AA | About half the life |

## Power option: 18650

A single rechargeable 3.7 V Li-ion 18650 in place of 2×AA. Battery life comes
out about the same. The gains are that it is rechargeable over USB, the power
circuit is simpler (an LDO instead of a boost converter), and the sensor can run
from USB when one is plugged in.

The reference cell is the **Samsung INR18650-25R** (2500 mAh). Any 3.7 V Li-ion
18650 fits. A low-drain, high-capacity cell (Samsung 35E, LG MJ1, ~3500 mAh)
lasts longer. The 25R's 20 A rating is not needed.

### Circuit

```
 USB-C ──► TP4056 + DW01 module ──► 18650 (3.0–4.2 V) ──► MCP1700-3302 LDO ──► 3.3 V rail
           (charger + protection)        │                 (~1.6 µA quiescent)
                                         └──► battery divider ──► PA0
```

![18650 charging and supply schematic](images/18650-power.svg)

| Part | Choice | Why |
|---|---|---|
| Cell | 3.7 V Li-ion 18650, in a proper holder | Most cells are unprotected, so protection comes from the module below |
| Charger + protection | **TP4056 module with DW01 + FS8205A** (the "with protection" version, USB-C) | Charges to 4.2 V. The DW01 cuts off at ~2.5 V and on over-current or a short. Draws ~3 µA from the cell. Set the charge current to suit the cell (1 A default is fine for the 25R) |
| Regulator | **MCP1700-3302** LDO | ~1.6 µA quiescent, and the current drawn from the cell equals the current delivered, with no conversion factor. Below ~3.4 V in, the output follows the cell down, which is fine: the radar works down to 3.0 V and most of the cell's charge is above 3.5 V. The TPS63900 buck-boost (~75 nA) holds a steady 3.3 V to the end, but is harder to fit |

The sensor runs from the TP4056 output while charging. Its load is well under
the TP4056's end-of-charge current, so charging still finishes normally.

Do **not** fit a LiFePO4 18650 on this circuit: a TP4056 charges to 4.2 V and
damages it. LiFePO4 has its own variant: see [LiFePO4 variant](#lifepo4-variant).

### Battery voltage measurement

The 220 k / 100 k divider puts 1.31 V on PA0 at 4.2 V, above the 1.1 V reference.
And with PA1 switched off, both ADC pins would sit at cell voltage, above the
3.3 V rail, leaking a little current through the input clamp diodes.

So the 18650 option uses an **always-on 3.3 M / 1 M divider** to ground with a
100 nF capacitor on PA0. That gives 0.98 V at 4.2 V, costs ~1 µA (~9 mAh a year)
and frees PA1. The ADC's source impedance limit is met by the capacitor, as long
as readings are taken slowly (discard the first conversion).

Firmware thresholds:

| Cell voltage | Action |
|---|---|
| < 3.4 V | Report low battery |
| < 3.2 V | Stop using the radar, send a final status, then sleep with only the watchdog running until the cell is charged. The DW01 cutoff at ~2.5 V is the backstop, not the plan |

### Budget

| Item | Per year |
|---|---|
| Sensor load at 3.3 V (as [above](#power-budget-2aa-via-boost)) | ~565 mAh |
| LDO quiescent (~1.6 µA) | ~14 mAh |
| DW01 protection (~3 µA) | ~26 mAh |
| Battery divider (~1 µA) | ~9 mAh |
| **Drawn from the cell** (an LDO passes current straight through) | **~615 mAh** |
| Self-discharge, ~1–2 % a month | ~300–600 mAh (2500 mAh cell) |

About 2250 mAh of a 25R is usable down to 3.2 V, so it lasts **about 2–2.5 years**,
roughly the same as 2×AA. A 3500 mAh cell gives **about 2.5–3 years**. Its
self-discharge rises with its size, so the gain is smaller than the capacity
suggests. Self-discharge is the least certain figure here, so log the cell
voltage on the battery prototype to measure it.

### Compared with 2×AA

| | 2×AA + boost | 18650 + LDO |
|---|---|---|
| Life | ~2–2.5 years | ~2–2.5 years (25R), ~2.5–3 years (3500 mAh) |
| When flat | New cells | Recharge over USB-C |
| Power parts | TPS610995 boost (small QFN) | TP4056 module + MCP1700 (easy to hand-solder) |
| Size | 2×AA holder ~58 × 31 mm | 1×18650 holder ~77 × 21 mm: a longer, narrower case |
| Safety | Benign | A shorted Li-ion cell can deliver tens of amps: protection module, proper holder, no loose wiring near the cell |
| On USB power | Not possible | Pure radar mode becomes practical. Optionally sense USB 5 V on PB2 through a divider and switch modes automatically |

### LiFePO4 variant

The same 18650 size, but LiFePO4 chemistry (labelled **IFR**18650, not INR).
The cell sits at about 3.6 V just after charging, 3.2–3.3 V for most of its
charge, and is nearly empty by 3.0 V. That is inside the supply range of every
part on the board, so the cell can feed the 3.3 V rail directly:

| Part | Supply range |
|---|---|
| LD2410S radar | 3.0–3.6 V |
| ATtiny84A | 1.8–5.5 V |
| SHT40 | 1.08–3.6 V |
| VEML7700 | 2.5–3.6 V |
| STX882 | Wide range, well beyond this |

Changes from the Li-ion circuit:

| Block | Li-ion | LiFePO4 |
|---|---|---|
| Charger | TP4056, charges to 4.2 V | **LiFePO4 charger, 3.6 V**: a CN3058 module, or a TP5000 module set to 3.6 V. **Never a TP4056** |
| Protection | DW01A + FS8205A, trips at ~4.3 V / ~2.4 V | **1S LiFePO4 protection board**, trips at ~3.75–3.9 V / ~2.0–2.5 V. The DW01A's 4.3 V limit never trips on this chemistry |
| Regulator | MCP1700 LDO, required | **Optional**, see below |
| Battery measurement | 3.3 M / 1 M divider to PA0 | **No divider.** The ATtiny's supply is the cell voltage, so the EnvSensor method (measure Vcc against the bandgap) works again. PA0 and PA1 become spare |

**Whether to keep the LDO:**

- **Charging out of the sensor:** leave the LDO out and run the board straight
  from the cell. This is the simplest circuit.
- **Charging in place over USB:** keep the MCP1700. While charging, the charger
  holds the cell at 3.6–3.65 V, at or just over the limit for the radar, SHT40
  and VEML7700. At the sensor's tiny load the LDO's dropout is only a few mV, so
  it clamps the rail to 3.3 V while charging and otherwise passes the cell
  voltage straight through. It costs ~14 mAh a year.

With the LDO fitted, Vcc still equals the cell voltage below ~3.3 V, which is
the whole useful range once charging stops, so the bandgap method still works.

Firmware thresholds:

| Cell voltage | Action |
|---|---|
| < 3.05 V | Report low battery |
| < 3.0 V | Radar off (below its minimum supply). PIR-only occupancy until charged |
| < 2.8 V | Send a final status, then sleep with only the watchdog running |

The discharge curve is so flat that voltage can't give a useful percentage
between about 10 % and 90 %. Report only *OK* and *low*.

**Budget:** about 600 mAh a year drawn from the cell (as for Li-ion, less the
divider), plus self-discharge of a few % a month. LiFePO4 18650s hold only
1100–1800 mAh, so a 1500 mAh cell lasts **about 1.5 years**.

**Choose it when** safety matters more than life, such as in a bedroom or a
child's room. LiFePO4 is far harder to drive into thermal runaway than Li-ion,
and lasts 2000+ cycles (not that it matters at one charge a year).
Otherwise the Li-ion 25R gives longer life.

| | 2×AA + boost | 18650 Li-ion + LDO | 18650 LiFePO4 |
|---|---|---|---|
| Life | ~2–2.5 years | ~2–2.5 years (25R) | ~1.5 years (1500 mAh) |
| Regulator | Boost | LDO | None, or LDO if charged in place |
| Charger | None | TP4056 (4.2 V) | CN3058 / TP5000 (3.6 V) |
| Battery level | Good | Good | Low / OK only |
| Fire risk if abused | Very low | Highest | Low |

## Risks to check on the bench first

1. **LD2410S start-up time and current** after power-on, and whether it keeps
   its settings with power removed (the manual says settings are stored, but
   check). If start-up is slow, leave it on for a few minutes after the room clears.
2. **Real LD2410S average current** with our range gates and report rate. The
   vendor figure covers a 10:1 range.
3. **Radar false triggers** from fans, curtains, pets and through thin walls.
   Range gates and sensitivity are set over UART, so plan a USB-UART setup step.
4. **Boost converter noise** reaching the radar or the 433 MHz transmitter. Keep
   to the layout guide, and add an LC filter on the radar supply if needed.
5. **PIR false wakes** from heaters and sunlight. They only cost power (the radar
   then clears the room), but count them.
6. **Case material:** the radar needs plastic in front of it (no metal, no
   metallic paint), and the PIR needs its Fresnel lens exposed.

## Battery risks

The sensor lives unattended in a room for years, so battery faults matter more
than bench faults. Most of these apply to the 18650 options.

| Risk | What happens | Mitigation |
|---|---|---|
| **Wrong charger for the chemistry** | A TP4056 (4.2 V) on a LiFePO4 cell overcharges it. A LiFePO4 charger (3.6 V) on Li-ion only part-charges it, which is safe | Fit one chemistry per sensor and label the case (*Li-ion 3.7 V* or *LiFePO4 3.2 V*). Check the cell label: **INR** is Li-ion, **IFR** is LiFePO4 |
| **Short circuit** | An unprotected 18650 can deliver tens of amps into a short: hot wires, melted holder, possibly fire | Protection board always fitted. A proper holder with no exposed metal near the cell. Insulated wires, strain-relieved. Nothing metal loose in the case |
| **Cell fitted backwards** | The protection board does not guard against reverse polarity. The charger module and the 3.3 V parts see −3.7 V and are destroyed | Mark + clearly on the holder. Optionally add a P-MOSFET reverse-polarity switch in the OUT+ lead (a few mΩ, no voltage drop worth counting) |
| **Torn or damaged wrap** | The whole can is the negative terminal, so a tear near the positive end can short it | Inspect every cell before fitting. Rewrap any with a split or nicked wrap, or discard it |
| **Over-discharge** | After the firmware stops, the PIR, MCU and LDO still draw ~20 µA. The last ~5 % of charge lasts months, then the protection board cuts off. Left for years after that, a Li-ion cell can fall below ~2 V, and is then unsafe to recharge | Recharge within a few months of the low-battery alert. Don't recharge a Li-ion cell that has been below ~2.0 V: recycle it |
| **Charging when cold** | Li-ion must not be charged below 0 °C (lithium plating). The TP4056's thermistor input is tied off, so it won't stop | Indoor use only. Don't charge a sensor that has been in a cold garage or outbuilding until it has warmed up |
| **Heat while charging in the case** | The TP4056 is a linear charger: at 1 A it turns ~1.3 W into heat, inside a small closed case next to the cell | For in-case charging, set R_PROG to ~2.4 kΩ (~500 mA). The cell then takes ~5 hours to charge, which is fine once a year |
| **Hot location** | Above ~45 °C a Li-ion cell ages faster and self-discharges faster | Don't mount it above a radiator or in a sunny window |
| **Fake or overrated cells** | Cheap cells often claim 2–3× their real capacity, so life comes out far shorter than the budget | Buy known cells (Samsung, LG, Molicel, Sony/Murata) from a known seller. Measure capacity with a charger that reports mAh before relying on the budget |
| **Uncertain self-discharge** | It is the biggest unknown in the 18650 budget, and the whole life estimate rests on it | Log cell voltage in Home Assistant during the battery prototype (plan step 4) |
| **Alkaline AA leakage** (2×AA option) | Flat alkaline cells left in place leak and corrode the holder | Replace at the low-battery alert, or use lithium AA (Energizer L91), which don't leak and work with the boost converter |
| **Disposal** | Li-ion and LiFePO4 cells in household waste cause bin lorry and recycling-plant fires | Take dead cells to a battery recycling point. Tape the terminals first |

## Plan

1. **Bench prototype** on stripboard (see [Stripboard prototype](stripboard.md)): ATtiny84A, AM312, LD2410S on
   a load switch, SHT40 and VEML7700 breakouts, STX882, powered from a bench supply
   at 3.3 V. Measure each block's current.
2. **Protocol and receiver:** add Occupancy and Illuminance to
   `common/protocol.h` in AtTinyEnvSensor, add binary sensors to the receiver,
   and extend the PC decoder test.
3. **Firmware:** the Clear/Occupied state machine, a pure-radar build option,
   and reuse of the EnvSensor I²C, SHT40 and radio code.
4. **Battery prototype:** add the TPS610995 boost converter and run on 2×AA for a
   month, logging battery voltage in Home Assistant. Or, for the
   [18650 option](#power-option-18650), fit the TP4056 module and MCP1700 LDO
   and run on a 25R. Logging the voltage then also measures the cell's
   self-discharge. Run through the [battery risks](#battery-risks) before
   leaving it unattended.
5. **PCB and case** in EasyEDA, as for the EnvSensor node.
