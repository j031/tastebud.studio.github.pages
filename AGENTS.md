# AGENTS.md

Instructions for AI agents working in this repository. Read this before writing,
editing, or reviewing a post.

## What this repo is

The Jekyll source for <https://www.tastebud.studio> — Joel Taylor's food & flavor
adventures blog. Theme is Minimal Mistakes 4.27.3, loaded as a `remote_theme`.
GitHub Actions builds `docs/` and deploys to GitHub Pages on every push to `main`.

## Layout

| Path | What it is |
|---|---|
| `docs/` | Jekyll site source. This is the site root, not the repo root. |
| `docs/_posts/` | Published posts, `YYYY-MM-DD-slug.md` |
| `docs/_drafts/` | Unpublished drafts, `slug.md` (no date prefix) |
| `docs/_pages/` | Standalone pages |
| `docs/assets/img/` | All post images, flat, no subdirectories |
| `docs/_config.yml` | Jekyll config: theme, author, permalinks, post defaults |
| `.agent-config.yml` | Site settings for agents: paths, categories, tags, timezone |
| `.agent/` | Git submodule: shared skills and workflows |
| `scripts/check-post.py` | Post validator: front matter, links, spell, editorial |
| `scripts/wordlist.txt` | Project spell-check wordlist for brands and food terms |
| `scripts/serve.sh` | Serve or build the site in Docker |

## Commands

```bash
# Validate every post and draft (the check that runs in CI)
python3 scripts/check-post.py

# Fail on warnings too
python3 scripts/check-post.py --strict

# Validate one file
python3 scripts/check-post.py docs/_posts/2026-09-06-publican-quality-meats.md

# Show which config and categories will be used
python3 scripts/check-post.py --show-config

# Skip the spell check (editorial checks still run)
python3 scripts/check-post.py --no-spell
```

The validator also runs a spell check and editorial checks on the body:

- **Spell check** uses `/usr/share/dict/words` plus `scripts/wordlist.txt` plus the
  vocabulary of the other published posts. Add brand names, place names, and food
  terms to `scripts/wordlist.txt` rather than accepting a warning. A post is never
  checked against its own vocabulary, so it cannot mask its own typos.
- **Editorial checks** flag repeated words (`the the`), double spaces, space before
  punctuation, and trailing whitespace.

Both report warnings, not errors, so they do not fail the build. Run with
`--strict` to make them fail.

## Precedence

`.agent/` is a submodule shared with other sites
(`taylor-consulting/github-pages-agent-workspace-shared`). Its skills describe the
generic case and drift from this site. **Where `.agent/` disagrees with this file,
this file wins.** Known drift, already corrected here:

- The skill points teasers at `/assets/img/teasers/`. That directory does not
  exist. Teasers live flat in `/assets/img/`.
- The skill lists `Book Review`, `Leadership`, `Agile`, `Tools` as categories.
  Those are not site categories. Use `blog.categories` from `.agent-config.yml`.

## Resolving site config

`.agent/` is shared across several blogs, so no skill in it may hardcode one site's
settings. Values come from the config of the blog being written, resolved in this
order, stopping at the first hit:

1. `.agent-config.yml` at the parent repo root (this repo).
2. `.agent-config.yml` inside the site source directory (`docs/`).
3. Derived from the categories already used by existing posts, most frequent first.
4. Nothing found — ask, do not invent.

Never use `.agent/templates/.agent-config.yml` for a real post; it is a placeholder
containing `"list of categories"`.

To see the resolved values:

```bash
python3 scripts/check-post.py --show-config
```

That prints the source, posts dir, drafts dir, and categories, and the normal
validation run echoes `categories from: <source>` so the choice is auditable.

## Post conventions

### Filename

`docs/_posts/YYYY-MM-DD-lowercase-hyphenated-slug.md`. The date prefix must match
the front matter `date`. Drafts go in `docs/_drafts/slug.md` with no date prefix
and a `date:` in front matter.

### Front matter

```yaml
---
title: "Your Post Title Here"
date: "YYYY-MM-DD"
last_modified_at: "YYYY-MM-DD"
categories:
  - "Food & Flavor"
tags:
  - lowercase
  - hyphenated
excerpt: "One or two plain-text sentences for listings and social previews."
header:
  teaser: /assets/img/your-image.jpg
toc: true
toc_label: "Contents"
toc_icon: "list"
---
```

Rules:

- **title** — title case, double quoted.
- **date** / **last_modified_at** — quoted `YYYY-MM-DD`, America/Chicago. Equal on
  first publish; bump `last_modified_at` on a real revision.
- **categories** — 1–2 values, and only from `blog.categories` in
  `.agent-config.yml` (resolved per the section above): `Food & Flavor`, `Travel`,
  `Recipes`, `Product Management`, `Technology`.
