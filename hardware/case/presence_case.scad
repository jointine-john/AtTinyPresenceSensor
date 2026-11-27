// AtTinyPresenceSensor case: a wall-mounted box (base) and a front cover (lid).
//
// Inside the base: the stripboard at the bottom and the 2xAA holder at the top.
// On the lid: the PIR lens hole, a thinned window for the LD2410S radar, a
// light hole for the VEML7700 and vents for the SHT40.
//
// Coordinates are for the assembled case: X across, Y up the wall, Z out of
// the wall into the room. Z = 0 is the inside face of the back.
//
// Export:  openscad -D 'part="base"' -o base.stl presence_case.scad
//          openscad -D 'part="lid"'  -o lid.stl  presence_case.scad
// Parts come out in their print orientation (base on its back, lid face down).
//
// Module sizes marked "measure" are from listings. Check them against your
// parts before printing.

include <BOSL2/std.scad>

part = "assembly"; // [assembly, closed, base, lid, print]
explode = 25;      // how far the lid is lifted in the assembly view

/* [Fit and walls] */
tol      = 0.3;   // clearance on each side of a fitted part
wall     = 2;
back_t   = 2;
lid_t    = 2;
lip_h    = 3;     // lid lip that locates inside the base
lip_t    = 1.2;
corner_r = 4;

/* [Stripboard] */
// The 24x16-hole layout uses holes right at its edges, so cut the board one
// spare hole bigger all round (26x18 holes). The ledges sit under the spare holes.
board          = [26 * 2.54, 18 * 2.54, 1.6];
board_standoff = 4;    // room under the board for solder joints
ledge_w        = 1.8;  // keeps clear of the first used hole (3.8 mm in from the edge)
guide_t        = 1.5;
board_clear    = 2;

/* [Battery] */
batt = [58, 32, 16];   // 2xAA side-by-side holder, measure
gap  = 10;             // between board and battery: lid screws and keyhole

/* [Depth] */
inner_d = 36;          // inside depth, back to lid. Board + tallest part ~19 mm, PIR body behind the lid ~13 mm

/* [Front modules] */
pir_d          = 10;          // AM312 lens diameter, measure
pir_collar_h   = 4;
radar          = [20, 20, 4]; // HLK-LD2410S board, measure
radar_window_t = 1.2;         // lid thickness in front of the radar. Thin plastic, no metal
radar_frame_h  = 3;
light_d        = 4;           // VEML7700 light hole
light_x        = 20;
vent_w         = 1.6;

/* [Screws] */
post_d      = 6.5;
screw_hole  = 2.2;   // M2.5 self-tapping into the post
screw_clear = 2.9;
keyhole     = true;  // wall-mount keyhole. Or skip it and use foam tape

$fn = 48;

// ---- derived ----
inner_w  = max(board.x, batt.x) + 2 * board_clear;
inner_h  = board_clear + board.y + gap + batt.y + board_clear;
outer    = [inner_w + 2 * wall, inner_h + 2 * wall];
y0       = -inner_h / 2;
board_cy = y0 + board_clear + board.y / 2;
gap_y    = y0 + board_clear + board.y + gap / 2;
batt_cy  = inner_h / 2 - board_clear - batt.y / 2;
post_x   = inner_w / 2 - post_d / 2 + 1;   // posts merge 1 mm into the side walls
pir_y    = batt_cy;
radar_y  = board_cy;
vent_y   = y0 + 6;

echo(str("Outside: ", outer.x, " x ", outer.y, " x ", back_t + inner_d + lid_t, " mm"));

// ---------------------------------------------------------------- base

module board_supports() {
    bx = board.x / 2;
    by = board.y / 2;
    // ledges under the spare holes along the left and right edges
    for (sx = [-1, 1])
        translate([sx * (bx - ledge_w / 2), board_cy, 0])
            cuboid([ledge_w, board.y, board_standoff], anchor = BOTTOM);
    // guide walls, each with a small snap lip over the board edge
    top = board_standoff + board.z + tol;
    for (sx = [-1, 1], sy = [-1, 1])
        translate([0, board_cy + sy * by / 2, 0]) {
            translate([sx * (bx + tol + guide_t / 2), 0, 0])
                cuboid([guide_t, 8, top + 1.2], anchor = BOTTOM);
            translate([sx * (bx + tol - 0.2), 0, top])
                cuboid([0.8, 8, 0.8], anchor = BOTTOM);
        }
}

module battery_stops() {
    h = batt.z / 2;
    for (sx = [-1, 1])
        translate([sx * (batt.x / 2 + tol + 0.75), batt_cy, 0])
            cuboid([1.5, batt.y * 0.6, h], anchor = BOTTOM);
    // lower edge, kept clear of the keyhole and the screw posts
    for (sx = [-1, 1])
        translate([sx * 17, batt_cy - batt.y / 2 - tol - 0.75, 0])
            cuboid([10, 1.5, h], anchor = BOTTOM);
}

