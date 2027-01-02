#!/usr/bin/env python3
"""Unit tests for Slice 1: SCAD lead-in chamfer, presets.json, pricing, validation, and URL state."""

from __future__ import annotations

import struct
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import generate  # noqa: E402
from shop import domain  # noqa: E402


class ScadChamferAndHelperTests(unittest.TestCase):
    def test_lead_in_chamfer_in_scad_template_and_substitute(self):
        source = generate.load_template()
        self.assertIn("lead_in_chamfer = 0.8;", source)
        self.assertIn("chamfer_size = min(lead_in_chamfer, wall_thickness / 3);", source)
        self.assertIn("module sized_tube_solid", source)
        self.assertIn("module sized_tube_void", source)
        updated = generate.substitute(source, 32, "inner", 30, 3, lead_in_chamfer=0.6)
        self.assertIn("lead_in_chamfer = 0.6;", updated)
        with self.assertRaises(ValueError):
            generate.substitute(source, 32, "inner", 30, 3, lead_in_chamfer=-0.1)

    def test_manifold_and_cgal_output_verification(self):
        generate.verify_manifold_output("Top level object is a 3D object (manifold):\n  Status: NoError\n")
        generate.verify_manifold_output("   Top level object is a 3D object (manifold):\n   Status:     NoError\n")
        generate.verify_manifold_output("Top level object is a 3D object (Nef polyhedron):\n  Simple:        yes\n")
        with self.assertRaises(RuntimeError):
            generate.verify_manifold_output("Top level object is a 3D object (manifold):\n  Status:     NonManifold\n")
        with self.assertRaises(RuntimeError):
            generate.verify_manifold_output("Top level object is a 3D object (Nef polyhedron):\n  Simple:        no\n")

    def test_binary_stl_header_verification(self):
        valid = b"\x00" * 80 + struct.pack("<I", 2) + b"\x00" * 100
        self.assertEqual(generate.verify_binary_stl(valid), 2)
        with self.assertRaises(RuntimeError):
            generate.verify_binary_stl(b"short")
        with self.assertRaises(RuntimeError):
            generate.verify_binary_stl(b"\x00" * 80 + struct.pack("<I", 0))


class PresetConfigTests(unittest.TestCase):
    def test_all_12_phase_1_presets_present_and_bilingual(self):
        presets = domain.list_presets()
        self.assertEqual(len(presets), 12)
        groups = {p["group"] for p in presets}
        self.assertEqual(groups, {"workshop", "household", "cordless"})
        for p in presets:
            self.assertTrue(p["label"]["nl"].strip())
            self.assertTrue(p["label"]["en"].strip())
            self.assertTrue(p["note"]["nl"].strip())
            self.assertTrue(p["note"]["en"].strip())
            expected_wall = 3.0 if p["group"] == "workshop" else 2.5
            self.assertAlmostEqual(p["defaults"]["wall_thickness"], expected_wall)

    def test_v6_label_excludes_newer_dyson_models_and_no_unreleased_connectors(self):
        v6 = domain.get_preset("dyson-v6-to-32")
        self.assertIsNotNone(v6)
        combined = " ".join([
            v6["label"]["nl"], v6["label"]["en"],
            v6["meta"]["nl"], v6["meta"]["en"],
            v6["note"]["nl"], v6["note"]["en"],
        ])
        for forbidden in ("V7", "V8", "V10", "V11", "V15", "Gen5"):
            self.assertNotIn(forbidden, combined)

        all_text = domain.PRESETS_PATH.read_text(encoding="utf-8").lower()
        for unreleased in ("shark", "v12", "male plug", "dyson ball"):
            self.assertNotIn(unreleased, all_text)

    def test_cleantec_socket_recorded_as_d27(self):
        data = domain.load_presets_data()
        self.assertEqual(data["fit_tests"]["cleantec_socket"]["accepts_plug"], "D27")
        self.assertTrue(data["fit_tests"]["cleantec_socket"]["passed"])


