# Case

A 3D-printed wall-mounted case for the 2×AA stripboard prototype. It's a
parametric OpenSCAD model in
[`hardware/case/presence_case.scad`](../hardware/case/presence_case.scad), built
with the [BOSL2](https://github.com/BelfrySCAD/BOSL2) library. Every size is a
variable at the top of the file.

Outside size: **74 × 96 × 40 mm** (width × height × depth from the wall).

| Closed, from the room | Lid lifted off |
|---|---|
| ![Case closed](images/case-front.png) | ![Case with lid lifted](images/case-assembly.png) |
| **Base** (as printed) | **Lid, inside** (as printed, face down) |
| ![Case base](images/case-base.png) | ![Lid inside](images/case-lid-inside.png) |

The images are rendered from the model by OpenSCAD (see [Rendering the
images](#rendering-the-images)).

It's a first version that hasn't been printed yet. Measure your modules
before printing (see [Check before printing](#check-before-printing)).

## Layout

```
        front (lid), seen from the room         inside the base
       ┌──────────────────────────────┐      ┌──────────────────────────────┐
       │        ( PIR )      o light   │      │  ┌─────── 2×AA holder ─────┐ │
       │                               │      │  └─────────────────────────┘ │
       │  ·                         ·  │      │ ●          ⊖ keyhole       ● │ screw posts
       │         ┌─ radar ─┐           │      │  ┌──────── stripboard ─────┐ │
       │         │ window  │           │      │  │  26 × 18 holes           │ │
       │         └─────────┘           │      │  └──────────────────────────┘ │
       │       ||||||||| vents         │      │                              │
       └──────────────────────────────┘      └──────── vents ───────────────┘
```

| Part | Where | Notes |
|---|---|---|
| Stripboard | Base, lower half, on two ledges 4 mm off the back | Clicks under four small lips. Room for ~13 mm of parts above it |
| 2×AA holder | Base, upper half, between stops | Hold it with foam tape |
| AM312 PIR | Lid, through a 10.6 mm hole with a collar behind it | Push the lens through from the inside, then a dab of hot glue |
| LD2410S radar | Lid, in a frame behind a 1.2 mm thinned window | Plastic only in front of it: no metallic filament or paint |
| VEML7700 | Lid, behind the 4 mm light hole, beside the PIR | Line the sensor chip up with the hole, then foam tape |
| SHT40 | Lid inside, just above the lower vents | Air comes in through the lid and bottom-wall vents and leaves through the top-wall vents |
| STX882 | Anywhere in the base | Run the 17.3 cm antenna around the inside of the walls, away from the radar |

The lid fixes on with **2 × M2.5 × 8 mm self-tapping screws** into the posts.
A lip round the lid locates it. Mount the case with one screw through the
keyhole in the back, or with foam tape.

## Stripboard size

The 24 × 16-hole [prototype layout](stripboard.md) uses holes right at its edges
(columns 1 and 24, rows A and P), so there's nowhere for a support to go. For
the case, **cut the board to 26 × 18 holes** (66 × 46 mm), leaving one spare
hole all round. The layout stays the same, moved in one hole. The ledges sit
under the spare holes.

## Printing

| Setting | Value |
|---|---|
| Material | PLA (indoor use). PETG if it'll be somewhere warm, such as a sunny window |
| Layer height | 0.2 mm |
| Walls | 3 |
| Infill | 15–20 % |
| Supports | None |
| Orientation | As exported: base on its back, lid face down (gives a smooth front) |

Export the STLs:

```
cd hardware/case
openscad -D 'part="base"' -o base.stl presence_case.scad
openscad -D 'part="lid"'  -o lid.stl  presence_case.scad
```

`part="assembly"` (the default) shows both parts with the lid lifted, for
checking the design. `part="closed"` shows the case shut, and `part="print"` puts
both parts on one plate.

With the OpenSCAD development build, set Preferences → Advanced → 3D rendering
backend to **Manifold**, or add `--backend=manifold` on the command line. It is
much faster.

## Rendering the images

Re-run these after changing the model, from `hardware/case`:

```
O="openscad --backend=manifold --colorscheme=Tomorrow --imgsize=1000,800 --viewall --autocenter"
$O -D 'part="closed"'   --camera=0,0,0,30,0,-20,0 -o ../../docs/images/case-front.png    presence_case.scad
$O -D 'part="assembly"' --camera=0,0,0,55,0,30,0  -o ../../docs/images/case-assembly.png presence_case.scad
$O --render -D 'part="base"' --camera=0,0,0,35,0,25,0 -o ../../docs/images/case-base.png       presence_case.scad
$O --render -D 'part="lid"'  --camera=0,0,0,35,0,25,0 -o ../../docs/images/case-lid-inside.png presence_case.scad
```

## Check before printing

These sizes are from listings. Measure your parts and change the variables:

| Variable | Default | Measure |
|---|---|---|
| `pir_d` | 10 mm | AM312 lens diameter |
| `radar` | 20 × 20 × 4 mm | LD2410S board |
| `batt` | 58 × 32 × 16 mm | Your 2×AA holder |
| `inner_d` | 36 mm | Tallest part on the stripboard (~13 mm) + 4 mm + 1.6 mm, plus the PIR's depth behind the lid (it sits over the battery) |
| `light_x` | 20 mm | Move it if your VEML7700 breakout is bigger than ~25 × 18 mm |

`tol` (0.3 mm) is the clearance on each side of fitted parts. If the lid is
too tight or loose on your printer, change it and reprint only the lid.

## To do

- Print it, and check the radar works through the window (sensitivity and range
  gates may need retuning compared with a bare module).
- Measure the SHT40 reading against a reference. If the electronics warm it,
  move it nearer the vents or add a divider wall.
- A version for the 18650 option (a longer, narrower battery, with a USB-C
  opening for the charger).
