// Vacuum hose adapter
//
// The top end can be a female Festool CLEANTEC socket, a Dyson V6 tool
// connector, or a plain tube. The bottom end is a tube. Set each tube's
// diameter, whether that diameter is the inside or the outside, the tube
// length, and the wall thickness. Optimize for 3D printing opens an inner
// diameter by print_allowance, or shrinks an outer diameter by that same
// amount, on every sized end (bottom tube, top tube, the Dyson connector,
// and the CLEANTEC socket's bore, mouth, exit, and locking shelves).
// The bottom tube can stay centered or slide across until one outer wall
// lines up with the top, and it can leave the top at an angle from -90
// to 90 degrees. An optional stopper ridge sits in the transition:
// inside, outside, or both. Set its length along the axis and its height
// out from the wall. On a bend the outer shoulder runs farther than the
// inner one. Optimize for 3D printing cuts the stopper's outer corners
// at 45 degrees to its horizontal top and bottom edges so the overhang
// needs no support.
// Circles are divided into flats 0.25 mm wide, which is finer than a
// 0.4 mm nozzle line, so a Bambu H2D prints them round.
//
// The CLEANTEC socket follows the real plug: a 36.2 mm bore and three
// locking shelves. Proportions were measured from Meister Edel's
// reference models (Printables 107234 and 98001) and the shelves were
// eased by about 0.2 mm so a typical FDM print can still turn and lock.
// Optimize for 3D printing opens those inner faces further by the print
// allowance. If a printed socket is still too tight or too loose, change
// lip_deep_r_nom, lip_shallow_r_nom, or bore_d_nom by a tenth of a
// millimetre or two.
//
// The Dyson V6 connector is a male tip that plugs into a Dyson V6 /
// DC35/DC45/DC52/DC58/DC59, like a stock tool tip. A circumferential
// groove on the outside takes the vacuum's latch. The bore is smooth;
// nothing inside the tip is needed for locking.
//
// Print with the bottom tube end on the bed and the top mouth facing up.
// CLEANTEC shelves are chamfered underneath, so they do not need supports.
// PETG is a sound default. Use three or four perimeters.

/* [Top] */
// What sits on the top end of the adapter.
top_style = "cleantec"; // [cleantec, dyson, tube]

// Diameter of the top tube, in millimetres. Used when top_style is tube.
top_diameter = 28; // [1:0.1:200]

// Which face of the top tube `top_diameter` measures.
top_measurement = "inner"; // [inner, outer]

// Length of the straight top tube, in millimetres. Used when top_style is tube.
top_wall_length = 40; // [1:0.5:500]

/* [Bottom tube] */
// Diameter of the bottom tube, in millimetres.
diameter = 28; // [1:0.1:200]

// Which face of the bottom tube `diameter` measures.
measurement = "inner"; // [inner, outer]

// Ease sized diameters for a typical FDM print.
// An inner diameter is printed larger by print_allowance. An outer diameter
// is printed smaller by the same amount. Applies to the bottom tube, a top
// tube, the Dyson connector, and the CLEANTEC socket internals.
optimize_print = false;

// Clearance applied when optimize_print is on, in millimetres.
print_allowance = 0.2; // [0:0.05:2]

// Length of the straight bottom tube, in millimetres.
// The top end and the transition are added on top of this.
wall_length = 40; // [1:0.5:500]

// Wall thickness of the tubes and the transition, in millimetres.
wall_thickness = 3; // [0.4:0.1:20]

// Center the bottom tube, or shift it so one outer wall lines up with the top.
alignment = "center"; // [center, edge]

// Bend between the top axis and the bottom tube, in degrees.
// 0 is straight. Positive bends toward the flush edge, negative the other way.
angle = 0; // [-90:1:90]

/* [Stopper] */
// Ridge between the top and bottom. None disables it.
stopper_side = "none"; // [none, inside, outside, both]

// How far the stopper runs along the adapter axis, in millimetres.
stopper_length = 4; // [0.5:0.1:40]

// How far the stopper sticks out from the wall, in millimetres.
stopper_height = 3; // [0.5:0.1:40]

/* [Label] */
// Engraved size or model label on the top (vacuum) side. Leave blank to omit.
top_label = "FESTOOL D27";

// Engraved size or model label on the bottom (tool) side. Leave blank to omit.
bottom_label = "28mm";

/* [Print] */
// Longest flat on a circle, in millimetres.
// 0.25 mm is finer than a 0.4 mm nozzle line, so a Bambu H2D prints the
// cylinders round instead of as a polygon. Use 0.15 mm with a 0.2 mm nozzle.
facet = 0.25; // [0.1:0.05:1]

// Circle sides. 0 follows facet. A positive number forces that many sides.
resolution = 0; // [0:16:720]

// Short 45° lead-in chamfer on mating faces of sized tubes, in millimetres.
// Automatically clamped to one third of wall_thickness so thin walls stay printable.
lead_in_chamfer = 0.8; // [0:0.1:2]

/* [Hidden] */
// Subtle recessed MeloenCreations watermelon mark on a non-mating outer face.
watermark_logo = true;
// Female CLEANTEC socket, in millimetres. Nominal values match the plug;
// optimize_print opens the inner faces by print_allowance so FDM prints
// still take a stock hose tip. The outer shell diameter is not a mating
// face for the plug, so it stays at the nominal size.
cleantec_od_nom = 44.5;
cleantec_h = 45.4;
// Air passage where the socket meets the transition.
cleantec_exit_d_nom = 32;
// Bore the plug body and its lugs slide through.
bore_d_nom = 36.2;
// Lead-in counterbore at the mouth.
mouth_d_nom = 40;
// Locking shelves. The plug's grooves bottom out near a radius of
// 16.5 mm; these sit just clear of that, and the lugs (radius 18 mm)
// still catch on the way out. The third shelf is shallower.
lip_deep_r_nom = 16.6;
lip_shallow_r_nom = 16.9;
lip_angle = 46;
// Height of the shelves above the socket base, and their thickness.
lip_z0 = 17;
lip_h = 7;
// Shelf centres in degrees. The last one is the shallow shelf.
lip_centers = [0, 120, 240];

