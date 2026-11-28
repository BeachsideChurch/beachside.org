# Editing website content

Use `/admin/` for forms, or edit the same source files in a text editor. Save
text as UTF-8, indent YAML with two spaces, and use spaces instead of tabs.

## Where content lives

| Content | Source | CMS collection |
| --- | --- | --- |
| Homepage copy, images, cards, service information | `data/home.yaml` | Homepage |
| Homepage title and search description | `content/_index.md` | Homepage |
| Visit, Groups, About, and other regular pages | `content/` | Site Pages |
| Children and student ministry pages | `content/children/`, `content/students/` | Ministry Pages |
| Messages and series | `content/messages/` | Messages by Series; Series (Part 1) |
| Discipleship guides | `content/discipleship-guide/` | Discipleship Guides |
| Live video | `content/watch-live.md` | Watch Live |
| Announcement banner | `data/announcement.yaml` | Announcement Banner |
| Custom standalone pages | `content/landing-pages/` | Landing Pages |

Images live under `static/images/`; their public URLs start with `/images/`.
Edit source files, not generated files in `public/` or `resources/_gen/`.
Keep existing filenames and folder names when changing titles. The CMS fixes
the paths of regular pages and ministry pages. Individual message URLs use
the title by default, as described below.

## Message transcripts

Use a UTF-8 **WebVTT (`.vtt`)** caption file (recommended), or a **SubRip
(`.srt`)** file. These are timed captions, not a Word document, PDF, or plain
text export. Review automatic captions before publishing.

1. Put the file in `static/transcripts/messages/`. Use a unique descriptive
   filename, such as `2026-11-22-saturated-part-2.vtt`.
2. In the corresponding message's Markdown front matter, add:

   ```yaml
   transcript: "/transcripts/messages/2026-11-22-saturated-part-2.vtt"
   ```

   The public path omits `static`. Each message references its own transcript;
   a series transcript is not inherited by other parts. For a series whose
   first message lives in `_index.md`, put the field there.
3. Alternatively, upload/select the file in **Transcript (VTT or SRT)** in
   **Messages by Series** or **Series (Part 1)** in `/admin/`.
4. Preview the message. A keyboard-accessible **Transcript** button below its
   description/notes expands the captions and a download link. No JavaScript
   is required. Timestamps are displayed; they do not seek the video.

Leave `transcript` empty or omit it for messages without captions. Missing,
empty, unsupported, or unparseable files also hide the entire transcript
control and produce a build warning when a path was supplied. Only local
files under `/transcripts/messages/` are supported; no remote fetch is needed.

A minimal `.vtt` file looks like:

```text
WEBVTT

00:00:01.000 --> 00:00:05.000
Welcome to Beachside Church.

00:00:05.000 --> 00:00:09.000
Today we are talking about hope.
```

Keep blank lines between cues. SRT uses numbered cues and comma milliseconds
(for example `00:00:01,000 --> 00:00:05,000`). Caption formatting tags are
removed; text is safely escaped in the page. Transcripts are included in site
search at a lower weight than regular content; timestamps and download labels
are excluded. Rebuild with `python scripts/build.py --gc --minify` to refresh
the search index. The Drive sync currently imports Markdown and artwork;
upload transcript files through the CMS or add them to the repository.

Run `python scripts/test_transcripts.py` to check rendering and optional-file
behavior without fetching external services.

## Message URLs

For individual messages, omit `slug` or leave `slug: ""` to use these defaults:

- With a positive integer `part_number`, use `part-N`. For example,
  `part_number: 3` inside `just-a-chill-guy` produces
  `/messages/just-a-chill-guy/part-3/`. A `series` field is not required.
- Without a part number, derive the last URL segment from `title`. For example,
  `title: "Finding Hope"` inside `habits` produces `/messages/habits/finding-hope/`.
  This fallback removes punctuation, lowercases letters, and joins words with
  hyphens: `Happy Birthday U.S.A.` becomes `happy-birthday-usa`. Explicit slugs
  retain their punctuation.

Set `slug: "weekly-hope"` to override that default and produce
`/messages/habits/weekly-hope/`. In **Messages by Series**, use the optional
**Slug override** field. New messages created with the message archetype
start with an empty slug so the default can follow later part number or title edits.

Use `python scripts/hugo.py` for builds and `python scripts/hugo.py server` for
previews, after installing `scripts/requirements-build.txt`. This wrapper copies
content to a temporary directory and computes message slugs there before running
Hugo. It never edits source Markdown, and it mirrors source changes during live
previews. Netlify uses the wrapper automatically. Plain `hugo` bypasses the
part-number calculation and uses the title fallback instead.

