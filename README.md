# airprobe.org

A tribute to **airprobe**, the open-source GSM air-interface analysis tool, and its creator Piotr Krysik.
Static site built with [Hugo](https://gohugo.io) and hosted on Cloudflare (static assets, no server code).

- `/` — landing page split in two: *capturing and demodulating GSM today* (left, to be written) and
  *the archived airprobe content* (right).
- `/archive/` — the old airprobe project site, restored from the Internet Archive, with an
  "Archived airprobe.org content" banner on every page.

airprobe.org itself never hosted pages: it redirected to the project's **Trac** at
`https://svn.berlin.ccc.de/projects/airprobe/`. The archive is the latest good Wayback Machine capture
(2015–2017) of each page of that Trac: the project wiki, tickets, milestones, roadmap and ticket reports,
plus the images attached to wiki pages. Trac's own built-in help pages (TracGuide, WikiFormatting, …),
the timeline, search, page history and pages that were never captured are not copied: links to them
are grey, marked ↗, and open the Wayback Machine.

## Changing things

| What | Where |
|---|---|
| Landing page (texts, the two halves) | `layouts/home.html`, `static/css/home.css` |
| Left half's link (shows "Coming soon" while empty) | `today_url` under `[params]` in `hugo.toml` |
| The banner on archived pages | `layouts/_partials/archive-banner.html`, `static/css/archive.css` |
| Trac page frame (header, menu, footer) | `layouts/_partials/trac-page.html` |
| Archived pages (Trac's HTML, links rewritten) | `content/archive/**.html` (`_index.html` = the wiki start page) |
| Attachments, Trac CSS/icons, wiki sources | `static/archive/raw-attachment/`, `static/archive/chrome/`, `static/archive/wiki-source/` |
| Old Trac URLs (`/wiki/…`, `/ticket/…`, `/projects/airprobe/…`) → archive | `static/_redirects` |
| Attached files that are not hosted (yet) | `tools/not-hosted-files.json` |

Preview locally: `hugo server`, then open http://localhost:1313.

## Cloudflare settings (connected to this GitHub repo)

Workers (static assets), as for the other migrated sites:

- Build command: `hugo`
- Deploy command: `npx wrangler deploy` · Non-production branch deploy command: `npx wrangler versions upload`
- Build variable: `HUGO_VERSION` = `0.169.0`

Or Cloudflare Pages: framework preset *Hugo*, build command `hugo`, output directory `public`,
same `HUGO_VERSION` variable (`wrangler.jsonc` is then not used; `_redirects` works on both).

Either way a single file may be at most 25 MiB, which matters if the large attachments are added.

## Migration tools (one-off, kept for reference)

1. `tools/fetch.py <workdir> <workdir>/raw` — reads the Wayback CDX listing (`<workdir>/cdx_ccc.json`, from
   `https://web.archive.org/cdx/search/cdx?url=svn.berlin.ccc.de/projects/airprobe*&output=json&fl=timestamp,original,statuscode,mimetype,length`),
   downloads the newest status-200 capture of every page/attachment and writes `manifest.json`.
2. `tools/trac2hugo.py <workdir> .` — converts them into `content/archive/` and `static/archive/`
   (needs `beautifulsoup4`). It regenerates those folders completely.