// Dyson V6 male tool tip, in millimetres. Matches a stock accessory tip:
// smooth bore, outer retaining groove near the free end. The vacuum latch
// clicks into that groove from the outside.
dyson_od_nom = 34.1;
dyson_id_nom = 28.5;
dyson_h = 32;
// Solid outer rim from the mouth down to the groove.
dyson_rim_h = 5;
dyson_groove_h = 4.45;
// Taper from the groove back out to the full outer diameter.
dyson_groove_taper_h = 2.75;
dyson_groove_d = 30.7;

allowance = optimize_print ? print_allowance : 0;

function sized_diameter(d, face) =
    (face == "outer") ? d - allowance : d + allowance;

function diameters_from(d, face, thickness) =
    let (sized = sized_diameter(d, face))
        (face == "outer")
            ? [sized - 2 * thickness, sized]
            : [sized, sized + 2 * thickness];

bottom_pair = diameters_from(diameter, measurement, wall_thickness);
tube_id = bottom_pair[0];
tube_od = bottom_pair[1];
bottom_sized = sized_diameter(diameter, measurement);

top_pair = diameters_from(top_diameter, top_measurement, wall_thickness);
top_tube_id = top_pair[0];
top_tube_od = top_pair[1];
top_sized = sized_diameter(top_diameter, top_measurement);

// Female CLEANTEC: open every inner mating face. Shelf radii move outward
// by half the allowance so the plug's grooves keep the same clearance.
cleantec_od = cleantec_od_nom;
cleantec_exit_d = cleantec_exit_d_nom + allowance;
bore_d = bore_d_nom + allowance;
mouth_d = mouth_d_nom + allowance;
lip_deep_r = lip_deep_r_nom + allowance / 2;
lip_shallow_r = lip_shallow_r_nom + allowance / 2;

dyson_od = dyson_od_nom - allowance;
dyson_id = dyson_id_nom;

socket_od =
    top_style == "cleantec" ? cleantec_od :
    top_style == "dyson" ? dyson_od :
    top_tube_od;
socket_exit_d =
    top_style == "cleantec" ? cleantec_exit_d :
    top_style == "dyson" ? dyson_id :
    top_tube_id;
socket_h =
    top_style == "cleantec" ? cleantec_h :
    top_style == "dyson" ? dyson_h :
    top_wall_length;

assert(top_style == "cleantec" || top_style == "dyson" || top_style == "tube",
       "top_style must be \"cleantec\", \"dyson\", or \"tube\"");
assert(measurement == "inner" || measurement == "outer",
       "measurement must be \"inner\" or \"outer\"");
assert(top_measurement == "inner" || top_measurement == "outer",
       "top_measurement must be \"inner\" or \"outer\"");
assert(diameter > 0 && wall_length > 0 && wall_thickness > 0,
       "Diameter, length, and wall thickness must be positive.");
assert(top_diameter > 0 && top_wall_length > 0,
       "Top diameter and top length must be positive.");
assert(print_allowance >= 0,
       "Print allowance must be zero or a positive number.");
assert(
    dyson_h > dyson_rim_h + dyson_groove_h + dyson_groove_taper_h,
    "Dyson tip length must leave room for the shaft below the groove."
);
assert(bottom_sized > 0,
       "The print allowance removes the whole bottom diameter. Reduce the allowance or turn optimization off.");
assert(top_style != "tube" || top_sized > 0,
       "The print allowance removes the whole top diameter. Reduce the allowance or turn optimization off.");
assert(tube_id > 0.5,
       "Wall thickness leaves no airflow. Reduce it or increase the diameter.");
assert(top_style != "tube" || top_tube_id > 0.5,
       "Wall thickness leaves no airflow in the top tube. Reduce it or increase the top diameter.");
assert(alignment == "center" || alignment == "edge",
       "alignment must be \"center\" or \"edge\"");
assert(angle >= -90 && angle <= 90,
       "Angle must be from -90 to 90 degrees.");
assert(
    stopper_side == "none" || stopper_side == "inside" ||
    stopper_side == "outside" || stopper_side == "both",
    "stopper_side must be \"none\", \"inside\", \"outside\", or \"both\""
);
assert(stopper_side == "none" || (stopper_length > 0 && stopper_height > 0),
       "Stopper length and height must be positive.");
assert(facet > 0, "Facet size must be positive.");
assert(lead_in_chamfer >= 0, "Lead-in chamfer must be zero or a positive number.");

chamfer_size = min(lead_in_chamfer, wall_thickness / 3);

stopper_on = stopper_side != "none";
stopper_inside = stopper_side == "inside" || stopper_side == "both";
stopper_outside = stopper_side == "outside" || stopper_side == "both";

// Long enough that the outside cone stays within about 35 degrees of vertical.
// A stopper sits in this band, so keep room for its length.
transition_h = max(
    8,
    max(
        max(abs(tube_od - socket_od) * 0.7, abs(tube_id - socket_exit_d) * 0.7),
        stopper_on ? stopper_length : 0
    )
);

min_bore_r = min(tube_id, socket_exit_d) / 2;
assert(
    !stopper_inside || min_bore_r - stopper_height > 0.5,
    "Inside stopper closes the airflow. Reduce stopper height or increase the diameter."
);
// 45° print tapers on the stopper's top and bottom edges when optimizing.
stopper_chamfer = (optimize_print && stopper_on)
    ? min(stopper_height, stopper_length / 2)
    : 0;

