include <dimensions.scad>
size = default_size;
shift = default_shift;
enabled = true;
label = "default";
expected_label = "default";
assert(label == expected_label, "string parameter was not preserved");
assert(min(size) > 0, "dimensions must be positive");
if (enabled)
    translate(shift) cube(size);
