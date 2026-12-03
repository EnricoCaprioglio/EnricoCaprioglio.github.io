# Lucciole — minimal academic website

Plain HTML templates, one stylesheet, Markdown/YAML and a small Python build script.
No Jekyll, Node, database or migration tooling.
The four content folders are empty so you can add your own material.

## Preview locally

```sh
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
python build.py
python -m http.server 8000 --directory _site
```

After doing this the first time, then simply use:
`python build.py --watch`
and in another terminal run
`python -m http.server 8000 --bind 127.0.0.1 --directory _site`

Open http://localhost:8000.
`_site/` is generated; don't edit it.
You can also open `_site/index.html` directly; navigation uses relative paths.
MathJax uses a CDN (internet required for formula rendering); syntax highlighting happens at build time.

## Add content

Copy Markdown files into `content/publications`, `content/projects`, `content/tutorials` or `content/notes`.
The folder determines the section unless you specify `section:` explicitly.
`title` defaults to the filename; `date`, `description` (or `summary`), `tags`, `year`, `authors`, `venue`, `links`, `slug` and `preview` are optional.
Extra YAML fields are ignored by default.
`draft: true` or `published: false` excludes an entry entirely, including from tag counts.
All other Markdown files under `content/` are public, so do not copy private notes there.

### Publication example

Save as `content/publications/my-paper.md`:

```yaml
---
title: My paper
authors:
  - Enrico Caprioglio
  - Coauthor Name
year: 2026
venue: Journal Name, volume, pages
preview: '@/assets/img/my-paper.gif'
preview_alt: Animation of the model dynamics
tags: [complex-systems, julia, networks]
links:
  Paper: https://example.org/
  Code: https://example.org/
  Notebook: '@/assets/notebooks/my-notebook.html'
---
```

Add any Markdown text below the front matter for the article page.
Authors can also be one string.
`venue` accepts free text (journal, volume, issue, pages, preprint details).
Put figures in `assets/img/`, and set `preview` to an image path (`.gif`, `.png`, `.jpg`, `.webp`, `.svg` etc.) or an external URL.
Quote `@/` paths in YAML. `preview_alt` is optional descriptive alternative text.
The preview uses the original file (GIFs animate), without cropping; the image and title link to the article.
Leave `preview` out for a text-only entry.
The publications index uses a two-column layout, which stacks on narrow screens.
Set `layout: previews` on any other section in `site.yml` to use the same layout there.

### Tags

```yaml
tags:
  - Complex-Systems
  - julia
  - information-theory
```

Tags are collected from all published Markdown entries in `content/` at build time.
They are case-insensitive, whitespace-trimmed, with an optional leading `#` stripped; use quoted strings if including `#` in YAML.
Duplicate tags within a note count once.
Hyphens and hierarchical tags such as `networks/dynamics` are preserved.
A YAML list is recommended; a scalar string is treated as one tag, not split on spaces or commas.
Body-text hashtags are not scanned.
A tag count is the number of distinct published pages carrying the tag.
Clicking a tag opens a generated static page listing matching entries from every section.
The homepage and Tags page include a small JavaScript search field that filters the alphabetical tag list by partial name.
It is not a full-text or multiple-tag search; tag links still work when JavaScript is disabled.

### Math, code, figures and notebooks

Use `$x^2$` for inline math and `$$` on separate lines for display math.
Use fenced code blocks with language names, e.g. `julia` or `python`.

Place media and exported notebook files in `assets/`.
Use the root shorthand `@/` in Markdown links and images:

```
![A figure](@/assets/img/figure.png)
![Model animation](@/assets/img/model.gif)
[Open Pluto notebook](@/assets/notebooks/my-notebook.html)
[Download Jupyter notebook](@/assets/notebooks/my-notebook.ipynb)
```

Export Jupyter with `jupyter nbconvert --to html notebook.ipynb`.
Static hosting does not run Julia or Python; use a separate service for notebooks requiring a live backend.
For raw HTML embeds use actual relative URLs, e.g. `<iframe src="../../assets/notebooks/my-notebook.html" title="My notebook" loading="lazy"></iframe>`.
The `@/` shorthand applies to Markdown links/images and YAML links/previews.
Raw HTML is enabled for trusted author content.
Obsidian `[[wikilinks]]` and `![[embeds]]` are not converted automatically.

### Add another section

Append to `sections` in `site.yml`:

```yaml
  teaching:
    title: Teaching
    description: Lectures and course material.
```

Create `content/teaching/`, add Markdown and rebuild.
Navigation, homepage and index are generated automatically.
Section keys `assets`, `index` and `tags` are reserved.
Homepage shows up to three entries per section (newest first); section pages show all entries.

## Customize

- `site.yml`: site details, sections, order and layout options.
- `home.md`: homepage introduction (review before publishing).
- `assets/style.css`: colors, fonts, spacing and responsive rules.
- `templates/`: page layouts; `entry.html` is shared across section and tag lists.
- `assets/tags.js`: optional tag-list search.
- `build.py`: generator.

Add a portrait at `assets/img/prof_pic.jpg` to display it on the homepage.
The included name, research introduction, external links and source repository link are retained from version 1; edit them if needed.

## Publish to GitHub Pages

1. Preview locally. Check all links and notebook files. Do not upload `_site/` or private notes.
2. Commit the source to your chosen repository (include `.github/workflows/pages.yml`). If replacing an existing site, back it up first and remove the old deployment workflows.
3. In repository Settings → Pages → Build and deployment, select GitHub Actions. Push to `main` or `master`, or trigger the workflow manually.
4. The workflow builds and publishes `_site/` only. If using a different repository, change the source link in `templates/base.html`.

Relative URLs work under both a GitHub project subpath and a root domain.
Rebuild whenever you change Markdown or assets.
No live repository has been changed.

### Wikilinks

In a content page, write `[[Synergistic Motifs in Gaussian Systems]]` or
`[[synergistic-motifs|the paper]]`.
Titles, filename stems and slugs match case-insensitively.
Qualify a shared name with its section, for example `[[publications/synergistic-motifs]]`.
Missing or ambiguous targets produce a build warning and display as plain text.
Published targets automatically list the referring passages under **Referenced by**.