// Shift that puts the tube's +X wall on the top's +X wall.
edge_offset = (alignment == "edge") ? (socket_od - tube_od) / 2 : 0;
// Centerline radius of a bend. Large enough that the passage stays open.
bend_r = max(socket_od, tube_od) * 0.8;
bend_steps = max(6, round(abs(angle) / 8));

bore_r = bore_d / 2;
eps = 0.02;

// Along one edge the centerline eases onto the flush wall while it turns.
// The run is long enough that this bend stays gentler than the tube radius.
// A short shift kinks both walls, especially at a small angle.
blend_len = (alignment == "edge")
    ? max(
        transition_h,
        max(
            sqrt(8 * abs(edge_offset) * tube_od),
            bend_r * abs(angle) * 0.01745329252
        )
    )
    : 0;
blend_steps = max(16, round(blend_len / 2));

function smooth(t) = t * t * (3 - 2 * t);
function lerp(a, b, t) = a + (b - a) * t;
function blend_delta(i) =
    let (
        s0 = (i - 1) / blend_steps,
        s1 = i / blend_steps,
        heading = angle * smooth((s0 + s1) / 2)
    ) [
        blend_len * sin(heading) / blend_steps + edge_offset * (smooth(s1) - smooth(s0)),
        0,
        -blend_len * cos(heading) / blend_steps
    ];
function blend_pos(i) = i <= 0 ? [0, 0, 0] : blend_pos(i - 1) + blend_delta(i);
function blend_outer_r(i) = lerp(socket_od / 2, tube_od / 2, smooth(i / blend_steps));
function blend_inner_r(i) = lerp(socket_exit_d / 2, tube_id / 2, smooth(i / blend_steps));
function arc_pos(u) =
    let (
        sweep = abs(angle) * u,
        side = angle < 0 ? -1 : 1
    ) [
        side * bend_r * (1 - cos(sweep)),
        0,
        -bend_r * sin(sweep)
    ];
function arc_dir(u) =
    let (
        sweep = abs(angle) * u,
        side = angle < 0 ? -1 : 1
    ) [side * sin(sweep), 0, -cos(sweep)];
function arc_outer_r(u) = lerp(socket_od / 2, tube_od / 2, u);
function arc_inner_r(u) = lerp(socket_exit_d / 2, tube_id / 2, u);

// How far the outer tip sits from the wall at distance s along the stopper.
// Optimize mode chamfers only the outer corners at 45° to the stopper's
// horizontal top and bottom edges (the print-bed / outer-edge reference),
// while the wall attachment stays the full length.
function stopper_extent(s) =
    let (c = stopper_chamfer, H = stopper_height, L = stopper_length)
        c <= 0 ? H
        : s <= c ? H - c + s
        : s >= L - c ? H - c + (L - s)
        : H;

module locking_lip(r_in, center_deg) {
    $fn = resolution;
    translate([0, 0, lip_z0])
        rotate([0, 0, center_deg - lip_angle / 2])
            rotate_extrude(angle = lip_angle, convexity = 4)
                polygon([
                    [bore_r + 0.2, 0],
                    [bore_r + 0.2, lip_h],
                    [r_in + 0.8, lip_h],
                    [r_in, lip_h - 0.8],
                    [r_in, 1.6]
                ]);
}

// Turn +Z to the requested direction and draw the children there.
module orient_z_to(dir) {
    length = norm(dir);
    d = dir / length;
    ax = [-d[1], d[0], 0];
    ang = atan2(sqrt(d[0] * d[0] + d[1] * d[1]), d[2]);
    if (norm(ax) < 1e-8) {
        if (d[2] < 0)
            rotate([180, 0, 0]) children();
        else
            children();
    } else {
        rotate(a = ang, v = ax) children();
    }
}

// Passage through the CLEANTEC socket. The socket base is z = 0.
module cleantec_void() {
    translate([0, 0, -eps])
        cylinder(h = 6 + eps, r1 = cleantec_exit_d / 2, r2 = bore_r);
    translate([0, 0, 6 - eps])
        cylinder(h = 32.2 + 2 * eps, r = bore_r);
    translate([0, 0, 38.2 - eps])
        cylinder(h = 1.8 + 2 * eps, r1 = bore_r, r2 = mouth_d / 2);
    translate([0, 0, 40 - eps])
        cylinder(h = 3.8 + 2 * eps, r = mouth_d / 2);
    translate([0, 0, 43.8 - eps])
        cylinder(h = cleantec_h - 43.8 + 1,
                 r1 = mouth_d / 2, r2 = cleantec_od / 2 - 0.65);
}

module cleantec_lips() {
    locking_lip(lip_deep_r, lip_centers[0]);
    locking_lip(lip_deep_r, lip_centers[1]);
    locking_lip(lip_shallow_r, lip_centers[2]);
}

// Male Dyson V6 tool tip. Free mouth at +Z = dyson_h; base at z = 0 joins
// the transition. Groove sits near the mouth so the vacuum latch catches
// it from the outside. Bore is a plain cylinder.
module dyson_solid() {
    od_r = dyson_od / 2;
    groove_r = dyson_groove_d / 2;
    // z rises from the transition up to the free mouth.
    z_shaft = dyson_h - dyson_rim_h - dyson_groove_h - dyson_groove_taper_h;
    z_groove0 = z_shaft + dyson_groove_taper_h;
    z_groove1 = z_groove0 + dyson_groove_h;
    z_mouth = dyson_h;

    rotate_extrude(convexity = 4)
        polygon([
            [0, 0],
            [od_r, 0],
            [od_r, z_shaft],
            [groove_r, z_groove0],
            [groove_r, z_groove1],
            [od_r, z_groove1],
            [od_r, z_mouth],
            [0, z_mouth],
        ]);
}

module dyson_void() {
    id_r = dyson_id / 2;
    translate([0, 0, -eps])
        cylinder(h = dyson_h + 2 * eps, r = id_r);
}

