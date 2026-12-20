"""Synthetic sliced package regressions; no slicer or printer required."""
import hashlib
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import inspect_3mf as inspector
import sliced_gcode as sliced
import slicer_export
from test_native_layout import mesh, plate, objmeta, MODEL, IDENTITY

GCODE = b"; HEADER_BLOCK_START\n; synthetic\n; HEADER_BLOCK_END\n; EXECUTABLE_BLOCK_START\nG1 X1\n; EXECUTABLE_BLOCK_END\n"
FIRST = "Metadata/plate_1.gcode"
SECOND = "Metadata/plate_2.gcode"


class SlicedGcodeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="sliced fixture ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "source.3mf"
        self.candidate = self.root / "candidate.3mf"
        self.make(self.source)

    def make(self, path, *, refs=(FIRST, SECOND), payloads=None, targets=None,
             indices=(1, 2), extra_plate=False, printable="1", members=((1, 0), (1, 1)),
             second_id=2, duplicate_key=False, external=False, duplicate_rel_id=False,
             include_rels=True, include_info=True, sidecar=None, native_metadata=False):
        obj = mesh(1)
        items = (f'<item objectid="1" transform="{IDENTITY} 1 1 0"/>'
                 f'<item objectid="1" transform="{IDENTITY} 32 1 0" printable="{printable}"/>')
        model = f'<model xmlns="{inspector.CORE[1:-1]}"><resources>{obj}</resources><build>{items}</build></model>'
        root_rel = (f'<Relationships xmlns="{inspector.REL[1:-1]}"><Relationship Id="r0" '
                    f'Type="{inspector.MODEL_REL}" Target="/{MODEL}"/></Relationships>')
        rows = []
        for pid, ref, member in zip((1, second_id), refs, members):
            group = (member,) if member and isinstance(member[0], int) else member
            value = plate(pid, str(pid), group)
            if ref is not None:
                value = value.replace("</plate>", f'<metadata key="gcode_file" value="{ref}"/></plate>')
            rows.append(value)
        if extra_plate:
            rows.append(plate(3, "empty", ()))
        config = "<config>" + (objmeta(1, "A", 1, 1) if native_metadata else "") + "".join(rows) + "</config>"
        if duplicate_key:
            config = config.replace(f'<metadata key="gcode_file" value="{FIRST}"/>',
                                    f'<metadata key="gcode_file" value="{FIRST}"/><metadata key="gcode_file" value="{SECOND}"/>')
        targets = [r for r in refs if r] if targets is None else targets
        relations = f'<Relationships xmlns="{inspector.REL[1:-1]}">' + "".join(
            f'<Relationship Id="r{0 if duplicate_rel_id else i}" Type="{sliced.GCODE_REL}" '
            f'Target="/{target}" TargetMode="{"External" if external else "Internal"}"/>'
            for i, target in enumerate(targets)) + "</Relationships>"
        info = "<config>" + "".join(f'<plate><metadata key="index" value="{i}"/></plate>'
                                    for i in indices) + "</config>"
        payloads = {FIRST: GCODE, SECOND: GCODE} if payloads is None else payloads
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, data in (("[Content_Types].xml", "<Types/>"), ("_rels/.rels", root_rel),
                               (MODEL, model), (sliced.MODEL_CONFIG, config),
                               ("Metadata/project_settings.config", "{}")):
                archive.writestr(name, data)
            if include_rels:
                archive.writestr(sliced.MODEL_RELS, relations)
            if include_info:
                archive.writestr(sliced.SLICE_INFO, info)
            for name, data in payloads.items():
                archive.writestr(name, data)
            if sidecar is not None:
                archive.writestr(FIRST + ".md5", sidecar)

    def verify(self, **kwargs):
        self.make(self.candidate, **kwargs)
        return inspector.inspect(self.candidate, verify_sliced=True)["sliced_plates"]

    def reject(self, pattern, **kwargs):
        with self.assertRaisesRegex(ValueError, pattern):
            self.verify(**kwargs)

    def test_two_printable_plates_and_optional_checksum(self):
        report = self.verify(sidecar=hashlib.md5(GCODE, usedforsecurity=False).hexdigest().upper())
        self.assertEqual([p["id"] for p in report["plates"]], ["1", "2"])
        self.assertEqual(report["plates"][0]["sha256"], hashlib.sha256(GCODE).hexdigest())
        self.assertTrue(report["plates"][0]["md5_checked"])
        self.assertFalse(report["plates"][1]["md5_checked"])

    def test_missing_and_orphaned_payloads(self):
        self.reject("missing G-code association", refs=(FIRST, None))
        self.reject("missing or orphaned", payloads={FIRST: GCODE})
        self.reject("missing or orphaned", payloads={FIRST: GCODE, SECOND: GCODE, "other.gcode": GCODE})

    def test_duplicate_and_swapped_associations(self):
        self.reject("mismatched G-code", refs=(FIRST, FIRST))
        self.reject("mismatched G-code", refs=(SECOND, FIRST))
        self.reject("duplicate native metadata", duplicate_key=True)
        self.reject("duplicate sliced plate ID", second_id=1)
        self.reject("duplicate or unmapped sliced instance", members=((1, 0), (1, 0)))
        self.reject("duplicate or unmapped sliced instance", members=((1, 0), (1, 9)))

    def test_relationship_and_slice_info_consistency(self):
        self.reject("missing sliced package", include_rels=False)
        self.reject("missing sliced package", include_info=False)
        self.reject("relationship targets differ", targets=[FIRST])
        self.reject("duplicate G-code relationship target", targets=[FIRST, FIRST, SECOND])
        self.reject("external G-code relationship", external=True)
        self.reject("duplicate or external G-code relationship", duplicate_rel_id=True)
        self.reject("unsafe package", targets=["../plate_1.gcode", SECOND])
        self.reject("slice info indices differ", indices=(1,))
        self.reject("duplicate slice info index", indices=(1, 1, 2))

    def test_empty_and_nonprintable_plates(self):
        self.assertEqual(self.verify(extra_plate=True)["empty_or_nonprintable_plates"], ["3"])
        report = self.verify(printable="0", refs=(FIRST, None), indices=(1,), payloads={FIRST: GCODE})
        self.assertEqual(report["empty_or_nonprintable_plates"], ["2"])
        self.reject("unexpected G-code association", printable="0")
        self.reject("invalid build item printable", printable="unknown")

    def test_payload_structure_and_integrity(self):
        for bad, message in (
            (b"", "empty or oversized"),
            (GCODE.replace(b"G1 X1\n", b"; no commands\n"), "missing executable command"),
            (GCODE.split(b"; EXECUTABLE_BLOCK_END")[0], "incomplete G-code"),
            (GCODE.rstrip(b"\n"), "unterminated"),
            (GCODE.replace(b"G1 X1", b"G1 \xff"), "invalid UTF-8"),
            (GCODE.replace(b"G1 X1", b"G1 \x00"), "control character"),
            (GCODE + b"; CONFIG_BLOCK_START\n", "incomplete G-code"),
            (GCODE + b"G1 X2\n", "outside G-code executable"),
            (GCODE.replace(b"; synthetic\n", b";" + b"x" * sliced.MAX_LINE + b"\n"), "line limit"),
        ):
            with self.subTest(message=message):
                self.reject(message, payloads={FIRST: GCODE, SECOND: bad})
        self.reject("MD5 mismatch", sidecar="0" * 32)
        self.reject("invalid G-code MD5", sidecar="0")
        for data in (GCODE + b"; CONFIG_BLOCK_START\n; example\n; CONFIG_BLOCK_END\n",
                     GCODE.replace(b"; EXECUTABLE_BLOCK_START", b"; CONFIG_BLOCK_START\n; example\n; CONFIG_BLOCK_END\n; EXECUTABLE_BLOCK_START")):
            self.assertEqual(len(self.verify(payloads={FIRST: data, SECOND: GCODE})["plates"]), 2)

    def test_corrupt_zip_payload_crc_is_rejected(self):
        # Use a stored member so flipping one byte damages its CRC without
        # depending on deflate implementation or recomputing the directory.
        self.make(self.candidate)
        stored = self.root / "stored.3mf"
        with zipfile.ZipFile(self.candidate) as source, zipfile.ZipFile(stored, "w") as dest:
            for member in source.infolist():
                dest.writestr(member.filename, source.read(member), compress_type=zipfile.ZIP_STORED)
        with zipfile.ZipFile(stored) as archive:
            offset = archive.getinfo(SECOND).header_offset
        data = bytearray(stored.read_bytes())
        name_size, extra_size = struct.unpack_from("<HH", data, offset + 26)
        start = offset + 30 + name_size + extra_size
        data[start + 3] ^= 1
        stored.write_bytes(data)
        with self.assertRaisesRegex(zipfile.BadZipFile, "CRC"):
            inspector.inspect(stored, verify_sliced=True)

    def test_unsliced_mode_preserves_old_behavior(self):
        self.make(self.candidate, refs=(FIRST, None), payloads={FIRST: b""}, include_rels=False)
        report = inspector.inspect(self.candidate)
        self.assertNotIn("sliced_plates", report)
        self.assertEqual(report["gcode_entries"], [FIRST])

    def fake_export(self, command, timeout, **kwargs):
        if "--help" in command:
            return subprocess.CompletedProcess(command, 0, "--slice --arrange --export-3mf", "")
        Path(command[command.index("--export-3mf") + 1]).write_bytes(self.candidate.read_bytes())
        return subprocess.CompletedProcess(command, 0, "", "")

    def test_export_rejects_silently_nonprintable_plate(self):
        # Source is an unsliced native project with two printable instances.
        self.make(self.source, refs=(None, None), payloads={}, include_rels=False, include_info=False)
        self.make(self.candidate, printable="0", refs=(FIRST, None),
                  indices=(1,), payloads={FIRST: GCODE})
        output = self.root / "result.gcode.3mf"
        with patch.object(slicer_export, "run", side_effect=self.fake_export):
            with self.assertRaisesRegex(ValueError, "printable plate inventory differs"):
                slicer_export.export("fake", [self.source], output, slice_all=True,
                                     expected_plates=2, expected_objects=2)
        self.assertFalse(output.exists())

    def test_intentional_nonprintable_plate_preserved(self):
        self.make(self.source, printable="0", refs=(None, None), payloads={},
                  include_rels=False, include_info=False, extra_plate=True)
        self.make(self.candidate, printable="0", refs=(FIRST, None), indices=(1,),
                  payloads={FIRST: GCODE}, extra_plate=True)
        output = self.root / "result.gcode.3mf"
        with patch.object(slicer_export, "run", side_effect=self.fake_export):
            result = slicer_export.export("fake", [self.source], output, slice_all=True,
                                         expected_plates=3, expected_objects=2)
        self.assertEqual(result["inspection"]["printable_plates"], {"1": 1})
        self.assertEqual(result["inspection"]["sliced_plates"]["empty_or_nonprintable_plates"], ["2", "3"])

    def test_arranged_export_needs_independent_expectation(self):
        self.make(self.candidate)
        output = self.root / "result.gcode.3mf"
        with patch.object(slicer_export, "run", side_effect=self.fake_export) as run:
            with self.assertRaisesRegex(ValueError, "independent printable plate expectation"):
                slicer_export.export("fake", [self.source], output, slice_all=True, arrange=True,
                                     expected_plates=2, expected_objects=2)
            run.assert_not_called()
        self.assertFalse(output.exists())
        with patch.object(slicer_export, "run", side_effect=self.fake_export):
            result = slicer_export.export("fake", [self.source], output, slice_all=True, arrange=True,
                                         expected_plates=2, expected_objects=2,
                                         expected_printable_plates={"1": 1, "2": 1})
        self.assertEqual(result["inspection"]["printable_plates"], {"1": 1, "2": 1})

    def test_explicit_expectation_rejects_missing_or_downgraded_plate(self):
        self.make(self.candidate, printable="0", refs=(FIRST, None),
                  indices=(1,), payloads={FIRST: GCODE})
        output = self.root / "result.gcode.3mf"
        with patch.object(slicer_export, "run", side_effect=self.fake_export):
            with self.assertRaisesRegex(ValueError, "printable plate inventory differs"):
                slicer_export.export("fake", [self.source], output, slice_all=True, arrange=True,
                                     expected_plates=2, expected_objects=2,
                                     expected_printable_plates={"1": 1, "2": 1})
        self.assertFalse(output.exists())

    def test_partial_downgrade_within_still_printable_plate(self):
        members = (((1, 0), (1, 1)), ())
        self.make(self.source, refs=(None, None), payloads={}, members=members,
                  include_rels=False, include_info=False)
        self.make(self.candidate, printable="0", refs=(FIRST, None), indices=(1,),
                  payloads={FIRST: GCODE}, members=members)
        # The same plate IDs and G-code set do not establish its expected
        # printable count: one of the two instances was silently disabled.
        output = self.root / "result.gcode.3mf"
        with patch.object(slicer_export, "run", side_effect=self.fake_export):
            with self.assertRaisesRegex(ValueError, "printable plate inventory differs"):
                slicer_export.export("fake", [self.source], output, slice_all=True,
                                     expected_plates=2, expected_objects=2)
        self.assertFalse(output.exists())

    def test_approved_layout_preserves_exact_printable_members(self):
        import native_layout
        self.make(self.source, refs=(None, None), payloads={}, include_rels=False,
                  include_info=False, native_metadata=True)
        observed = native_layout.describe(inspector.inspect(self.source, detailed=True))
        plan = {"schema": 1, "dialect": native_layout.DIALECT, "tolerance_mm": 0.001,
                "plates": observed["plates"]}
        for row in plan["plates"]:
            row["world_box"] = [[0, 0, 0], [50, 10, 10]]
            for instance in row["instances"]:
                del instance["world_bounds"]
        output = self.root / "result.gcode.3mf"
        self.make(self.candidate, printable="0", refs=(FIRST, None), indices=(1,),
                  payloads={FIRST: GCODE}, native_metadata=True)
        with patch.object(slicer_export, "run", side_effect=self.fake_export):
            with self.assertRaisesRegex(ValueError, "printable differs"):
                slicer_export.export("fake", [self.source], output, slice_all=True, arrange=True,
                                     expected_plates=2, expected_objects=2, expected_layout=plan)
            self.assertFalse(output.exists())
            self.make(self.candidate, native_metadata=True)
            result = slicer_export.export("fake", [self.source], output, slice_all=True, arrange=True,
                                          expected_plates=2, expected_objects=2, expected_layout=plan)
        self.assertEqual(result["layout_verification"]["instances"], 2)
        self.assertTrue(output.exists())

    def test_printable_expectation_validation(self):
        self.assertEqual(slicer_export.parse_printable_plates(["1:2", "3:1"]), {"1": 2, "3": 1})
        for values in (["1:1", "1:2"], ["01:1"], ["1:0"], ["1:-1"], ["1"], ["1025:1"]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                slicer_export.parse_printable_plates(values)
        for expected in ({}, {"1": True}, {"1": 3}, {"1": 1, "2": 1, "3": 1}):
            with self.subTest(expected=expected), self.assertRaises(ValueError):
                slicer_export.validate_printable_expectation(expected, 2, 2)

    def test_cli_export_passes_explicit_expectation(self):
        with patch.object(slicer_export, "detect", return_value="fake"), patch.object(
                slicer_export, "export", return_value={}) as export:
            self.assertEqual(slicer_export.main([str(self.source), "--slicer", "orca",
                                                "--output", str(self.root / "out.3mf"),
                                                "--slice-all", "--expected-plates", "2",
                                                "--expected-objects", "2",
                                                "--expected-printable-plate", "1:1",
                                                "--expected-printable-plate", "2:1"]), 0)
        self.assertEqual(export.call_args.kwargs["expected_printable_plates"], {"1": 1, "2": 1})

    def test_cli_export_rejects_incomplete_before_publish(self):
        output = self.root / "result.gcode.3mf"
        self.make(self.candidate, payloads={FIRST: GCODE})

        def fake(command, timeout, **kwargs):
            if "--help" in command:
                return subprocess.CompletedProcess(command, 0, "--slice --export-3mf", "")
            Path(command[command.index("--export-3mf") + 1]).write_bytes(self.candidate.read_bytes())
            return subprocess.CompletedProcess(command, 0, "", "")

        with patch.object(slicer_export, "run", side_effect=fake):
            with self.assertRaisesRegex(ValueError, "missing or orphaned"):
                slicer_export.export("fake", [self.source], output, slice_all=True,
                                     expected_plates=2, expected_objects=2)
            self.assertFalse(output.exists())
            self.make(self.candidate)
            result = slicer_export.export("fake", [self.source], output, slice_all=True,
                                          expected_plates=2, expected_objects=2)
            self.assertEqual(len(result["inspection"]["sliced_plates"]["plates"]), 2)
            self.assertTrue(output.exists())
            before = output.read_bytes()
            with self.assertRaisesRegex(ValueError, "new .3mf"):
                slicer_export.export("fake", [self.source], output, slice_all=True,
                                     expected_plates=2, expected_objects=2)
            self.assertEqual(output.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