Series folder URLs and the `/messages/` archive keep their existing behavior.
Existing explicit slugs remain in effect, including on numbered messages.
Messages without a slug use their part number or title instead of their filename;
changing the applicable default changes their URL.
To preserve a previously shared URL, set an explicit slug matching the old
URL's last segment, or add a redirect in the CMS. An explicit `url` in front
matter still overrides the entire URL.

## Paragraphs and descriptions

The part between `---` lines at the beginning of a Markdown file is YAML
front matter. It holds metadata and, on structured pages, the section content.

Use `|-` for Markdown with paragraphs, lists, or headings. Every line in the
block must be indented farther than its field name. Blank lines separate
paragraphs. The dash means the value has no extra newline at its end.

```yaml
message_recap: |-
  Write the first paragraph here. You can wrap a long sentence onto the
  next source line without creating a new paragraph on the page.

  Start the next paragraph after a blank line.

  **Reflect:** What stood out to you?
```

Use `>-` for a long plain-text description that should remain one paragraph:

```yaml
description: >-
  A short description of the page that is easy to read in a text editor
  and appears as one line of text wherever the site uses it.
```

Aim for source lines around 100–120 characters. Keep links and inline code
intact even when they are longer. Use real line breaks rather than typing
`\n\n` into Markdown. JSON import files are an exception: JSON strings encode
line breaks as `\n`; the importer converts them to readable YAML blocks.

Quote short values containing YAML punctuation, such as `title: "Habits: Prayer"`.
Quote times (`times: "10:45"`) and strings such as `"yes"` or `"no"` that a
YAML parser could mistake for another type. Leave `true` and `false` unquoted
when they are actual switches, such as `draft: true`.

## Lists, emphasis, and links

Use normal Markdown inside text blocks:

```yaml
spiritual_practice: |-
  **Practice for this week**

  1. Find a quiet place.
  2. Read the passage slowly.
  3. Write down one next step.

  Bring a *journal* and your Bible.
  Read [Psalm 23](https://www.bible.com/bible/111/PSA.23.NIV).
```

Avoid unnecessary escapes such as `\&`, `Psalm 1\.`, and `\*journal\*`.
Use an escape only when you want a Markdown punctuation character displayed
literally. `*journal*` produces emphasis; `\*journal\*` displays asterisks.

Use a blank line for a new paragraph. For an intentional line break within
one paragraph, Markdown supports two spaces at the end of the source line;
preserve those spaces when editing. Numbered lists don't need them.

Structured YAML lists are different from Markdown lists. Each devotion is a
YAML item with named fields, and its reflection contains Markdown:

```yaml
daily_devotions:
  - day: Monday
    scripture: Psalm 23:3
    scripture_url: https://www.bible.com/bible/111/PSA.23.3.NIV
    reflection: |-
      Write the day's reflection here.

      **Reflect:** Where do you need guidance today?
  - day: Tuesday
    scripture: John 15:5
    reflection: |-
      Write the next reflection here.
```

Keep all fields of a list item aligned. Optional sections can stay empty:
use `""` for an empty text field and `[]` for an empty list. Keep
`guide_format: structured` on guides so they remain available in the CMS.

## Create and preview content

Create a guide with the prepared fields:

```sh
hugo new content discipleship-guide/my-guide.md
```

For an ordinary Markdown page, use `hugo new content my-page.md`. Both starters
use YAML and begin as drafts. Regular pages with designed sections can be
modeled on `content/visit.md`; adding a new page to the Site Pages CMS collection
also requires an entry in `static/admin/config.yml`.

The single import example is
`imports/discipleship-guide/example-discipleship-guide-import.json`. Copy it to
a new filename before customizing it. See the README's import instructions
for dependency installation and the command. Imported guides start as drafts.

Preview drafts and future-dated messages or guides:

```sh
python scripts/hugo.py server --disableFastRender --buildDrafts --buildFuture
```

Open the address printed by Hugo. Check paragraphs, lists, images, links, and
each devotion tab. Preview builds need internet access for the Church Center
events feed. Set `draft: false` when ready; future-dated entries remain excluded
from normal builds until their dates arrive.

For content tooling and schema checks:

```sh
python -m venv /tmp/beachside-guide-tests
/tmp/beachside-guide-tests/bin/pip install -r scripts/requirements.txt
/tmp/beachside-guide-tests/bin/python scripts/test_discipleship_guides.py
/tmp/beachside-guide-tests/bin/python scripts/test_cms_content.py
node scripts/test_cms_yaml.mjs
```

The Node check uses the YAML serializer already bundled with Decap; no npm
packages are needed. CMS saves may reflow source lines, but the check verifies
that paragraph values survive and guide text stays in readable multiline form.