// Straight sized-tube solid cylinder of length `len`, with optional 45° outer
// lead-in chamfer at either the bottom (at_top=false) or top (at_top=true) free end.
module sized_tube_solid(len, r_od, face, at_top) {
    c = (face == "outer") ? min(chamfer_size, len / 3) : 0;
    if (c > 0 && at_top) {
        cylinder(h = len - c + eps, r = r_od);
        translate([0, 0, len - c])
            cylinder(h = c + eps, r1 = r_od, r2 = r_od - c);
    } else if (c > 0 && !at_top) {
        translate([0, 0, -eps])
            cylinder(h = c + eps, r1 = r_od - c, r2 = r_od);
        translate([0, 0, c - eps])
            cylinder(h = len - c + 2 * eps, r = r_od);
    } else {
        translate([0, 0, at_top ? 0 : -eps])
            cylinder(h = len + (at_top ? eps : 2 * eps), r = r_od);
    }
}

// Straight sized-tube inner bore of length `len`, with optional 45° inner
// lead-in chamfer at either the bottom (at_top=false) or top (at_top=true) free end.
module sized_tube_void(len, r_id, face, at_top) {
    c = (face == "inner") ? min(chamfer_size, len / 3) : 0;
    if (at_top) {
        translate([0, 0, -eps])
            cylinder(h = len + 2 * eps, r = r_id);
        if (c > 0)
            translate([0, 0, len - c])
                cylinder(h = c + 1, r1 = r_id, r2 = r_id + c + 1);
    } else {
        translate([0, 0, -1])
            cylinder(h = len + 1 + eps, r = r_id);
        if (c > 0)
            translate([0, 0, -1])
                cylinder(h = c + 1, r1 = r_id + c + 1, r2 = r_id);
    }
}

module top_void() {
    if (top_style == "cleantec")
        cleantec_void();
    else if (top_style == "dyson")
        dyson_void();
    else
        sized_tube_void(top_wall_length, top_tube_id / 2, top_measurement, true);
}

module top_solid() {
    if (top_style == "cleantec")
        cylinder(h = cleantec_h + eps, r = cleantec_od / 2);
    else if (top_style == "dyson")
        dyson_solid();
    else
        sized_tube_solid(top_wall_length, top_tube_od / 2, top_measurement, true);
}

module top_extras() {
    if (top_style == "cleantec")
        cleantec_lips();
}

// MeloenCreations watermelon slice brand mark (2D centered around origin,
// total width `w`, total height `0.466 * w`). All dimensions are self-contained
// so exported .scad files need no external SVG asset.
module melon_seed_2d(R, dist, ang, maj, mn) {
    rotate([0, 0, ang])
        translate([0, -dist * R])
            hull() {
                translate([0, 0.48 * maj * R])
                    circle(r = 0.52 * mn * R, $fn = 16);
                translate([0, -0.35 * maj * R])
                    circle(r = mn * R, $fn = 20);
            }
}

module melon_logo_2d(w) {
    R = w / 2;
    translate([0, 0.466 * R]) {
        difference() {
            intersection() {
                scale([1, 0.932]) circle(r = R, $fn = 48);
                translate([-R - 1, -R - 1]) square([2 * R + 2, R + 1]);
            }
            scale([0.824, 0.770]) circle(r = R, $fn = 48);
        }
        melon_seed_2d(R, 0.464,   0.0, 0.141, 0.088);
        melon_seed_2d(R, 0.480, -39.5, 0.142, 0.090);
        melon_seed_2d(R, 0.480,  39.5, 0.142, 0.090);
        melon_seed_2d(R, 0.540, -75.0, 0.145, 0.093);
        melon_seed_2d(R, 0.540,  75.0, 0.145, 0.093);
    }
}

// Uniform-depth cylindrical deboss on the -Y neutral outer face (orthogonal to
// both X edge shifts and X-Z bends).
module cyl_brand_deboss(r_outer, z_center, w, depth, flip_z = false) {
    band_h = w * 0.7 + 2;
    translate([0, 0, z_center])
        intersection() {
            rotate([90, flip_z ? 180 : 0, 0])
                linear_extrude(height = r_outer + 2, convexity = 6)
                    melon_logo_2d(w);
            difference() {
                cylinder(h = band_h, r = r_outer + 2, center = true);
                cylinder(h = band_h + 1, r = max(eps, r_outer - depth), center = true);
            }
        }
}

// Uniform-depth conical deboss fallback on a straight transition cone when both
// tube ends use outer-diameter mating faces.
module cone_brand_deboss(r1, r2, h, z0, w, depth) {
    r_max = max(r1, r2);
    z_mid = z0 + h / 2;
    intersection() {
        translate([0, 0, z_mid])
            rotate([90, 0, 0])
                linear_extrude(height = r_max + 2, convexity = 6)
                    melon_logo_2d(w);
        translate([0, 0, z0])
            difference() {
                cylinder(h = h, r1 = r1 + 2, r2 = r2 + 2);
                translate([0, 0, -0.5])
                    cylinder(
                        h = h + 1,
                        r1 = max(eps, r1 - depth),
                        r2 = max(eps, r2 - depth)
                    );
            }
    }
}

// Select one guaranteed non-mating outer face for the brand deboss.
brand_on_top_cleantec = watermark_logo && top_style == "cleantec";
brand_on_top_tube =
    watermark_logo && !brand_on_top_cleantec &&
    top_style == "tube" && top_measurement == "inner" &&
    wall_thickness >= 1.5 && top_wall_length >= 12 && top_tube_od >= 20;
brand_on_bottom_tube =
    watermark_logo && !brand_on_top_cleantec && !brand_on_top_tube &&
    measurement == "inner" &&
    wall_thickness >= 1.5 && wall_length >= 14 && tube_od >= 20;