module keyhole2d() {
    translate([0, -3]) circle(d = 8);
    translate([0, 0]) square([4, 6], center = true);
    translate([0, 3]) circle(d = 4);
}

module wall_vents() {
    // slots through the top and bottom walls, so air flows past the SHT40
    for (sy = [-1, 1], i = [-3 : 3])
        translate([i * 5, sy * (inner_h / 2 + wall / 2), inner_d * 0.65])
            cuboid([vent_w, wall + 2, 10]);
}

module base() {
    difference() {
        union() {
            difference() {
                translate([0, 0, -back_t])
                    cuboid([outer.x, outer.y, back_t + inner_d], rounding = corner_r,
                           edges = "Z", anchor = BOTTOM);
                cuboid([inner_w, inner_h, inner_d + 1], rounding = corner_r - wall,
                       edges = "Z", anchor = BOTTOM);
            }
            for (sx = [-1, 1])
                translate([sx * post_x, gap_y, 0]) cylinder(d = post_d, h = inner_d);
            board_supports();
            battery_stops();
        }
        for (sx = [-1, 1])
            translate([sx * post_x, gap_y, inner_d - 12]) cylinder(d = screw_hole, h = 13);
        if (keyhole)
            translate([0, gap_y, -back_t - 1]) linear_extrude(back_t + 2) keyhole2d();
        wall_vents();
    }
}

// ---------------------------------------------------------------- lid

module radar_frame() {
    inside = [radar.x + 2 * tol, radar.y + 2 * tol];
    difference() {
        cuboid([inside.x + 2.4, inside.y + 2.4, radar_frame_h], anchor = TOP);
        cuboid([inside.x, inside.y, radar_frame_h + 1], anchor = TOP);
        // gap for the radar's wires, on the side facing the stripboard
        translate([0, -inside.y / 2, 0]) cuboid([8, 4, radar_frame_h + 1], anchor = TOP);
    }
}

module lid() {
    lip_out = [inner_w - 2 * tol, inner_h - 2 * tol];
    difference() {
        union() {
            translate([0, 0, inner_d])
                cuboid([outer.x, outer.y, lid_t], rounding = corner_r, edges = "Z", anchor = BOTTOM);
            translate([0, 0, inner_d - lip_h])
                difference() {
                    cuboid([lip_out.x, lip_out.y, lip_h], rounding = corner_r - wall - tol,
                           edges = "Z", anchor = BOTTOM);
                    down(1) cuboid([lip_out.x - 2 * lip_t, lip_out.y - 2 * lip_t, lip_h + 2],
                                   rounding = 0.5, edges = "Z", anchor = BOTTOM);
                }
            translate([0, pir_y, inner_d - pir_collar_h])
                tube(od = pir_d + 2 * tol + 3, id = pir_d + 2 * tol, h = pir_collar_h, anchor = BOTTOM);
            translate([0, radar_y, inner_d]) radar_frame();
        }
        // screw holes, and clearance in the lip round the posts
        for (sx = [-1, 1]) translate([sx * post_x, gap_y, inner_d - lip_h - 1]) {
            cylinder(d = screw_clear, h = lip_h + lid_t + 2);
            cylinder(d = post_d + 1, h = lip_h + 0.99);
        }
        // PIR lens
        translate([0, pir_y, inner_d - pir_collar_h - 1])
            cylinder(d = pir_d + 2 * tol, h = pir_collar_h + lid_t + 2);
        // radar window: thinned from the inside
        translate([0, radar_y, inner_d - 0.01])
            cuboid([radar.x + 2 * tol, radar.y + 2 * tol, lid_t - radar_window_t + 0.01], anchor = BOTTOM);
        // light hole
        translate([light_x, pir_y, inner_d - 1]) cylinder(d = light_d, h = lid_t + 2);
        // vents near the bottom, in front of the SHT40
        for (i = [-4 : 4])
            translate([i * 4, vent_y, inner_d - 1]) cuboid([vent_w, 6, lid_t + 2], anchor = BOTTOM);
    }
}

// ---------------------------------------------------------------- output

module base_print() { up(back_t) base(); }
module lid_print()  { up(inner_d + lid_t) xrot(180) lid(); }

if (part == "base") base_print();
else if (part == "lid") lid_print();
else if (part == "print") {
    left(outer.x / 2 + 5) base_print();
    right(outer.x / 2 + 5) lid_print();
} else if (part == "closed") {
    base();
    color("lightblue") lid();
} else {
    base();
    color("lightblue", 0.6) up(explode) lid();   // lifted so the inside shows
}