class PricingValidationUrlTests(unittest.TestCase):
    def test_preset_then_edit_updates_customized_and_price(self):
        cfg = domain.config_from_preset("tube-32-to-35", lang="nl")
        res = domain.evaluate(cfg)
        self.assertTrue(res.valid)
        self.assertFalse(res.customized)
        self.assertEqual(res.pricing.first_unit_cents, 1695)
        self.assertEqual(res.pricing.shipping_cents, 695)

        edited = domain.Configuration(**{**cfg.to_dict(), "bottom_diameter": 32.4})
        res2 = domain.evaluate(edited)
        self.assertTrue(res2.valid)
        self.assertTrue(res2.customized)
        self.assertEqual(res2.preset_id, "tube-32-to-35")
        self.assertEqual(res2.pricing.first_unit_cents, 1695)

        bent = domain.Configuration(**{**edited.to_dict(), "angle": 30.0})
        res3 = domain.evaluate(bent)
        self.assertTrue(res3.valid)
        self.assertEqual(res3.pricing.first_unit_cents, 2195)

    def test_extra_identical_adapter_and_free_shipping_threshold(self):
        cfg = domain.config_from_preset("festool-d27-to-35", lang="nl")
        bent = domain.Configuration(**{**cfg.to_dict(), "angle": 30.0})
        res2 = domain.evaluate(bent, quantity=2)
        self.assertEqual(res2.pricing.subtotal_cents, 2195 + 1195)
        self.assertEqual(res2.pricing.shipping_cents, 695)
        self.assertFalse(res2.pricing.free_shipping)

        res3 = domain.evaluate(bent, quantity=3)
        self.assertEqual(res3.pricing.subtotal_cents, 2195 + 2 * 1195)  # 4585 >= 4500
        self.assertEqual(res3.pricing.shipping_cents, 0)
        self.assertTrue(res3.pricing.free_shipping)
        self.assertEqual(res3.pricing.total_cents, 4585)
        self.assertEqual(res3.pricing.vat_cents, round(4585 * 21 / 121))

    def test_required_measurement_presets_block_until_entered(self):
        makita = domain.config_from_preset("makita-sander-cuff", lang="nl")
        res = domain.evaluate(makita)
        self.assertFalse(res.valid)
        self.assertTrue(any("bovendiameter" in e.lower() for e in res.errors))

        filled = domain.Configuration(**{**makita.to_dict(), "top_diameter": 25.4})
        res_ok = domain.evaluate(filled)
        self.assertTrue(res_ok.valid)
        self.assertTrue(res_ok.customized)

        bosch = domain.config_from_preset("bosch-karcher-dn35-plain", lang="en")
        res_b = domain.evaluate(bosch)
        self.assertFalse(res_b.valid)
        self.assertTrue(any("bottom diameter" in e.lower() for e in res_b.errors))

    def test_soft_wall_warning_vs_hard_airflow_block(self):
        cfg = domain.config_from_preset("henry-numatic-32", lang="en")
        thin = domain.Configuration(**{**cfg.to_dict(), "wall_thickness": 2.2})
        res = domain.evaluate(thin)
        self.assertTrue(res.valid)
        self.assertEqual(len(res.warnings), 1)
        self.assertIn("2.4 mm", res.warnings[0])

        too_thick = domain.Configuration(**{**cfg.to_dict(), "wall_thickness": 5.0})
        res_bad = domain.evaluate(too_thick)
        self.assertFalse(res_bad.valid)

        collapsed = domain.Configuration(
            top_style="tube", top_diameter=35.0, top_measurement="inner",
            bottom_diameter=10.0, bottom_measurement="outer", wall_thickness=4.0,
            optimize=True, print_allowance=0.6, preset_id=None, lang="en",
        )
        # sized = 9.4, tube_id = 9.4 - 8 = 1.4 > 0.5 -> valid; with inside stopper 1.0 closes bore
        stopped = domain.Configuration(**{**collapsed.to_dict(), "stopper_side": "inside", "stopper_height": 1.0})
        res_stop = domain.evaluate(stopped)
        self.assertFalse(res_stop.valid)

    def test_url_round_trip_and_brief_alias(self):
        cfg, qty = domain.from_query_string("?preset=henry-32&bottom=32.4&side=inner")
        self.assertEqual(cfg.preset_id, "henry-numatic-32")
        self.assertAlmostEqual(cfg.bottom_diameter, 32.4)
        self.assertEqual(cfg.bottom_measurement, "inner")
        self.assertEqual(qty, 1)
        res = domain.evaluate(cfg)
        self.assertTrue(res.valid)
        self.assertTrue(res.customized)

        roundtrip_cfg, roundtrip_qty = domain.from_query_string(res.url_query)
        self.assertEqual(roundtrip_cfg, cfg)
        self.assertEqual(roundtrip_qty, qty)

    def test_reprint_pricing_and_nl_address_validation(self):
        self.assertEqual(domain.calculate_reprint_pricing("reprint_fit_error"), (0, 0, 0, 0))
        sub, ship, tot, vat = domain.calculate_reprint_pricing("reprint_measurement_error")
        self.assertEqual((sub, ship, tot), (995, 695, 1690))
        self.assertEqual(vat, round(1690 * 21 / 121))

        self.assertEqual(
            domain.validate_address("Jan", "jan@example.nl", "Kerkstraat", "12A", "1234 AB", "Utrecht"),
            [],
        )
        # Check the rules of every country, also of the paused ones
        opened = {code: {**rate, "paused": False} for code, rate in domain.SHIPPING_COUNTRIES.items()}
        patcher = mock.patch.dict(domain.SHIPPING_COUNTRIES, opened)
        patcher.start()
        self.addCleanup(patcher.stop)
        for code, rate in domain.SHIPPING_COUNTRIES.items():
            args = ("Jan", "jan@example.nl", "Street", "1", rate["postcode_example"], "City")
            self.assertEqual(domain.validate_address(*args, country=code, state="TX"), [], code)
        # Regions outside the EU VAT area have other customs rules and PostNL rates
        for code, pc in (("ES", "35001"), ("ES", "51001"), ("FR", "97110"), ("DK", "3900"), ("IT", "47890"), ("DE", "27498"), ("FI", "22100"), ("GR", "630 86"), ("CY", "99010")):
            errs = domain.validate_address("Jan", "jan@example.nl", "Street", "1", pc, "City", country=code)
            self.assertEqual(len(errs), 1, (code, pc))
        errs = domain.validate_address("Jan", "bad", "Kerkstraat", "12", "90210", "Utrecht", lang="en")
        self.assertEqual(len(errs), 2)

    def test_render_scad_source_from_configuration(self):
        cfg = domain.config_from_preset("festool-d27-to-32", lang="nl")
        scad = domain.render_scad_source(cfg)
        self.assertIn('top_style = "cleantec";', scad)
        self.assertIn("diameter = 32;", scad)
        self.assertIn("lead_in_chamfer = 0.8;", scad)
        wm = generate.read_scad_watermark(scad)
        self.assertTrue(wm["verified"])
        self.assertTrue(wm["header_verified"])
        self.assertTrue(wm["has_logo_geometry"])
        self.assertTrue(wm["logo_enabled"])
        self.assertTrue(str(wm["watermark_id"]).startswith("MC-VAC-1-"))

    def test_stl_watermark_header_and_attribute_survival(self):
        triangles = 240
        raw = b"OpenSCAD Model".ljust(80, b"\x00") + struct.pack("<I", triangles) + (b"\x00" * 50 * triangles)
        stamped = generate.apply_stl_watermark(raw, source="FREE", fingerprint="deadbeef")
        self.assertEqual(len(stamped), len(raw))
        self.assertFalse(stamped.startswith(b"solid "))

        info = generate.read_stl_watermark(stamped)
        self.assertTrue(info["verified"])
        self.assertTrue(info["header_verified"])
        self.assertTrue(info["attribute_verified"])
        self.assertEqual(info["source"], "FREE")
        self.assertEqual(info["fingerprint"], "deadbeef")
        # 240 triangles fits 3 redundant copies of the ~37-byte signature
        self.assertEqual(len(info["attribute_matches"]), 3)

        # Ensure bit 15 (VisCAM color flag) is never set on any triangle attribute
        for idx in range(triangles):
            attr = struct.unpack_from("<H", stamped, 84 + idx * 50 + 48)[0]
            self.assertEqual(attr & 0x8000, 0)

        # Even if someone wipes the 80-byte STL header, the hidden attribute watermark survives
        wiped = b"Blender Export".ljust(80, b"\x00") + stamped[80:]
        info_wiped = generate.read_stl_watermark(wiped)
        self.assertFalse(info_wiped["header_verified"])
        self.assertTrue(info_wiped["attribute_verified"])
        self.assertTrue(info_wiped["verified"])
        self.assertEqual(info_wiped["source"], "FREE")
        self.assertEqual(info_wiped["fingerprint"], "deadbeef")

    def test_engraved_end_labels_and_cache_key_separation(self):
        # 1) Festool D27 + Makita BO5041 product model
        cfg_makita = domain.config_from_dict({
            "preset_id": "festool-d27-to-32",
            "top_style": "cleantec",
            "bottom_diameter": 31.0,
            "bottom_measurement": "inner",
            "bottom_length": 25.0,
            "bottom_brand": "Makita",
            "bottom_model": "BO5041",
        })
        self.assertEqual(domain.build_end_labels(cfg_makita), ("FESTOOL D27", "MAKITA BO5041"))
        scad_makita = domain.render_scad_source(cfg_makita)
        self.assertIn('top_label = "FESTOOL D27";', scad_makita)
        self.assertIn('bottom_label = "MAKITA BO5041";', scad_makita)
        self.assertIn("module cyl_text_deboss", scad_makita)

        # 2) Same exact geometry without product model -> size label + distinct STL cache key
        cfg_generic = domain.config_from_dict({
            "preset_id": "festool-d27-to-32",
            "top_style": "cleantec",
            "bottom_diameter": 31.0,
            "bottom_measurement": "inner",
            "bottom_length": 25.0,
        })
        self.assertEqual(domain.build_end_labels(cfg_generic), ("FESTOOL D27", "31mm"))
        self.assertNotEqual(domain.scad_cache_key(cfg_makita), domain.scad_cache_key(cfg_generic))

        # 3) Dyson V6 + Bosch Professional shortened cleanly
        cfg_bosch = domain.config_from_dict({
            "preset_id": "dyson-v6-to-32",
            "top_style": "dyson",
            "bottom_diameter": 35.0,
            "bottom_measurement": "inner",
            "bottom_brand": "Bosch Professional",
            "bottom_model": "GEX 125",
        })
        self.assertEqual(domain.build_end_labels(cfg_bosch), ("DYSON V6", "BOSCH GEX 125"))

        # 4) Miele preset + custom decimal bottom size
        cfg_miele = domain.config_from_dict({
            "preset_id": "miele-35-plain",
            "top_style": "tube",
            "top_diameter": 35.0,
            "bottom_diameter": 32.5,
        })
        self.assertEqual(domain.build_end_labels(cfg_miele), ("MIELE 35mm", "32.5mm"))

        # 5) Sanitization strips quotes/semicolons so OpenSCAD injection is impossible
        cfg_evil = domain.config_from_dict({
            "top_style": "tube",
            "top_diameter": 35.0,
            "bottom_diameter": 32.0,
            "bottom_brand": 'Makita"; evil()',
            "bottom_model": "BO5041",
        })
        scad_evil = domain.render_scad_source(cfg_evil)
        self.assertNotIn("evil()", scad_evil)
        self.assertIn('bottom_label = "MAKITA EVIL BO5041";', scad_evil)


if __name__ == "__main__":
    unittest.main()