brand_on_transition =
    watermark_logo && !brand_on_top_cleantec && !brand_on_top_tube && !brand_on_bottom_tube &&
    angle == 0 && alignment != "edge" && !stopper_outside &&
    wall_thickness >= 1.5 && transition_h >= 8 && min(tube_od, socket_od) >= 22;

module brand_deboss_straight(z_tube1, z_sock0, bottom_x = 0) {
    if (brand_on_top_cleantec) {
        // Outer CLEANTEC shell (4.15 mm solid wall) below the locking shelves.
        cyl_brand_deboss(cleantec_od / 2, z_sock0 + 11.5, 12.0, 0.45);
    } else if (brand_on_top_tube) {
        r_out = top_tube_od / 2;
        w = min(12.0, r_out * 0.72, (top_wall_length - 4) * 1.6);
        d = min(0.45, wall_thickness * 0.25);
        if (w >= 7.5)
            cyl_brand_deboss(r_out, z_sock0 + top_wall_length / 2, w, d);
    } else if (brand_on_bottom_tube) {
        r_out = tube_od / 2;
        w = min(12.0, r_out * 0.72, (wall_length - 4) * 1.6);
        d = min(0.45, wall_thickness * 0.25);
        z_pos = wall_length >= 26 ? 9.0 : wall_length / 2;
        if (w >= 7.5)
            translate([bottom_x, 0, 0])
                cyl_brand_deboss(r_out, z_pos, w, d);
    } else if (brand_on_transition) {
        w = min(10.0, min(tube_od, socket_od) * 0.34, transition_h * 1.45);
        d = min(0.42, wall_thickness * 0.24);
        if (w >= 7.5)
            cone_brand_deboss(tube_od / 2, socket_od / 2, transition_h, z_tube1, w, d);
    }
}

module brand_deboss_bent(tube_origin, tube_dir) {
    if (brand_on_top_cleantec) {
        cyl_brand_deboss(cleantec_od / 2, 11.5, 12.0, 0.45);
    } else if (brand_on_top_tube) {
        r_out = top_tube_od / 2;
        w = min(12.0, r_out * 0.72, (top_wall_length - 4) * 1.6);
        d = min(0.45, wall_thickness * 0.25);
        if (w >= 7.5)
            cyl_brand_deboss(r_out, top_wall_length / 2, w, d);
    } else if (brand_on_bottom_tube) {
        r_out = tube_od / 2;
        w = min(12.0, r_out * 0.72, (wall_length - 4) * 1.6);
        d = min(0.45, wall_thickness * 0.25);
        z_pos = wall_length >= 26 ? wall_length - 9.0 : wall_length / 2;
        if (w >= 7.5)
            translate(tube_origin)
                orient_z_to(tube_dir)
                    cyl_brand_deboss(r_out, z_pos, w, d, flip_z = true);
    }
}

// Proportional character advance (in em units) for Liberation Sans Bold so
// wrapped cylinder lettering spaces cleanly around narrow/wide glyphs.
function label_glyph_w(ch) =
    ch == " " ? 0.54 :
    (ch == "I" || ch == "i" || ch == "l" || ch == "1" || ch == "." || ch == "-") ? 0.56 :
    (ch == "M" || ch == "W" || ch == "m" || ch == "w") ? 1.08 :
    (ch == "f" || ch == "t" || ch == "r" || ch == "j") ? 0.62 :
    0.88;

function label_prefix_w(str, idx) =
    idx <= 0 ? 0 : label_prefix_w(str, idx - 1) + label_glyph_w(str[idx - 1]);

// Uniform-depth cylindrically wrapped text deboss on the +Y neutral outer face
// (opposite the -Y watermelon mark, and neutral to both X edge shifts and X-Z
// bends). Recessed inward so outer-mating tubes still insert cleanly.
module cyl_text_deboss(txt, r_outer, z_center, band_h, depth, flip_z = false) {
    n = len(txt);
    if (n > 0 && r_outer >= 8 && band_h >= 8 && depth >= 0.2) {
        total_em = max(1, label_prefix_w(txt, n));
        max_arc = min(2 * PI * r_outer * 0.44, 62);
        ch_size = min(5.2, band_h * 0.48, max_arc / total_em);
        if (ch_size >= 2.6) {
            r_in = max(eps, r_outer - depth);
            r_start = max(eps, r_in - 1.5);
            ext_h = (r_outer + 2) - r_start;
            translate([0, 0, z_center])
                intersection() {
                    union() {
                        for (i = [0 : n - 1]) {
                            ch = txt[i];
                            if (ch != " ") {
                                c_em = label_prefix_w(txt, i) + label_glyph_w(ch) / 2 - total_em / 2;
                                ang = (flip_z ? -1 : 1) * (c_em * ch_size / r_outer) * (180 / PI);
                                rotate([0, 0, ang])
                                    rotate([90, flip_z ? 180 : 0, 180])
                                        translate([0, 0, r_start])
                                            linear_extrude(height = ext_h, convexity = 4)
                                                text(
                                                    ch,
                                                    size = ch_size,
                                                    font = "Liberation Sans:style=Bold",
                                                    halign = "center",
                                                    valign = "center",
                                                    $fn = 24
                                                );
                            }
                        }
                    }
                    difference() {
                        cylinder(h = band_h + 2, r = r_outer + 2, center = true);
                        cylinder(h = band_h + 3, r = r_in, center = true);
                    }
                }
        }
    }
}

