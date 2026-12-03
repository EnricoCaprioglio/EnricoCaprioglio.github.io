"""Build a static website from Markdown and YAML. Run: python build.py"""
import sys
import time
import subprocess

from collections import defaultdict
from html import escape, unescape
from textwrap import shorten
from datetime import date, datetime
from pathlib import Path
import re
import shutil

import yaml
import mistune
from jinja2 import Environment, FileSystemLoader, select_autoescape
from pygments import highlight
from pygments.lexers import get_lexer_by_name, TextLexer
from pygments.formatters import HtmlFormatter
from pygments.style import Style
from pygments.token import Token, Comment, Keyword, Name, String, Number
from pygments.util import ClassNotFound

ROOT = Path(__file__).resolve().parent
OUT = ROOT / '_site'
CONTENT = ROOT / 'content'
SITE = yaml.safe_load((ROOT / 'site.yml').read_text(encoding='utf-8'))
SECTIONS = SITE['sections']
ENV = Environment(loader=FileSystemLoader(ROOT / 'templates'),
                  autoescape=select_autoescape(['html']))
FORMATTER = HtmlFormatter(cssclass='highlight', style='monokai')


class MacchiatoCode(Style):
    styles = {
        Token: '#d5b692', Comment: 'italic #c0b6a9', Keyword: '#b7bdf8',
        Name.Function: '#91d7e3', Name.Tag: '#7dc96a',
        String: '#85da79', Number: '#ffb8b0',
    }


def read_note(path):
    """Read optional YAML front matter, leaving the Markdown body untouched."""
    text = path.read_text(encoding='utf-8-sig')
    match = re.match(r'\A---[ \t]*\n(.*?)^(?:---|\.\.\.)[ \t]*(?:\n|$)', text, re.S | re.M)
    if not match:
        return {}, text
    meta = yaml.safe_load(match[1]) or {}
    if not isinstance(meta, dict):
        raise ValueError(f'{path}: front matter must be a YAML mapping')
    return meta, text[match.end():]


def slug(value):
    value = re.sub(r'[^a-zA-Z0-9]+', '-', str(value)).strip('-').lower()
    if not value:
        raise ValueError('Empty slug; use a descriptive filename or slug field')
    return value


def local_url(url, prefix):
    """@/ means the root of this website, including on GitHub project pages."""
    if url.startswith('@/'):
        return prefix + url[2:]
    return url


# Single-stroke icons in a shared 24-unit view box.
CALLOUT_ICONS = {
    'abstract': 'M5 5h14 M5 10h14 M5 15h14 M5 20h8',
    'note': 'M4 20l5-1L21 7l-4-4L5 15z M14 6l4 4',
    'todo': 'M10 4H4v16h16v-8 M8 10l4 4L21 5',
    'info': 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0z M12 11v6 M12 7v.1',
    'tip': 'M9 17c0-3-4-4-4-8a7 7 0 0 1 14 0c0 4-4 5-4 8z M10 21h4',
    'success': 'M3 12l6 6L21 6',
    'definition': 'M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5q-5-2-10 1v14',
    'theorem': 'M18 4H6l8 8-8 8h12',
    'question': 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0z M9 9a3 3 0 1 1 5 2q-2 1-2 3 M12 17v.1',
    'failure': 'M5 5l14 14 M19 5L5 19',
    'danger': 'M13 2L4 14h7l-1 8 10-13h-8z',
    'bug': 'M8 8h8v7a4 5 0 0 1-8 0z M9 8V6a3 3 0 0 1 6 0v2 M8 11L4 8 M16 11l4-3 M8 14H3 M16 14h5 M8 17l-4 3 M16 17l4 3',
    'example': 'M4 6h1 M9 6h11 M4 12h1 M9 12h11 M4 18h1 M9 18h11',
    'warning': 'M12 3L2 21h20z M12 9v5 M12 17v.1',
    'quote': 'M3 6h7v7l-5 5 2-5H3z M14 6h7v7l-5 5 2-5h-4z',
}


