# Google Drive to GitHub content sync

The **Sync Google Drive content** GitHub Action reads Drive and commits directly
to this repository's default branch. Downloads and Git operations run on a
GitHub-hosted runner; your computer does not need to be running. This is a
one-way sync: Drive content replaces matching destination files. It never
deletes repository files or changes Drive.

## One-time setup

1. In a Google Cloud project, enable the Google Drive API. Create a dedicated
   service account and a JSON key for it. Store the full JSON in the repository's
   **Settings > Secrets and variables > Actions > Secrets**, named
   `GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON`. Do not commit the key or paste it into chat.
2. Share the source Drive folder with the service account's email as **Viewer**.
   Sharing the parent gives access to its weekly subfolders. If Workspace policy
   blocks sharing with service accounts, ask your Workspace administrator to allow
   this dedicated account. No domain-wide delegation is required.
3. Add an Actions **secret** named `GOOGLE_DRIVE_FOLDER_ID` using the ID after
   `/folders/` in the source Drive URL (exclude `?` and any following parameters).
   Keep the actual ID out of committed files. Subfolders are scanned recursively;
   shortcuts are ignored. A manual run's `folder_id` input overrides this secret;
   manual inputs are not secrets, so use the configured secret when privacy matters.
   The sync fails if neither the secret nor a manual folder ID is provided.
   By default, only message folders created within the last seven days are synced.
4. Put the workflow and scripts on the default branch. In **Actions > Sync Google
   Drive content > Run workflow**, leave **dry_run** enabled. Inspect the run log
   for the destination paths. An optional `folder_id` input limits that run to one
   weekly folder, which is useful for initial testing.
5. Run again with **dry_run** unchecked to commit the files. The workflow needs
   permission to write repository contents. Branch protection must permit this
   bot's commits; if the default branch requires pull requests, adapt this workflow
   to a review branch before enabling it. It does not bypass branch protection.
6. Syncs run only when dispatched, either from GitHub Actions or the Google Sheet
   integration. There is no hourly schedule; `DRIVE_SYNC_ENABLED` is no longer used.

## Weekly folder format

Folder selection uses Google Drive's actual `createdTime`, not the date in the
folder name, message date, or last edit time. The window is the last 168 hours
at the start of each run, including its lower boundary. Older parent folders
are still traversed to discover recent message folders inside them. The same
filter applies when selecting a single weekly folder with `folder_id`.

Edits sync while the containing message folder is inside that window. **Edits
to older folders will no longer sync automatically.** To import older messages
or apply an older correction, manually run the Action with **all_folders**
enabled, optionally specifying just that week's `folder_id`. For the script,
the equivalent override is `--all-folders`. No eligible message folders is a
successful run with no changes.

Manual runs without `folder_id` require each message folder
to contain exactly one Watch Markdown file and one Guide Markdown file. Artwork
is optional and is synced when present:

| Drive file | GitHub destination |
| --- | --- |
| `Watch - 2026-11-01 Just a Chill Guy P2.md` | `content/messages/2026-11-just-a-chill-guy/Watch - 2026-11-01 Just a Chill Guy P2.md` (new series) |
| `Guide - 2026-11-01 Just a Chill Guy P2.md` | `content/discipleship-guide/Guide - 2026-11-01 Just a Chill Guy P2.md` |
| `chillguy.jpg` | `content/messages/2026-11-just-a-chill-guy/chillguy.jpg` (same series folder as the Watch) |

Artwork can be `.jpg`, `.jpeg`, or `.png` (case-insensitive). Include at most one
image per weekly folder, regardless of format. The file signature must match its
extension; renaming a JPEG to `.png` does not convert it.

Upload shared series artwork with Part 1, then reference that same filename in
later Watch files without uploading it again. A folder without artwork leaves
existing repository images untouched; the referenced image must already be in
the repository or be included in another folder in the same sync.

Artwork is stored alongside the series `_index.md`, never uploaded to `static`.
For example, Dwell's Watch and index can use `image: "Dwell FINAL.png"`.
The message templates resolve that filename against the series resources and
pass its published URL (for example, `/messages/dwell/Dwell%20FINAL.png`) to
Netlify Image CDN. Existing `/images/messages/...` references prefer a matching
file in the series folder, falling back to the static URL when none exists.
Explicit published paths such as `/messages/dwell/Dwell%20FINAL.png` also work.
Existing static images are not moved or deleted by this change.