module top_label_deboss(z_sock0) {
    if (len(top_label) > 0) {
        if (top_style == "cleantec") {
            // Solid 4.15 mm outer shell; centered vertically on the socket.
            cyl_text_deboss(top_label, cleantec_od / 2, z_sock0 + 22.0, 26.0, 0.45);
        } else if (top_style == "dyson") {
            // Lower solid shaft below the latch groove (z = 0..19.8 mm).
            z_shaft = dyson_h - dyson_rim_h - dyson_groove_h - dyson_groove_taper_h;
            cyl_text_deboss(top_label, dyson_od / 2, z_sock0 + z_shaft / 2, z_shaft - 4.5, 0.38);
        } else if (wall_thickness >= 1.5 && top_wall_length >= 12 && top_tube_od >= 16) {
            d = min(0.42, wall_thickness * 0.22);
            cyl_text_deboss(top_label, top_tube_od / 2, z_sock0 + top_wall_length / 2, top_wall_length - 4.5, d);
        }
    }
}

module bottom_label_deboss_straight(bottom_x = 0) {
    if (len(bottom_label) > 0 && wall_thickness >= 1.5 && wall_length >= 12 && tube_od >= 16) {
        d = min(0.42, wall_thickness * 0.22);
        translate([bottom_x, 0, 0])
            cyl_text_deboss(bottom_label, tube_od / 2, wall_length / 2, wall_length - 4.5, d);
    }
}

module label_deboss_straight(z_sock0, bottom_x = 0) {
    top_label_deboss(z_sock0);
    bottom_label_deboss_straight(bottom_x);
}

module label_deboss_bent(tube_origin, tube_dir) {
    top_label_deboss(0);
    if (len(bottom_label) > 0 && wall_thickness >= 1.5 && wall_length >= 12 && tube_od >= 16) {
        d = min(0.42, wall_thickness * 0.22);
        translate(tube_origin)
            orient_z_to(tube_dir)
                cyl_text_deboss(bottom_label, tube_od / 2, wall_length / 2, wall_length - 4.5, d, flip_z = true);
    }
}

// 2D stopper profile. Y is along the adapter axis (print Z when straight).
// The wall edge follows the cone from r_lo to r_hi so the ridge merges with
// no gap. Tip height H is measured from the mid-span wall. The top and bottom
// edges stay horizontal; optimize mode cuts the outer corners at 45° to those
// edges so the overhang needs no support.
module stopper_outside_profile(r_lo, r_hi) {
    L = stopper_length;
    H = stopper_height;
    c = stopper_chamfer;
    r_ref = (r_lo + r_hi) / 2;
    r_tip = r_ref + H;
    // Follow the cone into the wall; clamp so a steep cone cannot push the
    // wall edge past the horizontal outer edge (which would invert the poly).
    r_outer_end = c > 0 ? r_tip - c : r_tip;
    r_wall_lo = min(r_lo - 0.2, r_outer_end);
    r_wall_hi = min(r_hi - 0.2, r_outer_end);
    if (c <= 0)
        polygon([
            [r_wall_lo, -L / 2],
            [r_tip, -L / 2],
            [r_tip, L / 2],
            [r_wall_hi, L / 2]
        ]);
    else if (c >= L / 2)
        // Pure 45° triangle: top and bottom outer edges meet at the tip.
        polygon([
            [r_wall_lo, -L / 2],
            [r_tip, 0],
            [r_wall_hi, L / 2]
        ]);
    else
        polygon([
            [r_wall_lo, -L / 2],
            [r_tip - c, -L / 2],
            [r_tip, -L / 2 + c],
            [r_tip, L / 2 - c],
            [r_tip - c, L / 2],
            [r_wall_hi, L / 2]
        ]);
}

module stopper_inside_profile(r_lo, r_hi) {
    L = stopper_length;
    H = stopper_height;
    c = stopper_chamfer;
    r_ref = (r_lo + r_hi) / 2;
    r_tip = max(eps, r_ref - H);
    r_inner_end = c > 0 ? r_tip + c : r_tip;
    // Into the wall (larger radius); clamp so the poly stays simple.
    r_wall_lo = max(r_lo + 0.2, r_inner_end);
    r_wall_hi = max(r_hi + 0.2, r_inner_end);
    if (c <= 0)
        polygon([
            [r_tip, -L / 2],
            [r_wall_lo, -L / 2],
            [r_wall_hi, L / 2],
            [r_tip, L / 2]
        ]);
    else if (c >= L / 2)
        polygon([
            [r_wall_lo, -L / 2],
            [r_wall_hi, L / 2],
            [r_tip, 0]
        ]);
    else
        polygon([
            [r_tip + c, -L / 2],
            [r_wall_lo, -L / 2],
            [r_wall_hi, L / 2],
            [r_tip + c, L / 2],
            [r_tip, L / 2 - c],
            [r_tip, -L / 2 + c]
        ]);
}

module stopper_ring(r_out_lo, r_out_hi, r_in_lo, r_in_hi) {
    if (stopper_outside)
        rotate_extrude(convexity = 4)
            stopper_outside_profile(r_out_lo, r_out_hi);
    if (stopper_inside)
        rotate_extrude(convexity = 4)
            stopper_inside_profile(r_in_lo, r_in_hi);
}

// Straight stopper between the tube and the top, centred on the transition.
// On a sloping transition the wall radius changes along the stopper. The
// profile's wall edge follows that cone so there is no gap; tip height is
// taken from the mid-span wall. The 45° faces stay relative to horizontal.
module straight_stopper(z_tube1, z_sock0, tube_shift = 0) {
    if (stopper_on) {
        z_mid = z_sock0 - transition_h / 2;
        t0 = max(0, min(1, (z_mid - stopper_length / 2 - z_tube1) / transition_h));
        t1 = max(0, min(1, (z_mid + stopper_length / 2 - z_tube1) / transition_h));
        t_mid = max(0, min(1, (z_mid - z_tube1) / transition_h));
        off = tube_shift * (1 - smooth(t_mid));
        r_out_lo = lerp(tube_od / 2, socket_od / 2, t0);
        r_out_hi = lerp(tube_od / 2, socket_od / 2, t1);
        r_in_lo = lerp(tube_id / 2, socket_exit_d / 2, t0);
        r_in_hi = lerp(tube_id / 2, socket_exit_d / 2, t1);
        translate([off, 0, z_mid])
            stopper_ring(r_out_lo, r_out_hi, r_in_lo, r_in_hi);
    }
}

