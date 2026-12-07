"""Offline checks: no Drive or GitHub requests, no production content writes."""

from pathlib import Path
from datetime import datetime, timedelta, timezone
import tempfile
import unittest

from sync_drive_content import FOLDER, apply_plan, frontmatter, plan_sync


WATCH = b'''---
title: Just a Chill Guy - Part 2
series: Just a Chill Guy
date: 2026-11-01
image: /images/messages/chillguy.jpg
guide_url: /discipleship-guide/chillguy-pt2/
draft: false
---
'''
GUIDE = b'''---
title: Just a Chill Guy - Part 2
series: Just a Chill Guy
date: 2026-11-01
slug: chillguy-pt2
---
Guide body with two trailing spaces.  
'''


def item(id, name, mime="text/markdown"):
    return dict(id=id, name=name, mimeType=mime,
                createdTime=datetime.now(timezone.utc).isoformat())


class FakeDrive:
    def __init__(self):
        self.folders = {
            "root": [item("week", "2026-11-01 Just a Chill Guy P2", FOLDER)],
            "week": [item("watch", "Watch - 2026-11-01 Just a Chill Guy P2.md"),
                     item("guide", "Guide - 2026-11-01 Just a Chill Guy P2.md"),
                     item("image", "chillguy.jpg", "image/jpeg"),
                     item("transcript", "Clean Transcript", "application/vnd.google-apps.document")],
        }
        self.data = {"watch": WATCH, "guide": GUIDE, "image": b"\xff\xd8\xfftest-jpeg"}

    def children(self, id):
        return self.folders[id]

    def metadata(self, id):
        for items in self.folders.values():
            for entry in items:
                if entry["id"] == id:
                    return entry
        return item(id, "Source folder", FOLDER)

    def download(self, item):
        return self.data[item["id"]]


class SyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.drive = FakeDrive()

    def test_routing_preserves_bytes_and_repeated_runs_are_unchanged(self):
        plan = plan_sync(self.drive, "root", self.root)
        self.assertEqual(len(plan), 4)  # Includes new series landing page.
        directory = self.root / "content/messages/2026-11-just-a-chill-guy"
        self.assertEqual(plan[directory / "Watch - 2026-11-01 Just a Chill Guy P2.md"], WATCH)
        self.assertIn(directory / "_index.md", plan)
        self.assertEqual(frontmatter(plan[directory / "_index.md"])["slug"], "just-a-chill-guy")
        self.assertEqual(len(apply_plan(plan, self.root, dry_run=True)), 4)
        self.assertEqual(list(self.root.iterdir()), [])
        apply_plan(plan, self.root)
        self.assertEqual((self.root / "content/discipleship-guide/Guide - 2026-11-01 Just a Chill Guy P2.md").read_bytes(), GUIDE)
        self.assertEqual((directory / "chillguy.jpg").read_bytes(), self.drive.data["image"])
        self.assertFalse((self.root / "static").exists())
        self.assertEqual(apply_plan(plan_sync(self.drive, "root", self.root), self.root), [])

    def test_existing_series_directory_is_preserved(self):
        directory = self.root / "content/messages/Just A Chill Guy"
        directory.mkdir(parents=True)
        index = directory / "_index.md"
        original = WATCH.replace(b"series: Just a Chill Guy", b"series: Just A Chill Guy")
        index.write_bytes(original)
        plan = plan_sync(self.drive, "week", self.root)
        self.assertIn(directory / "Watch - 2026-11-01 Just a Chill Guy P2.md", plan)
        self.assertIn(index, plan)
        self.assertEqual(str(frontmatter(plan[index])["lastmod"]), "2026-11-01")
        self.assertEqual(plan[index].replace(b'\nlastmod: "2026-11-01"', b''), original)
        self.assertEqual(index.read_bytes(), original)

    def test_png_sync_preserves_bytes_and_exact_filename(self):
        for extension in ("png", "PNG"):
            for image_only in (False, True):
                with self.subTest(extension=extension, image_only=image_only):
                    self.root = Path(self.temp.name).resolve() / f"{extension}-{image_only}"
                    drive = FakeDrive()
                    name = f"chillguy.{extension}"
                    drive.folders["week"][2].update(name=name, mimeType="image/png")
                    drive.data["image"] = b"\x89PNG\r\n\x1a\ntest-png"
                    drive.data["watch"] = WATCH.replace(b"chillguy.jpg", name.encode())
                    if image_only:
                        directory = self.root / "content/messages/2026-11-just-a-chill-guy"
                        directory.mkdir(parents=True, exist_ok=True)
                        (directory / "_index.md").write_bytes(drive.data["watch"])
                        drive.folders["week"] = [drive.folders["week"][2]]
                    plan = plan_sync(drive, "week", self.root, explicit_folder=image_only)
                    self.assertEqual(plan[self.root / "content/messages/2026-11-just-a-chill-guy" / name], drive.data["image"])
                    if not image_only:
                        index = self.root / "content/messages/2026-11-just-a-chill-guy/_index.md"
                        self.assertEqual(frontmatter(plan[index])["image"], f"/images/messages/{name}")

    def test_image_only_requires_unambiguous_series(self):
        self.drive.folders["week"] = [self.drive.folders["week"][2]]
        with self.assertRaisesRegex(ValueError, "cannot identify a unique series"):
            plan_sync(self.drive, "week", self.root, explicit_folder=True)
        for name, series in [("one", "One"), ("two", "Two")]:
            directory = self.root / "content/messages" / name
            directory.mkdir(parents=True)
            (directory / "_index.md").write_bytes(WATCH.replace(b"Just a Chill Guy", series.encode()))
        with self.assertRaisesRegex(ValueError, "cannot identify a unique series"):
            plan_sync(self.drive, "week", self.root, explicit_folder=True)

    def test_jpeg_extensions_and_spaces_preserve_filename(self):
        for name in ("Series Art.jpeg", "Series Art.JPG", "Series Art.JPEG"):
            with self.subTest(name=name):
                drive = FakeDrive()
                drive.folders["week"][2]["name"] = name
                drive.data["watch"] = WATCH.replace(b"chillguy.jpg", name.encode())
                plan = plan_sync(drive, "week", self.root)
                destination = self.root / "content/messages/2026-11-just-a-chill-guy" / name
                self.assertEqual(plan[destination], drive.data["image"])

    def test_guide_and_image_use_existing_series(self):
        directory = self.root / "content/messages/old-series-folder"
        directory.mkdir(parents=True)
        (directory / "_index.md").write_bytes(WATCH)
        self.drive.folders["week"] = self.drive.folders["week"][1:3]
        plan = plan_sync(self.drive, "week", self.root, explicit_folder=True)
        self.assertEqual(plan[directory / "chillguy.jpg"], self.drive.data["image"])

    def test_artwork_for_new_series_requires_watch(self):
        self.drive.folders["week"] = self.drive.folders["week"][1:3]
        with self.assertRaisesRegex(ValueError, "new series artwork requires a Watch"):
            plan_sync(self.drive, "week", self.root, explicit_folder=True)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_local_image_references_are_preserved(self):
        for reference in ["chillguy.jpg", "/messages/just-a-chill-guy/chillguy.jpg"]:
            with self.subTest(reference=reference):
                self.drive.data["watch"] = WATCH.replace(b"/images/messages/chillguy.jpg", reference.encode())
                plan = plan_sync(self.drive, "week", self.root)
                self.assertIn(self.drive.data["watch"], plan.values())

    def test_same_artwork_name_in_different_series_is_allowed(self):
        self.drive.folders["root"].append(item("other", "Other series", FOLDER))
        self.drive.folders["other"] = [item("other-watch", "Watch - Other.md"),
                                       item("other-guide", "Guide - Other.md"),
                                       item("other-image", "chillguy.jpg", "image/jpeg")]
        self.drive.data["other-watch"] = WATCH.replace(b"Just a Chill Guy", b"Another Series")
        self.drive.data["other-guide"] = GUIDE.replace(b"Just a Chill Guy", b"Another Series")
        self.drive.data["other-image"] = b"\xff\xd8\xffdifferent"
        plan = plan_sync(self.drive, "root", self.root)
        self.assertEqual(len([p for p in plan if p.suffix == ".jpg"]), 2)

    def test_image_signature_must_match_extension(self):
        for name, raw, message in [
            ("chillguy.png", b"not a PNG", "not a PNG"),
            ("chillguy.png", b"\xff\xd8\xfftest-jpeg", "not a PNG"),
            ("chillguy.png", b"\x89PNG", "not a PNG"),
            ("chillguy.jpg", b"\x89PNG\r\n\x1a\ntest-png", "not a JPEG"),
        ]:
            with self.subTest(name=name, raw=raw):
                drive = FakeDrive()
                drive.folders["week"][2]["name"] = name
                drive.data["watch"] = WATCH.replace(b"chillguy.jpg", name.encode())
                drive.data["image"] = raw
                with self.assertRaisesRegex(ValueError, message):
                    plan_sync(drive, "week", self.root)
                self.assertEqual(list(self.root.iterdir()), [])

    def test_jpeg_and_png_together_are_rejected(self):
        self.drive.folders["week"].append(item("png", "chillguy.png", "image/png"))
        for explicit in (False, True):
            with self.subTest(explicit=explicit):
                with self.assertRaisesRegex(ValueError, "at most one" if explicit else "exactly one"):
                    plan_sync(self.drive, "week", self.root, explicit_folder=explicit)

    def test_multiple_parts_create_one_index_with_first_date_and_latest_lastmod(self):
        self.drive.folders["root"].append(item("earlier", "Z earlier message", FOLDER))
        self.drive.folders["earlier"] = [
            item("watch1", "Watch - Part 1.md"), item("guide1", "Guide - Part 1.md"),
            item("image", "chillguy.jpg", "image/jpeg")]
        self.drive.data["watch1"] = WATCH.replace(b"2026-11-01", b"2026-10-25").replace(b"Part 2", b"Part 1").replace(b"pt2", b"pt1")
        self.drive.data["guide1"] = GUIDE.replace(b"2026-11-01", b"2026-10-25").replace(b"Part 2", b"Part 1").replace(b"pt2", b"pt1")
        plan = plan_sync(self.drive, "root", self.root)
        directory = self.root / "content/messages/2026-10-just-a-chill-guy"
        data = frontmatter(plan[directory / "_index.md"])
        self.assertEqual(str(data["date"]), "2026-10-25")
        self.assertEqual(str(data["lastmod"]), "2026-11-01")
        self.assertEqual(len([p for p in plan if p.parent == directory]), 4)

    def test_later_month_reuses_existing_prefixed_directory(self):
        apply_plan(plan_sync(self.drive, "root", self.root), self.root)
        self.drive.data["watch"] = WATCH.replace(b"2026-11-01", b"2026-12-06")
        self.drive.data["guide"] = GUIDE.replace(b"2026-11-01", b"2026-12-06")
        plan = plan_sync(self.drive, "root", self.root)
        directory = self.root / "content/messages/2026-11-just-a-chill-guy"
        self.assertIn(directory / "Watch - 2026-11-01 Just a Chill Guy P2.md", plan)
        self.assertEqual(str(frontmatter(plan[directory / "_index.md"])["lastmod"]), "2026-12-06")
        self.assertFalse(any(p.parent.name == "2026-12-just-a-chill-guy" for p in plan))

    def test_existing_index_preserves_content_and_old_sync_does_not_regress_lastmod(self):
        directory = self.root / "content/messages/just-a-chill-guy"
        directory.mkdir(parents=True)
        index = directory / "_index.md"
        original = WATCH.replace(b"---\n", b"---\nlastmod: '2026-10-25' # keep comment\n", 1) + b"Series introduction.\n"
        index.write_bytes(original)
        # A later message already in GitHub also contributes to lastmod.
        (directory / "later.md").write_bytes(WATCH.replace(b"2026-11-01", b"2026-11-08"))
        plan = plan_sync(self.drive, "week", self.root)
        updated = plan[index]
        self.assertEqual(updated, original.replace(b"'2026-10-25'", b'"2026-11-08"'))
        apply_plan(plan, self.root)
        self.assertNotIn(index, plan_sync(self.drive, "week", self.root))

    def test_incomplete_upload_fails_without_writing(self):
        self.drive.folders["week"].pop(1)
        with self.assertRaisesRegex(ValueError, "exactly one"):
            plan_sync(self.drive, "root", self.root)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_scheduled_sync_without_artwork_reuses_existing_image(self):
        image = self.root / "static/images/messages/chillguy.jpg"
        image.parent.mkdir(parents=True)
        image.write_bytes(self.drive.data["image"])
        self.drive.folders["week"] = [i for i in self.drive.folders["week"] if i["id"] != "image"]
        plan = plan_sync(self.drive, "root", self.root)
        self.assertEqual(len(plan), 3)
        self.assertNotIn(image, plan)
        self.assertIn(WATCH, plan.values())
        apply_plan(plan, self.root)
        self.assertEqual(image.read_bytes(), self.drive.data["image"])

    def test_scheduled_sync_shares_artwork_between_folders(self):
        self.drive.folders["root"].append(item("later", "Part 3", FOLDER))
        self.drive.folders["later"] = [item("watch3", "Watch - Part 3.md"),
                                       item("guide3", "Guide - Part 3.md")]
        self.drive.data["watch3"] = WATCH.replace(b"pt2", b"pt3").replace(b"Part 2", b"Part 3")
        self.drive.data["guide3"] = GUIDE.replace(b"pt2", b"pt3").replace(b"Part 2", b"Part 3")
        plan = plan_sync(self.drive, "root", self.root)
        self.assertEqual(len(plan), 6)
        self.assertIn(self.drive.data["watch3"], plan.values())
        self.assertEqual(len([p for p in plan if p.suffix == ".jpg"]), 1)

    def test_explicit_folder_syncs_each_partial_combination(self):
        for ids in [("watch",), ("guide",), ("image",),
                    ("watch", "guide"), ("watch", "image"), ("guide", "image"),
                    ("watch", "guide", "image")]:
            with self.subTest(ids=ids):
                drive = FakeDrive()
                drive.folders["week"] = [i for i in drive.folders["week"] if i["id"] in ids]
                if "image" in ids and "watch" not in ids:
                    directory = self.root / "content/messages/existing-series"
                    directory.mkdir(parents=True, exist_ok=True)
                    (directory / "_index.md").write_bytes(WATCH)
                plan = plan_sync(drive, "week", self.root, explicit_folder=True)
                self.assertEqual(len(plan), len(ids) + ("watch" in ids))
                for id in ids:
                    self.assertIn(drive.data[id], plan.values())
                self.assertFalse((self.root / "static").exists())

    def test_explicit_folder_does_not_recurse(self):
        self.assertEqual(plan_sync(self.drive, "root", self.root, explicit_folder=True), {})

    def test_explicit_folder_still_validates_available_files(self):
        for id, raw, message in [
            ("watch", b"No front matter", "front matter"),
            ("guide", GUIDE.replace(b"slug: chillguy-pt2", b"slug: Invalid Slug"), "slug"),
            ("image", b"not a JPEG", "not a JPEG"),
        ]:
            with self.subTest(id=id):
                drive = FakeDrive()
                drive.folders["week"] = [i for i in drive.folders["week"] if i["id"] == id]
                drive.data[id] = raw
                with self.assertRaisesRegex(ValueError, message):
                    plan_sync(drive, "week", self.root, explicit_folder=True)

    def test_explicit_folder_rejects_duplicate_types(self):
        self.drive.folders["week"].append(item("other-guide", "Guide - Other.md"))
        with self.assertRaisesRegex(ValueError, "at most one"):
            plan_sync(self.drive, "week", self.root, explicit_folder=True)

    def test_explicit_folder_keeps_relationship_checks_for_present_pairs(self):
        self.drive.folders["week"] = [i for i in self.drive.folders["week"] if i["id"] != "image"]
        self.drive.data["watch"] = WATCH.replace(b"chillguy-pt2", b"wrong-guide")
        with self.assertRaisesRegex(ValueError, "guide_url"):
            plan_sync(self.drive, "week", self.root, explicit_folder=True)

    def test_explicit_folder_age_filter_and_override(self):
        self.drive.folders["root"][0]["createdTime"] = "2020-01-01T00:00:00Z"
        self.drive.folders["week"] = [i for i in self.drive.folders["week"] if i["id"] == "guide"]
        self.assertEqual(plan_sync(self.drive, "week", self.root, explicit_folder=True), {})
        plan = plan_sync(self.drive, "week", self.root, explicit_folder=True, all_folders=True)
        self.assertEqual(list(plan.values()), [GUIDE])

    def test_broken_links_and_non_jpeg_are_rejected(self):
        for key, raw, message in [
            ("watch", WATCH.replace(b"chillguy-pt2", b"wrong-guide"), "guide_url"),
            ("watch", WATCH.replace(b"chillguy.jpg", b"wrong.jpg"), "image must reference"),
            ("image", b"not a JPEG", "not a JPEG"),
            ("guide", GUIDE.replace(b"2026-11-01", b"2026-11-02"), "date/series"),
        ]:
            with self.subTest(message=message):
                drive = FakeDrive()
                drive.data[key] = raw
                with self.assertRaisesRegex(ValueError, message):
                    plan_sync(drive, "root", self.root)

    def test_conflicting_duplicate_destinations_are_rejected(self):
        self.drive.folders["root"].append(item("other", "Another week", FOLDER))
        self.drive.folders["other"] = [dict(i) for i in self.drive.folders["week"]]
        self.drive.folders["other"][2]["id"] = "other-image"
        self.drive.data["other-image"] = b"\xff\xd8\xffdifferent-jpeg"
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            plan_sync(self.drive, "root", self.root)

    def test_unsafe_filename_is_rejected(self):
        self.drive.folders["week"][0]["name"] = "Watch - ../../outside.md"
        with self.assertRaisesRegex(ValueError, "Unsafe filename"):
            plan_sync(self.drive, "root", self.root)

    def test_creation_window_includes_boundary_and_skips_older_and_future(self):
        now = datetime(2026, 11, 3, 18, tzinfo=timezone.utc)
        for age, expected in [(timedelta(days=7), 4),
                              (timedelta(days=7, microseconds=1), 0),
                              (timedelta(days=1), 4),
                              (timedelta(seconds=-1), 0)]:
            with self.subTest(age=age):
                self.drive.folders["root"][0]["createdTime"] = (now - age).isoformat()
                self.assertEqual(len(plan_sync(self.drive, "root", self.root, now=now)), expected)

    def test_old_parent_is_traversed_and_old_incomplete_message_is_ignored(self):
        now = datetime.now(timezone.utc)
        old = item("old", "Old incomplete week", FOLDER)
        old["createdTime"] = (now - timedelta(days=30)).isoformat()
        self.drive.folders["old"] = [item("bad-watch", "Watch - incomplete.md")]
        parent = item("year", "Old year folder", FOLDER)
        parent["createdTime"] = old["createdTime"]
        self.drive.folders["year"] = self.drive.folders["root"] + [old]
        self.drive.folders["root"] = [parent]
        self.assertEqual(len(plan_sync(self.drive, "root", self.root)), 4)

    def test_direct_weekly_source_respects_window_and_all_folders_override(self):
        self.drive.folders["root"][0]["createdTime"] = "2020-01-01T00:00:00Z"
        self.assertEqual(plan_sync(self.drive, "week", self.root), {})
        self.assertEqual(len(plan_sync(self.drive, "week", self.root, all_folders=True)), 4)

    def test_edit_does_not_make_old_folder_eligible(self):
        self.drive.folders["root"][0].update(
            createdTime="2020-01-01T00:00:00Z",
            modifiedTime=datetime.now(timezone.utc).isoformat())
        self.drive.data["watch"] += b"An edited message.\n"
        self.assertEqual(plan_sync(self.drive, "root", self.root), {})


if __name__ == "__main__":
    unittest.main()