When a manual run supplies `folder_id`, the workflow sets `EXPLICIT_FOLDER=true`
and passes `--explicit-folder` to the Python script. This reads only that folder,
without descending into subfolders, and syncs whichever of the three file types
are present. Missing types are allowed; duplicate files of a type are rejected.
Each present file is still validated. Watch/Guide date, series, and Guide URL
checks apply when both Markdown files are present; the image reference check
applies when both the Watch and image are present. Missing files leave existing
repository content untouched. The seven-day filter still applies unless
`all_folders` is enabled. The Google Sheet integration supplies a folder ID and
enables `all_folders`, so it also supports partial uploads of older folders.

An image with a Watch uses the Watch's series. With only a Guide, it uses that
Guide's existing series folder (or one created by a Watch in the same batch).
For an image-only upload, the filename must identify exactly one existing series,
based on its image references or artwork files. If it is unknown or shared by
multiple series, include a Watch or Guide to identify the destination. A new
series needs a Watch to create its folder and index before Guide-only artwork
can be routed there. Unresolvable artwork aborts the sync before any writes.

The Markdown files must be uploaded `.md` files with Hugo YAML front matter,
as in the existing repository. Google Docs named with `.md` are rejected.
Transcripts, text files, and other unrelated files are ignored.

The Watch and Guide must have `title`, `date`, and `series`; their dates and
series must match. The Watch must reference the image's exact filename as
`image: chillguy.jpg` (or `image: chillguy.png`). Legacy `/images/messages/...`
references and published series image paths are also accepted when the filename
matches the uploaded artwork. Give the Guide an explicit slug, for
example `slug: chillguy-pt2`, and set the Watch's
`guide_url: /discipleship-guide/chillguy-pt2/`. Other fields and Markdown bodies
are copied byte for byte, including publication status (`draft`). Review Drive
content before syncing published files.

The Watch's `series` selects an existing series directory, ignoring differences
in case and punctuation. For a new series, the sync creates a `yyyy-mm-series-name`
directory (for example, `2026-12-dwell`) and a basic `_index.md` using the earliest
imported Watch's metadata. The prefix uses that Watch's message date, not the
Drive folder creation date or the sync date. Multiple weekly folders with the
same `series` go into that same series directory. The folder name stays fixed
on subsequent syncs, including older backfills and parts
in later months. Existing series folders are reused without renaming. New folder
indexes include a series-only `slug`, so the date prefix stays out of public URLs:
`2026-12-dwell` uses `/messages/dwell/` and `/messages/dwell/part-1/`.
Message permalinks use `:sectionslugs` to honor the series index's slug.
The new index's `date` is the earliest imported message date; its `lastmod` is the
latest message date. For existing indexes, only `lastmod` is updated, preserving
other fields, comments, and body content. Dates from existing message files also
count, and syncing an older week never moves `lastmod` backward. This is the
latest message date, not the time the sync ran. Keep Drive filenames stable:
renaming a file creates a new
destination, and the old one must be removed separately. An existing page with
a different filename is not automatically matched by title or slug.

Repeated image names are useful for shared series artwork. Within a series they
must have identical bytes across all weekly folders included in a run; conflicting
files abort the batch. Different series may use the same image filename with
different contents. Use unique filenames if artwork differs between weeks of
one series. Updating a series image replaces it everywhere that resource is used.

## Failure behavior and deployment

All selected folders are downloaded and validated before any files are written.
An incomplete weekly upload in normal mode, conflicting destination, missing front matter,
incorrect link, or failed Drive request fails the whole run without a sync commit.
Finish uploading both Markdown files and any new artwork before a full sync,
or specify `folder_id` for a partial sync. In normal mode, folders with neither a Watch nor a Guide are
ignored; explicit-folder mode also accepts image-only folders. Unchanged files produce no commit. Concurrent
sync runs are serialized; if someone pushes after checkout, Git rejects the push
and the next run can retry against the newer branch. No force push is used.

The action uses GitHub's built-in `GITHUB_TOKEN`. Pushes made with that token do
not trigger other GitHub Actions push workflows. If deployment later moves to a
GitHub Actions push workflow, explicitly dispatch that deployment after syncing
or use an appropriately scoped GitHub App token. Verify your existing Netlify
Git integration deploys the first sync commit.

Offline routing tests run in the Action before Drive access. To run them in a
development environment with Python and PyYAML:

```sh
python scripts/test_sync_drive_content.py
```

API references: [Drive file listing](https://developers.google.com/workspace/drive/api/reference/rest/v3/files/list),
[Drive downloads](https://developers.google.com/workspace/drive/api/guides/manage-downloads),
[service account authentication](https://google-auth.readthedocs.io/en/latest/reference/google.oauth2.service_account.html),
and [workflow trigger behavior](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/trigger-a-workflow).
