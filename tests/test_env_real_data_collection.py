"""Regression checks for raw collection accounting and anonymisation evidence."""
import hashlib
import json
import os
import tempfile
import unittest

from test_env_real_data import STATS, load, read, run, save


class RealDataCollectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="env-real-data-collection-")
        self.addCleanup(self.tmp.cleanup)
        self.app = os.path.join(self.tmp.name, "app")
        self.raw = os.path.join(self.tmp.name, "raw")
        os.makedirs(os.path.join(self.app, "evidence", "data"))
        os.makedirs(self.raw)
        self.manifest = os.path.join(self.app, "evidence", "data", "real-data.json")
        self.seed = os.path.join(self.app, "seed.json")
        self.parsed = os.path.join(self.raw, "parsed.jsonl")
        self.page = os.path.join(self.raw, "page.html")
        with open(self.page, "w", encoding="utf-8") as fh:
            fh.write("<p>Public catalogue facts</p>")
        save(self.manifest, {
            "seed_files": ["seed.json"],
            "kinds": [{"kind": "venues", "path": "data.venues", "identifying_fields": ["listing_id", "name"]}],
        })
        save(self.seed, {"data": {"venues": [{"listing_id": "invented-venue", "name": "Invented Cafe"}]}})
        self.records = [{"kind": "venues", "source_id": "public-catalogue", "page": "page.html",
                         "collected_at": "2026-12-08", "fields": {"listing_id": 987654321, "name": "Original Bistro"}}]

    def collect(self, *args):
        with open(self.parsed, "w", encoding="utf-8") as fh:
            for row in self.records:
                fh.write(json.dumps(row) + "\n")
        return run(STATS, "--app", self.app, "--raw", self.raw, "--parsed", self.parsed, *args)

    def test_clean_collection_counts_existing_files_and_writes_manifest(self):
        self.records.append({**self.records[0], "fields": {"listing_id": 987654322}})
        result = self.collect("--write")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        man = load(self.manifest)
        local = man["local_collection"][0]
        size = os.path.getsize(self.page)
        self.assertEqual((local["records"], local["pages"], local["raw_files"], local["raw_bytes"]), (2, 1, 1, size))
        self.assertEqual(local["by_source"], {"public-catalogue": 2})
        self.assertEqual(local["by_month"], {"2026-12": 2})
        self.assertEqual(local["raw_list_sha256"], hashlib.sha256(f"page.html\t{size}\n".encode()).hexdigest())
        self.assertEqual(man["leak_scan"]["hits"], 0)

    def test_missing_raw_page_does_not_overwrite_manifest_or_count_the_missing_file(self):
        self.records.append({**self.records[0], "page": "private-person-page.html"})
        before = read(self.manifest)
        result = self.collect("--write")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(read(self.manifest), before)
        self.assertIn("1 raw pages missing or not files", result.stderr)
        self.assertIn("2 records / 1 raw files", result.stdout)
        self.assertNotIn("private-person-page", result.stdout + result.stderr)

    def test_directory_is_not_counted_as_a_raw_file(self):
        os.makedirs(os.path.join(self.raw, "directory.html"))
        self.records[0]["page"] = "directory.html"
        before = read(self.manifest)
        result = self.collect("--write")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(read(self.manifest), before)
        self.assertIn("1 records / 0 raw files", result.stdout)

    def test_record_without_page_path_cannot_write_successful_collection(self):
        self.records[0].pop("page")
        before = read(self.manifest)
        result = self.collect("--write")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(read(self.manifest), before)
        self.assertIn("1 records lack a page path", result.stderr)

    def test_numeric_identifiers_match_across_json_string_and_integer_types(self):
        for raw_id, seed_id in ((987654321, 987654321), (987654321, "987654321"),
                                ("987654321", 987654321), (12, 12), (12, "12"), ("12", 12)):
            with self.subTest(raw_id=raw_id, seed_id=seed_id):
                self.records[0]["fields"] = {"listing_id": raw_id}
                save(self.seed, {"data": {"venues": [{"listing_id": seed_id}]}})
                result = self.collect("--write")
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertEqual(load(self.manifest)["leak_scan"]["hits"], 1)
                self.assertIn("1 found in the seed", result.stdout)
                self.assertNotIn(str(raw_id), result.stdout + result.stderr)

    def test_short_identifier_does_not_match_other_counts_or_parts_of_words(self):
        self.records[0]["fields"] = {"listing_id": 12, "name": "Ann"}
        save(self.seed, {"data": {"venues": [{"listing_id": 312, "name": "Annual Cafe", "seats": 12,
                                                "description": "Annual menu with 12 courses"}]}})
        result = self.collect("--write")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(load(self.manifest)["leak_scan"]["terms"], 2)

    def test_short_name_is_detected_as_a_token_without_printing_it(self):
        self.records[0]["fields"] = {"name": "Ann"}
        save(self.seed, {"data": {"venues": [{"description": "Hosted by Ann today"}]}})
        result = self.collect("--write")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(load(self.manifest)["leak_scan"]["hits"], 1)
        self.assertNotIn("ann", (result.stdout + result.stderr).lower())

    def test_month_counts_convert_timestamps_but_preserve_local_dates(self):
        man = load(self.manifest)
        man["timezone"] = "America/Los_Angeles"
        save(self.manifest, man)
        self.records = [{**self.records[0], "date": value} for value in
                        ("2026-12-01T00:30:00Z", "2026-12-01", "2026-12-01T00:30:00")]
        result = self.collect("--write")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(load(self.manifest)["local_collection"][0]["by_month"], {"2026-11": 1, "2026-12": 2})

    def test_without_timezone_month_counts_keep_source_local_month(self):
        self.records[0]["date"] = "2026-12-01T00:30:00+14:00"
        result = self.collect("--write")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(load(self.manifest)["local_collection"][0]["by_month"], {"2026-12": 1})

    def test_invalid_timezone_fails_before_writing_manifest(self):
        man = load(self.manifest)
        man["timezone"] = "not-an-iana-zone"
        save(self.manifest, man)
        before = read(self.manifest)
        result = self.collect("--write")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(read(self.manifest), before)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