class Renderer(mistune.HTMLRenderer):
    def __init__(self, prefix):
        # Markdown files are trusted author content; raw HTML enables notebook iframes.
        super().__init__(escape=False)
        self.prefix = prefix

    def link(self, text, url, title=None):
        return super().link(text, local_url(url, self.prefix), title)

    def image(self, text, url, title=None):
        return super().image(text, local_url(url, self.prefix), title)

    def callout(self, text, kind, title):
        path = CALLOUT_ICONS.get(kind, CALLOUT_ICONS['note'])
        icon = (f'<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" '
                f'fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
                f'stroke-linejoin="round"><path d="{path}"/></svg>')
        return (f'<aside class="callout callout-{kind}">'
                f'<p class="callout-title">{icon}{escape(title)}</p>\n{text}</aside>\n')

    def block_code(self, code, info=None):
        language = (info or '').split(maxsplit=1)[0] if info else 'text'
        try:
            lexer = get_lexer_by_name(language)
        except ClassNotFound:
            lexer = TextLexer()
        if isinstance(lexer, TextLexer):
            return f'<div class="highlight plain-code"><pre>{escape(code)}</pre></div>\n'
        return highlight(code, lexer, FORMATTER)


def parse_wikilink(inline, match, state):
    target, _, alias = match.group(0)[2:-2].partition('|')
    if state.in_link or state.in_image:
        state.append_token({'type': 'text', 'raw': match.group(0)})
    else:
        state.append_token({'type': 'wikilink', 'raw': target.strip(),
                            'attrs': {'alias': alias.strip()}})
    return match.end()


def wikilinks(md):
    md.inline.register('wikilink', r'\[\[[^\[\]\n|]+(?:\|[^\[\]\n]+)?\]\]',
                       parse_wikilink, before='link')


class NoteRenderer(Renderer):
    def __init__(self, entry, lookup):
        super().__init__('../../')
        self.entry = entry
        self.lookup = lookup
        self.mentions = []

    def wikilink(self, target, alias):
        matches = self.lookup.get(target.casefold(), [])
        if len(matches) != 1:
            problem = 'ambiguous' if matches else 'missing'
            print(f"{self.entry['source']}: {problem} wikilink [[{target}]]", file=sys.stderr)
            return escape(alias or target)
        note = matches[0]
        anchor = f"mention-{len(self.mentions) + 1}"
        self.mentions.append((note, anchor))
        self.entry['preview_targets'][note['preview_id']] = note
        label = escape(alias or str(note['title']))
        return (f'<a id="{anchor}" data-preview="{note["preview_id"]}" '
                f'href="{self.prefix}{note["route"]}">{label}</a>')

    def render_token(self, token, state):
        start = len(self.mentions)
        html = super().render_token(token, state)
        if token['type'] in ('paragraph', 'block_text', 'heading', 'table_cell'):
            plain = ' '.join(unescape(re.sub(r'<[^>]*>', '', html)).split())
            excerpt = shorten(plain, width=320, placeholder='…')
            if token['type'] == 'paragraph' and not self.entry['excerpt']:
                self.entry['excerpt'] = excerpt
            seen = set()
            for note, anchor in self.mentions[start:]:
                if note['route'] not in seen:
                    note['backlinks'].append(dict(title=self.entry['title'], excerpt=excerpt,
                                                  href=self.entry['route'] + '#' + anchor))
                    seen.add(note['route'])
        return html


def prepare_notes(groups):
    lookup = defaultdict(list)
    entries = [entry for group in groups.values() for entry in group]
    for entry in entries:
        section, name, _ = entry['route'].split('/')
        keys = {str(entry['title']).casefold(), entry['source'].stem.casefold(), name}
        for key in keys | {f'{section}/{key}' for key in keys}:
            lookup[key].append(entry)
        entry.update(backlinks=[], preview_targets={}, excerpt='',
                     preview_id=f'preview-{section}/{name}')
    for entry in entries:
        entry['html'] = markdown(entry['body'], NoteRenderer(entry, lookup), [wikilinks])