// Stopper that follows the bent transition. Built from short axial rings
// whose profiles keep 45° chamfers relative to the local axis (world Z at
// the top of the bend). The shoulder on the outside of the elbow runs
// farther than the inside, so that wall stretches.
module bent_stopper(edge) {
    if (stopper_on) {
        path_len = edge ? blend_len : bend_r * abs(angle) * 0.01745329252;
        span = min(stopper_length, max(path_len, 0.1));
        s_mid = path_len / 2;
        s_start = max(0, s_mid - span / 2);
        steps = max(6, round(span / 1.0));
        for (i = [0 : steps - 1]) {
            a0 = s_start + i * span / steps;
            a1 = s_start + (i + 1) * span / steps;
            u0 = path_len > 0 ? a0 / path_len : 0;
            u1 = path_len > 0 ? a1 / path_len : 0;
            d0 = a0 - s_start;
            d1 = a1 - s_start;
            // Extent at each end of this segment from the outer-edge chamfer.
            e0 = stopper_extent(d0 * stopper_length / span);
            e1 = stopper_extent(d1 * stopper_length / span);
            if (edge) {
                i0 = max(0, min(blend_steps, round(u0 * blend_steps)));
                i1 = max(0, min(blend_steps, round(u1 * blend_steps)));
                dir0 = blend_delta(max(1, min(blend_steps, i0 + 1)));
                dir1 = blend_delta(max(1, min(blend_steps, i1 + 1)));
                o0 = blend_outer_r(i0);
                o1 = blend_outer_r(i1);
                n0 = blend_inner_r(i0);
                n1 = blend_inner_r(i1);
                if (stopper_outside)
                    difference() {
                        hull() {
                            translate(blend_pos(i0)) orient_z_to(dir0)
                                cylinder(h = 0.8, r = o0 + e0, center = true);
                            translate(blend_pos(i1)) orient_z_to(dir1)
                                cylinder(h = 0.8, r = o1 + e1, center = true);
                        }
                        hull() {
                            translate(blend_pos(i0)) orient_z_to(dir0)
                                cylinder(h = 1.2, r = max(eps, o0 - 0.05), center = true);
                            translate(blend_pos(i1)) orient_z_to(dir1)
                                cylinder(h = 1.2, r = max(eps, o1 - 0.05), center = true);
                        }
                    }
                if (stopper_inside)
                    difference() {
                        hull() {
                            translate(blend_pos(i0)) orient_z_to(dir0)
                                cylinder(h = 0.8, r = n0 + 0.05, center = true);
                            translate(blend_pos(i1)) orient_z_to(dir1)
                                cylinder(h = 0.8, r = n1 + 0.05, center = true);
                        }
                        hull() {
                            translate(blend_pos(i0)) orient_z_to(dir0)
                                cylinder(h = 1.2, r = max(eps, n0 - e0), center = true);
                            translate(blend_pos(i1)) orient_z_to(dir1)
                                cylinder(h = 1.2, r = max(eps, n1 - e1), center = true);
                        }
                    }
            } else {
                o0 = arc_outer_r(u0);
                o1 = arc_outer_r(u1);
                n0 = arc_inner_r(u0);
                n1 = arc_inner_r(u1);
                if (stopper_outside)
                    difference() {
                        hull() {
                            translate(arc_pos(u0)) orient_z_to(arc_dir(u0))
                                cylinder(h = 0.8, r = o0 + e0, center = true);
                            translate(arc_pos(u1)) orient_z_to(arc_dir(u1))
                                cylinder(h = 0.8, r = o1 + e1, center = true);
                        }
                        hull() {
                            translate(arc_pos(u0)) orient_z_to(arc_dir(u0))
                                cylinder(h = 1.2, r = max(eps, o0 - 0.05), center = true);
                            translate(arc_pos(u1)) orient_z_to(arc_dir(u1))
                                cylinder(h = 1.2, r = max(eps, o1 - 0.05), center = true);
                        }
                    }
                if (stopper_inside)
                    difference() {
                        hull() {
                            translate(arc_pos(u0)) orient_z_to(arc_dir(u0))
                                cylinder(h = 0.8, r = n0 + 0.05, center = true);
                            translate(arc_pos(u1)) orient_z_to(arc_dir(u1))
                                cylinder(h = 0.8, r = n1 + 0.05, center = true);
                        }
                        hull() {
                            translate(arc_pos(u0)) orient_z_to(arc_dir(u0))
                                cylinder(h = 1.2, r = max(eps, n0 - e0), center = true);
                            translate(arc_pos(u1)) orient_z_to(arc_dir(u1))
                                cylinder(h = 1.2, r = max(eps, n1 - e1), center = true);
                        }
                    }
            }
        }
    }
}

module centered_adapter() {
    z_tube1 = wall_length;
    z_sock0 = wall_length + transition_h;

    difference() {
        union() {
            sized_tube_solid(wall_length, tube_od / 2, measurement, false);
            translate([0, 0, z_tube1 - eps])
                cylinder(h = transition_h + 2 * eps,
                         r1 = tube_od / 2, r2 = socket_od / 2);
            translate([0, 0, z_sock0 - eps])
                top_solid();
        }

        union() {
            sized_tube_void(wall_length, tube_id / 2, measurement, false);
            translate([0, 0, z_tube1 - eps])
                cylinder(h = transition_h + 2 * eps,
                         r1 = tube_id / 2, r2 = socket_exit_d / 2);
            translate([0, 0, z_sock0]) top_void();
            brand_deboss_straight(z_tube1, z_sock0, 0);
            label_deboss_straight(z_sock0, 0);
        }
    }

