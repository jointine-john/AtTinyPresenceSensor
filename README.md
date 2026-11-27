# ATtiny Presence Sensor

A battery-powered human presence sensor for Home Assistant, along the lines of the
TP-Link Tapo T150. It combines a PIR motion sensor with a 24 GHz mmWave radar, so
it still sees people who are sitting still. It also reports temperature,
humidity and light level.

Sister project to [AtTinyEnvSensor](https://github.com/jointine-john/AtTinyEnvSensor)
and [AtTinyWeatherStation](https://github.com/jointine-john/AtTinyWeatherStation).
It uses the same 433 MHz radio protocol, so the existing ESP32 receiver hears it
too (once the receiver understands two new reading types).

```
 [ATtiny84 + PIR + LD2410S radar + SHT40 + VEML7700 + STX882] ))) 433.92 MHz ))) [ESP32 receiver] --> MQTT --> Home Assistant
```

**Status: design only.** Nothing is built yet.

## Documentation

| Page | Contents |
|---|---|
| [Design](docs/design.md) | Part choices, pin plan, firmware behaviour, protocol additions, power budget, risks, plan |
| [Stripboard prototype](docs/stripboard.md) | Bench prototype layout, parts, track cuts, links, programming, radar setup |
| [Case](docs/case.md) | 3D-printed wall-mounted case (OpenSCAD), printing and fitting |

![Stripboard layout](docs/images/stripboard-layout.svg)

## What it does

| Feature | How |
|---|---|
| Motion | PIR (AM312, or Panasonic EKMC for lower current). Wakes the MCU when someone walks in |
| Presence (still people) | HLK-LD2410S 24 GHz radar, switched on only while the room is occupied |
| Temperature / humidity | SHT40, as on the EnvSensor nodes |
| Light | VEML7700 ambient light sensor, in lux |
| Battery | 2×AA through a 3.3 V boost converter, or a rechargeable 18650 through an LDO with a USB-C charger. Aim: 2–3 years |
| Radio | STX882 433.92 MHz OOK, the shared protocol. Changes are sent straight away; a status report goes out every 5 minutes |

## How it saves power

A mmWave radar left on all the time would use about 1 Ah a year by itself, more
than the whole EnvSensor node. Instead the sensor works like the T150's
"fusion" mode:

1. **Empty room:** only the PIR is on (~15 µA). The ATtiny is asleep.
2. **Someone walks in:** the PIR wakes the ATtiny, which sends *occupied*
   straight away and switches the radar on.
3. **Occupied:** the radar keeps the room marked occupied while people sit still
   and the PIR sees nothing.
4. **Room empties:** when the radar has reported no one for a set time, the
   ATtiny sends *clear* and switches the radar off.

Details and estimates are in [Design](docs/design.md).
