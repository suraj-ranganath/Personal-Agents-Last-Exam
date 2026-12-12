"""Tests for skills/env/skills/env-real-data: the check, the local statistics helper and the visual report."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "env", "skills", "env-real-data")
CHECK = os.path.join(SKILL, "scripts", "check_real_data.py")
STATS = os.path.join(SKILL, "scripts", "collect_stats.py")
EXAMPLES = os.path.join(SKILL, "scripts", "examples")


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save(path, data):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def run(*args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True)


class EnvRealDataTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="env-real-data-")
        for name in ("passing-example", "passing-example-local", "failing-example"):
            shutil.copytree(os.path.join(EXAMPLES, name), os.path.join(self.tmp, name))
        self.example = self.app("passing-example")
        self.manifest = os.path.join(self.example, "evidence", "data", "real-data.json")
        self.seed = os.path.join(self.example, "fixtures", "evaluation.json")
        self.dataset = os.path.join(self.example, "contribution", "dataset.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def app(self, name):
        return os.path.join(self.tmp, name)

    def check(self, *args, expected=0):
        report = os.path.join(self.tmp, "result.json")
        html = os.path.join(self.tmp, "result.html")
        result = run(CHECK, "--app", self.example, "--json", report, "--html", html, *args)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        return load(report), read(html)

    def test_passing_example_passes_and_writes_the_report(self):
        html = os.path.join(self.tmp, "passing.html")
        r = run(CHECK, "--app", self.app("passing-example"), "--html", html)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)
        self.assertIn("Local collection against the seed", r.stdout)
        page = read(html)
        self.assertIn("✓ PASS", page)
        self.assertIn("Real share by record kind and month", page)

    def test_failing_example_names_each_problem(self):
        html = os.path.join(self.tmp, "failing.html")
        r = run(CHECK, "--app", self.app("failing-example"), "--html", html)
        self.assertEqual(r.returncode, 1)
        for expected in ("months below 80% real", "below 80% real across all its records",
                         "no local collection statistics", "fewer than 5 records", "phone numbers outside 555-01xx",
                         "email addresses outside example/test domains", "links outside example/test hosts",
                         "no collection date", "no selection rule"):
            self.assertIn(expected, r.stdout)
        self.assertIn("✕ FAIL", read(html))

    def test_relabelled_record_without_a_page_hash_fails(self):
        labels = os.path.join(self.app("passing-example"), "evidence", "data", "labels.json")
        data = load(labels)
        first = next(k for k, v in data.items() if v.get("label") == "real")
        data[first].pop("page_sha256")
        save(labels, data)
        r = run(CHECK, "--app", self.app("passing-example"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("lack source_id or page_sha256", r.stdout)

    def test_time_sensitive_clock_is_advisory_and_uses_only_linked_sources(self):
        man = load(self.manifest)
        man["clocks"] = {f: "2027-06-01T09:00:00-07:00" for f in man["seed_files"]}
        man["collected"] = ["2027-06-01"]  # An unlinked date cannot make old inventory current.
        save(self.manifest, man)
        result, page = self.check()
        warnings = [n for n in result["notes"] if "advisory limit" in n]
        self.assertEqual(len(warnings), 1)
        self.assertIn("slots", warnings[0])
        self.assertIn("31 days", warnings[0])
        self.assertIn("✓ PASS", page)
        self.assertIn("31 days", page)
        relaxed, _ = self.check("--clock-days", "200")
        self.assertFalse(any("advisory limit" in n for n in relaxed["notes"]))

    def test_missing_or_mistyped_paths_cannot_pass_with_zero_samples(self):
        man = load(self.manifest)
        for k in man["kinds"]:
            if k["public"]:
                k["path"] = k["kind"]  # These arrays actually live under data.
        save(self.manifest, man)
        result, page = self.check(expected=1)
        self.assertIn("✕ FAIL", page)
        self.assertTrue(any("venues must be an array" in f for f in result["fails"]))
        self.assertTrue(any("slots must be an array" in f for f in result["fails"]))

    def test_empty_inputs_are_not_successful_evidence(self):
        man = load(self.manifest)
        for key in ("kinds", "seed_files"):
            with self.subTest(key=key):
                save(self.manifest, {**man, key: []})
                result, _ = self.check(expected=1)
                self.assertTrue(any(key in f for f in result["fails"]))
        save(self.manifest, man)
        seed = load(self.seed)
        seed["data"]["slots"] = []
        save(self.seed, seed)
        result, _ = self.check(expected=1)
        self.assertTrue(any("slots: no public records" in f for f in result["fails"]))

    def test_missing_seed_is_reported_as_an_evidence_error(self):
        os.unlink(self.seed)
        result, page = self.check(expected=1)
        self.assertTrue(any("cannot read seed" in f for f in result["fails"]))
        self.assertIn("✕ FAIL", page)

    def test_private_only_needs_no_public_collection_but_still_scans_seed(self):
        man = load(self.manifest)
        man["kinds"] = [k for k in man["kinds"] if not k["public"]]
        for key in ("local_collection", "local_distributions", "product_counts", "leak_scan"):
            man.pop(key)
        save(self.manifest, man)
        dataset = load(self.dataset)
        dataset["sources"] = [s for s in dataset["sources"] if s["kind"] == "synthetic"]
        save(self.dataset, dataset)
        seed = {"data": {"reservations": load(self.seed)["data"]["reservations"]}}
        save(self.seed, seed)
        report, page = self.check()
        self.assertFalse(report["fails"])
        self.assertIn("✓ PASS", page)
        seed["data"]["reservations"][0]["link"] = "https://outside.org/archive/site.example.com/menu"
        save(self.seed, seed)
        report, page = self.check(expected=1)
        self.assertTrue(any("links outside" in f for f in report["fails"]))
        self.assertNotIn("outside.org", page)

    def test_unrelated_old_source_does_not_reclassify_filled_months(self):
        before, _ = self.check()
        dataset = load(self.dataset)
        dataset["sources"].append({"source_id": "other", "kind": "collected",
                                   "collection": {"collected_at": "2025-01-01"}})
        save(self.dataset, dataset)
        after, _ = self.check()
        self.assertEqual(after["table"], before["table"])
        self.assertEqual(after["notes"], before["notes"])

    def test_low_share_and_rare_values_are_advisory_but_missing_filter_is_an_error(self):
        seed = load(self.seed)
        seed["data"]["venues"][0]["cuisine"] = "Rare cuisine"
        # Move 26 filled records into a month with 100 real records, giving 79%.
        for slot in seed["data"]["slots"][::5][:26]:
            slot["starts_at"] = "2026-12-11"
        save(self.seed, seed)
        result, page = self.check()
        self.assertTrue(any("below 80%" in n for n in result["notes"]))
        self.assertTrue(any("fewer than 5" in n for n in result["notes"]))
        self.assertIn("✓ PASS", page)
        adjusted, _ = self.check("--threshold", "0.75", "--min-per-filter", "1")
        self.assertFalse(any("below" in n or "fewer than" in n for n in adjusted["notes"]))
        del seed["data"]["venues"][0]["cuisine"]
        save(self.seed, seed)
        failed, _ = self.check(expected=1)
        self.assertTrue(any("missing declared filter field cuisine" in f for f in failed["fails"]))

    def test_month_uses_counting_zone_and_preserves_date_only_records(self):
        seed = load(self.seed)
        seed["data"]["slots"][0]["starts_at"] = "2026-11-01T00:30:00Z"
        seed["data"]["slots"][1]["starts_at"] = "2026-11-01"
        save(self.seed, seed)
        result, _ = self.check()
        slots = {r["month"]: r for r in result["table"] if r["kind"] == "slots"}
        self.assertEqual(slots["2026-10"]["filled"], 1)
        self.assertEqual(slots["2026-11"]["filled"], 1)

    def test_collect_stats_writes_the_local_collection_and_finds_a_leak(self):
        local = self.app("passing-example-local")
        args = ("--app", self.app("passing-example"), "--raw", local, "--parsed", os.path.join(local, "parsed.jsonl"))
        r = run(STATS, *args, "--write")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        man = load(os.path.join(self.app("passing-example"), "evidence", "data", "real-data.json"))
        venues = next(x for x in man["local_collection"] if x["kind"] == "venues")
        self.assertEqual(venues["records"], 1240)
        self.assertEqual(sum(venues["by_source"].values()), venues["records"])
        self.assertIn("venues", man["local_distributions"])
        self.assertEqual(man["leak_scan"]["hits"], 0)
        seed = os.path.join(self.app("passing-example"), "fixtures", "evaluation.json")
        s = load(seed)
        s["data"]["venues"][0]["description"] = "Once called Realname Bistro 5."
        save(seed, s)
        r = run(STATS, *args)
        self.assertEqual(r.returncode, 1)
        self.assertIn("1 found in the seed", r.stdout)


if __name__ == "__main__":
    unittest.main()