    translate([0, 0, z_sock0]) top_extras();
    straight_stopper(z_tube1, z_sock0);
}

// Straight tube, shifted so its +X wall is flush with the top's +X wall.
module edge_adapter() {
    z_tube1 = wall_length;
    z_sock0 = wall_length + transition_h;

    difference() {
        union() {
            translate([edge_offset, 0, 0])
                sized_tube_solid(wall_length, tube_od / 2, measurement, false);
            hull() {
                translate([edge_offset, 0, z_tube1])
                    cylinder(h = 0.4, r = tube_od / 2, center = true);
                translate([0, 0, z_sock0])
                    cylinder(h = 0.4, r = socket_od / 2, center = true);
            }
            translate([0, 0, z_sock0 - eps])
                top_solid();
        }

        union() {
            translate([edge_offset, 0, 0])
                sized_tube_void(wall_length, tube_id / 2, measurement, false);
            hull() {
                translate([edge_offset, 0, z_tube1])
                    cylinder(h = 0.4, r = tube_id / 2, center = true);
                translate([0, 0, z_sock0 + 0.2])
                    cylinder(h = 0.4, r = socket_exit_d / 2, center = true);
            }
            translate([0, 0, z_sock0]) top_void();
            brand_deboss_straight(z_tube1, z_sock0, edge_offset);
            label_deboss_straight(z_sock0, edge_offset);
        }
    }

    translate([0, 0, z_sock0]) top_extras();
    straight_stopper(z_tube1, z_sock0, edge_offset);
}

module arc_station(u, radius) {
    translate(arc_pos(u))
        orient_z_to(arc_dir(u))
            cylinder(h = 0.8, r = radius, center = true);
}

module disk_at(pos, dir, radius) {
    translate(pos)
        orient_z_to(dir)
            cylinder(h = 0.8, r = radius, center = true);
}

// Top base at the origin. A positive angle bends toward +X, a negative angle toward -X.
// Along one edge, one smooth curve shifts the tube onto the flush wall as it turns.
module bent_adapter() {
    edge = alignment == "edge";
    tube_dir = edge
        ? blend_delta(blend_steps) / norm(blend_delta(blend_steps))
        : arc_dir(1);
    tube_origin = edge ? blend_pos(blend_steps) : arc_pos(1);
    tube_end = tube_origin + tube_dir * wall_length;
    tz = tube_dir[2];
    rim = tube_od / 2 * sqrt(max(0, 1 - tz * tz));
    lowest = tube_end[2] - rim;

    translate([0, 0, -lowest]) {
        difference() {
            union() {
                if (edge) {
                    for (i = [0 : blend_steps - 1]) {
                        hull() {
                            disk_at(blend_pos(i), blend_delta(i + 1), blend_outer_r(i));
                            disk_at(blend_pos(i + 1), blend_delta(min(blend_steps, i + 2)), blend_outer_r(i + 1));
                        }
                    }
                } else {
                    for (i = [0 : bend_steps - 1]) {
                        hull() {
                            arc_station(i / bend_steps, arc_outer_r(i / bend_steps));
                            arc_station((i + 1) / bend_steps, arc_outer_r((i + 1) / bend_steps));
                        }
                    }
                }
                translate(tube_origin)
                    orient_z_to(tube_dir)
                        sized_tube_solid(wall_length, tube_od / 2, measurement, true);
                translate([0, 0, -eps])
                    top_solid();
            }

            union() {
                if (edge) {
                    for (i = [0 : blend_steps - 1]) {
                        hull() {
                            disk_at(blend_pos(i), blend_delta(i + 1), blend_inner_r(i));
                            disk_at(blend_pos(i + 1), blend_delta(min(blend_steps, i + 2)), blend_inner_r(i + 1));
                        }
                    }
                } else {
                    for (i = [0 : bend_steps - 1]) {
                        hull() {
                            arc_station(i / bend_steps, arc_inner_r(i / bend_steps));
                            arc_station((i + 1) / bend_steps, arc_inner_r((i + 1) / bend_steps));
                        }
                    }
                }
                translate(tube_origin - tube_dir * 0.4)
                    orient_z_to(tube_dir)
                        sized_tube_void(wall_length + 0.4, tube_id / 2, measurement, true);
                top_void();
                brand_deboss_bent(tube_origin, tube_dir);
                label_deboss_bent(tube_origin, tube_dir);
            }
        }

        top_extras();
        bent_stopper(edge);
    }
}

module adapter_body() {
    if (angle == 0 && alignment != "edge")
        centered_adapter();
    else if (angle == 0)
        edge_adapter();
    else
        bent_adapter();
}

module forced_resolution() {
    $fn = resolution;
    children();
}

// Flats no longer than `facet`, and no coarser than 0.5 degrees.
module smooth_resolution() {
    $fn = 0;
    $fa = 0.5;
    $fs = facet;
    children();
}

module adapter() {
    if (resolution > 0)
        forced_resolution() adapter_body();
    else
        smooth_resolution() adapter_body();
}

adapter();

echo(Top_style = top_style);
echo(Tube_ID = tube_id);
echo(Tube_OD = tube_od);
echo(Top_ID = socket_exit_d);
echo(Top_OD = socket_od);
echo(Transition_h = transition_h);
echo(Total_length = wall_length + transition_h + socket_h);
echo(Edge_offset = edge_offset);
echo(Angle = angle);
echo(Bend_r = bend_r);
echo(Blend_len = blend_len);
echo(Stopper_side = stopper_side);
echo(Stopper_length = stopper_on ? stopper_length : 0);
echo(Stopper_height = stopper_on ? stopper_height : 0);
echo(Stopper_chamfer = stopper_chamfer);
echo(Print_allowance = allowance);
echo(Lead_in_chamfer = chamfer_size);
echo(Top_label = top_label);
echo(Bottom_label = bottom_label);