def recognize_callouts(md, state):
    def visit(tokens):
        for token in tokens:
            children = token.get('children', [])
            if token['type'] == 'block_quote' and children and children[0]['type'] == 'paragraph':
                first, _, body = children[0]['text'].partition('\n')
                marker = re.fullmatch(r'\[!([a-zA-Z][a-zA-Z0-9_-]*)\](?:[ \t]+(.*))?', first.strip())
                if marker:
                    kind = marker[1].lower()
                    token.update(type='callout', attrs={'kind': kind, 'title': marker[2] or kind.capitalize()})
                    if body.strip():
                        children[0]['text'] = body
                    else:
                        children.pop(0)
            visit(children)

    visit(state.tokens)


def markdown(text, renderer, extra_plugins=()):
    render = mistune.create_markdown(renderer=renderer,
                                     plugins=['math', 'table', 'footnotes', 'strikethrough',
                                              *extra_plugins])
    render.before_render_hooks.append(recognize_callouts)
    return render(text)


def read_date(value):
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    # Accept ISO dates and timestamps.
    if value is None:
        return ''
    try:
        return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:
        raise ValueError(f'Invalid date {value!r}; use YYYY-MM-DD') from None


def load_notes():
    groups = {key: [] for key in SECTIONS}
    paths = set()
    for path in sorted(CONTENT.rglob('*')):
        if path.suffix.lower() not in ('.md', '.markdown'):
            continue
        meta, body = read_note(path)
        if meta.get('draft') is True or meta.get('published') is False:
            continue
        relative = path.relative_to(CONTENT)
        section = meta.get('section') or (relative.parts[0] if len(relative.parts) > 1 else None)
        if section not in SECTIONS:
            raise ValueError(f'{relative}: unknown section {section!r}')
        # Accept date-prefixed filenames.
        stem = re.sub(r'^\d{4}-\d{2}-\d{2}-', '', path.stem)
        filename_date = path.stem[:10] if stem != path.stem else None
        name = slug(meta.get('slug') or stem)
        route = f'{section}/{name}/index.html'
        if route in paths:
            raise ValueError(f'Duplicate page: {route} ({relative})')
        paths.add(route)
        tags = meta.get('tags') or []
        if isinstance(tags, str):
            tags = [tags]
        if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
            raise ValueError(f'{relative}: tags must be a string or a list of strings')
        tags = sorted({t.strip().lstrip('#').strip().casefold() for t in tags} - {''})
        authors = meta.get('authors') or ''
        if isinstance(authors, list):
            authors = ', '.join(str(a) for a in authors)
        entry = dict(meta, title=meta.get('title') or stem.replace('-', ' '),
                     section=section, date=read_date(meta.get('date') or filename_date),
                     description=meta.get('description') or meta.get('summary') or '',
                     tags=tags, authors=authors, route=route, source=relative, body=body,
                     links=meta.get('links') or {})
        if not isinstance(entry['links'], dict):
            raise ValueError(f'{relative}: links must be a label: URL mapping')
        if entry.get('preview') and not isinstance(entry['preview'], str):
            raise ValueError(f'{relative}: preview must be an image URL or @/ path')
        groups[section].append(entry)
    for entries in groups.values():
        entries.sort(key=lambda e: (e['date'] or str(e.get('year') or ''), str(e['year']) if e.get('year') else '', str(e['title']).casefold()), reverse=True)
    return groups


def tag_route(tag):
    # Ordinary hyphenated tags stay readable; encode other tags without collisions.
    key = tag if re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', tag) else '~' + tag.encode('utf-8').hex()
    return f'tags/{key}/index.html'


