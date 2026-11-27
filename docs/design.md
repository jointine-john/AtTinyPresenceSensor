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
| Power | **2×AA + TPS610995** (3.3 V boost, ~1 µA quiescent, works down to 0.7 V in) | Keeps the radar inside its supply range for the whole cell life. 2×AAA as on the T150 would fit a smaller case, at about half the life |
| Radar switch | **TPS22916** load switch (or a P-MOSFET) | Removes the radar's power completely when the room is empty |
| Radio | **STX882** | Same as the EnvSensor nodes |

## ATtiny84A pin plan

| Pin | Use |
|---|---|
| PA0 (ADC0) | Battery voltage, through a 220 k / 100 k divider (a third of the cell voltage, for the 1.1 V reference) |
| PA1 | Divider low side: driven low only while measuring, so it draws no current the rest of the time |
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
   month, logging battery voltage in Home Assistant.
5. **PCB and case** in EasyEDA, as for the EnvSensor node.