- **tags** — 2–6, lowercase, hyphenated, one per line. Never a space-separated
  string on one line (that is the legacy archive style).
- **excerpt** — required, plain text, no markdown, 1–2 sentences.
- **header.teaser** — optional. Path must be `/assets/img/<file>` and the file must
  exist. Omit the whole `header:` block when there is no image.
- **toc** — `true` for anything over ~300 words.
- Do not repeat `layout`, `author_profile`, `read_time`, `comments`, `share`,
  `related`, or `show_date`; `_config.yml` sets them for all posts.

### Images

- Files live flat in `docs/assets/img/`, named `<subject>-<detail>-<when>.<ext>`,
  e.g. `purslane-deviled-eggs.jpg`, `guiness-chicago-nitro-ritual-wake-sept-2026.jpg`.
- Reference with an absolute site path: `![Alt text](/assets/img/file.jpg)`.
- Center an image with kramdown's inline attribute list:
  `![Alt text](/assets/img/file.jpg){: .align-center}`. The theme's
  `.align-center` rule is `display: block; margin-inline: auto;`. Use
  `{: .align-left}` or `{: .align-right}` to float instead.
- Place one image right after the intro paragraph, then one per section where it
  helps. Alt text describes the food, not "image of".
- The same file can serve as both `header.teaser` and an inline image.
- Agents cannot source or generate photos. If no image exists, omit the teaser and
  inline images rather than inventing a path.

### Body and voice

Write in Joel's voice — this is the part to preserve, not paraphrase into
marketing copy:

- First person. `I` for opinions, `we` for outings with taste buddies.
- Conversational and plain. Short declarative sentences, contractions, no hype
  adjectives, no "nestled in the heart of".
- Opinionated but humble: state the take, then hedge honestly
  ("In my opinion these are the best bagels in Milwaukee").
- Concrete over abstract: name the salami, the cheese age, the texture, the price.
- Light humor and genuine surprise are welcome ("I was surprised to see the
  butchers and kitchen").
- Practical detail readers can use: hours, what to order, what to skip, bring a
  cooler next time.
- Link businesses inline on first mention.

Formatting:

- Never use H1 (`#`). The title is the H1; start at `##`.
- `##` for sections with short plain titles ("The Charcuterie Board",
  "Behind the Scenes"), `###` only when a section genuinely splits.
- `**bold**` for key terms, `> blockquote` for quotes and callouts.
- Bullet lists for tips, numbered lists for sequences.
- End with a short personal close: `## Final Thoughts` or `## My Takeaway`.
- Structure by post type: reviews go intro → what we had → the room/people →
  final thoughts; how-tos go problem → steps → example → gotchas.

## Preview

```bash
scripts/serve.sh              # livereload + drafts on http://localhost:4000
scripts/serve.sh --no-drafts  # published posts only
scripts/serve.sh --build      # one-off build into docs/_site, no server
```

`scripts/serve.sh` runs the site in the same image as `.devcontainer/devcontainer.json`
(`mcr.microsoft.com/devcontainers/jekyll:latest`), bind-mounting `docs/` at
`/srv/jekyll`. It needs Docker Desktop running and finds the CLI at
`~/.docker/bin` or inside the app bundle if `docker` is not on `PATH`. It installs
Bundler `4.0.8` to match `BUNDLED WITH` in `docs/Gemfile.lock` before `bundle install`.

Without Docker, the native path is `bundle exec jekyll serve --livereload --drafts`
from `docs/`, which does **not** work on a stock macOS Ruby: the system Ruby is
2.6.10 with Bundler 1.17.2, and `docs/Gemfile` pins Jekyll `~> 4.3.2`, which needs
Ruby >= 2.7. Install a Ruby >= 3.2 (mise, rbenv, or Homebrew) first.

`--livereload` over a Docker bind mount is unreliable on macOS. If the browser stops
refreshing, reload manually or use `--build` and serve `docs/_site` another way.

Do not claim a page was previewed when it was only validated by
`scripts/check-post.py`.

## Gotchas

- The site root is `docs/`. Jekyll paths in front matter are relative to `docs/`,
  so `/assets/img/x.jpg` means `docs/assets/img/x.jpg`.
- `.obsidian/` is present, so posts may arrive with Obsidian syntax. Callouts like
  `> [!Note📓]` render as a plain blockquote in Jekyll — convert them to a normal
  blockquote or bold lead-in.
- Some posts set `permalink:` to override the URL. Leave it alone unless asked.
- Posts dated before 2026-08-27 are the legacy archive: no `categories`, no
  `last_modified_at`, space-separated tags. `check-post.py` warns instead of
  failing on them. Do not mass-rewrite the archive unless asked.
- CI checks out with `submodules: false`, so nothing in `.agent/` affects the
  build.