def collect_tags(groups):
    tags = {}
    for entries in groups.values():
        for entry in entries:
            for tag in entry['tags']:
                tags.setdefault(tag, []).append(entry)
    return dict(sorted(tags.items()))


def write_page(route, template, **context):
    target = OUT / route
    target.parent.mkdir(parents=True, exist_ok=True)
    prefix = '../' * (len(Path(route).parts) - 1)
    output = ENV.get_template(template).render(site=SITE, sections=SECTIONS,
                 root=prefix, url=lambda u: local_url(u, prefix),
                 tag_url=lambda t: prefix + tag_route(t), **context)
    target.write_text(output, encoding='utf-8')


def main():
    for key in SECTIONS:
        if slug(key) != key or key in ('assets', 'index', 'tags'):
            raise ValueError(f'Invalid or reserved section key: {key}')
    groups = load_notes()
    prepare_notes(groups)
    tags = collect_tags(groups)
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / 'assets', OUT / 'assets')
    styles = [FORMATTER.get_style_defs('.highlight')]
    for theme, style in [('macchiato', MacchiatoCode), ('linen', 'gruvbox-light')]:
        formatter = HtmlFormatter(style=style)
        selector = f'[data-theme="{theme}"] .highlight'
        styles.extend(formatter.get_token_style_defs(selector))
    (OUT / 'assets' / 'highlight.css').write_text('\n'.join(styles), encoding='utf-8')
    (OUT / '.nojekyll').touch()
    listed_groups = groups.copy()
    if 'tutorials' in groups:
        listed_groups['tutorials'] = [entry for entry in groups['tutorials']
                                      if entry['source'].parent == Path('tutorials')]
    write_page('index.html', 'home.html', title=SITE['name'], active='', groups=listed_groups, tags=tags,
               body=markdown((ROOT / 'home.md').read_text(encoding='utf-8'), Renderer('')),
               photo=(OUT / 'assets' / 'img' / 'prof_pic.jpg').is_file())
    for key, entries in groups.items():
        write_page(f'{key}/index.html', 'section.html', title=SECTIONS[key]['title'],
                   active=key, entries=listed_groups[key])
        for entry in entries:
            write_page(entry['route'], 'article.html', title=entry['title'], active=key,
                       entry=entry, body=entry['html'])
    write_page('tags/index.html', 'tags.html', title='Tags', active='tags', tags=tags)
    for tag, entries in tags.items():
        entries.sort(key=lambda e: (e['date'] or str(e.get('year') or ''), str(e['title']).casefold()), reverse=True)
        write_page(tag_route(tag), 'tag.html', title=f'#{tag}', active='tags', tag=tag, entries=entries)
    print(f'Built {sum(map(len, groups.values()))} entries in {len(groups)} sections → {OUT}')

def snapshot():
    """Record the current state of all website source files."""
    files = [
        ROOT / 'home.md',
        ROOT / 'site.yml',
        ROOT / 'build.py'
    ]

    for folder in ('content', 'templates', 'assets'):
        files.extend((ROOT / folder).rglob('*'))

    state = {}

    for path in files:
        try:
            if path.is_file():
                info = path.stat()
                state[path] = (info.st_mtime_ns, info.st_size)
        except FileNotFoundError:
            continue

    return state


def watch():
    """Rebuild automatically when a source file changes."""
    command = [sys.executable, str(ROOT / 'build.py')]
    previous = snapshot()

    print('Watching website files. Press Ctrl+C to stop.',
          flush=True)

    subprocess.run(command, check=False)

    try:
        while True:
            time.sleep(1)
            current = snapshot()

            if current != previous:
                previous = current
                print('Change detected. Rebuilding...',
                      flush=True)

                subprocess.run(command, check=False)

    except KeyboardInterrupt:
        print('Watch mode stopped.')

if __name__ == '__main__':
    if '--watch' in sys.argv:
        watch()
    else:
        main()
