#!/usr/bin/env python3
"""One-off converter: Wayback Machine captures of the airprobe Trac -> Hugo content.

airprobe.org always redirected to https://svn.berlin.ccc.de/projects/airprobe/ (a Trac 1.0.4 instance).
tools/fetch.py downloaded the latest good capture of each page into a mirror directory plus a manifest.json;
this script turns the project pages (wiki, tickets, milestones, roadmap, reports) into
content/archive/**.html and copies attachments and Trac's CSS/images into static/archive/.

Usage: python3 tools/trac2hugo.py <mirror dir with manifest.json and raw/> <site root>
Needs BeautifulSoup (pip install beautifulsoup4). Re-running regenerates content/archive/ completely.
"""
import json, os, re, shutil, sys, urllib.parse
from datetime import datetime
from bs4 import BeautifulSoup, Comment

MIRROR, SITE = sys.argv[1], sys.argv[2]
ORIGIN = 'https://svn.berlin.ccc.de/projects/airprobe'
BASE = '/projects/airprobe'
WAYBACK = 'https://web.archive.org/web/2017/' + ORIGIN

manifest = json.load(open(os.path.join(MIRROR, 'manifest.json')))
entries = {m['path']: m for m in manifest}
# Every path+query the Wayback Machine has a good capture of (from the CDX listing fetch.py used).
captured = set()
for ts, orig, st, mt, ln in json.load(open(os.path.join(MIRROR, 'cdx_ccc.json')))[1:]:
    if st in ('200', '-'):
        captured.add(re.sub(r'^https?://[^/]+' + BASE, '', orig) or '/')

# Trac's own help pages that ship with every Trac install: not airprobe content, linked to the Wayback Machine.
BOILERPLATE = re.compile(r'^/wiki/(Trac\w*|Wiki(?!Start)\w*|CamelCase|InterTrac|InterWiki|PageTemplates|SandBox)$')


def is_page(path):
    """Archived Trac paths (no query string) that become pages of the static site."""
    m = entries.get(path)
    if not m or not m['file'] or not m['mime'].startswith('text/html'):
        return False
    if path.startswith('/wiki/'):
        return not BOILERPLATE.match(path)
    return path == '/roadmap' or path == '/report' or path.startswith(('/ticket/', '/milestone/', '/report/'))


def slug(s):
    return re.sub(r'[^a-z0-9.]+', '-', urllib.parse.unquote(s).lower()).strip('-')


def new_path(path):
    """Archived Trac path -> URL on the static site."""
    if path in ('', '/', '/wiki', '/wiki/', '/wiki/WikiStart'):
        return '/archive/'
    if path.startswith('/milestone/'):
        return '/archive/milestone/' + slug(path[len('/milestone/'):]) + '/'
    return '/archive' + path + '/'


def raw_file(path):
    """/raw-attachment/wiki/Page/file -> (hosted URL or None, Wayback download URL or None)."""
    m = entries.get(path)
    if m and m['file']:
        return '/archive' + path, None
    if m:
        return None, f"https://web.archive.org/web/{m['ts']}id_/{m['orig']}"
    return None, None


def map_url(href):
    """Rewrite a link/src of an archived page. Returns (url, is_wayback)."""
    if not href:
        return href, False
    for pfx in ('https://svn.berlin.ccc.de', 'http://svn.berlin.ccc.de'):
        if href.startswith(pfx + BASE):
            href = href[len(pfx):]
    if not href.startswith(BASE):
        return href, False
    rest = href[len(BASE):]
    rest, _, frag = rest.partition('#')
    frag = '#' + frag if frag else ''
    path, _, query = rest.partition('?')
    if not query and (path in ('', '/', '/wiki', '/wiki/', '/wiki/WikiStart') or is_page(path)):
        return new_path(path) + frag, False
    if path.startswith('/wiki/') and query == 'format=txt' and is_page(path):
        return '/archive/wiki-source/' + path[len('/wiki/'):] + '.txt', False
    if path.startswith(('/attachment/', '/raw-attachment/')) and not query:
        raw = '/raw-attachment/' + path.split('/', 2)[2]
        hosted, wb = raw_file(raw)
        if hosted:
            return hosted, False
        if wb:
            return wb, True
    if path.startswith('/chrome/'):
        m = entries.get(path)
        return ('/archive' + path if m and m['file'] else ''), False
    if path.startswith('/report') and is_page(path) and 'format=' not in query:
        return new_path(path) + frag, False   # sorting/paging of a report: the archived page
    if rest in captured:
        return WAYBACK + rest + frag, True
    return None, True   # never captured: shown as plain text


def timeline_date(title):
    m = re.search(r'See timeline at (.*)$', title or '')
    return m.group(1) if m else None


def short_date(s):
    try:
        return datetime.strptime(s, '%b %d, %Y, %I:%M:%S %p').strftime('%b %-d, %Y')
    except ValueError:
        return s


def clean(main, path):
    """Strip the dynamic parts of a Trac page (forms, scripts, help notes) and rewrite its links."""
    for t in main.find_all(['script', 'noscript', 'form', 'input', 'select', 'button']):
        t.decompose()
    for c in main.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    for sel in ['#warning', '#help', '.trac-print', '#attachments .buttons', '.buttons', '#trac-add-comment',
                '#propertyform', '#trac-comments-order', '.trac-nav', '#ctxtnav h2', '#ctxtnav hr', '.numrows + form']:
        for t in main.select(sel):
            t.decompose()
    # Context navigation: keep only links that still lead somewhere useful (prev/next ticket, back to roadmap).
    for li in main.select('#ctxtnav li'):
        a = li.find('a')
        if a and a.get_text(strip=True) in ('History', 'Last Change', 'Start Page', 'Index', 'Next Change',
                                            'Previous Change', 'Next Version', 'Previous Version', 'Annotate'):
            li.decompose()
    if main.select_one('#ctxtnav') and not main.select('#ctxtnav li'):
        main.select_one('#ctxtnav').decompose()
    # "7 years ago" was relative to when the crawler visited: show the absolute date instead.
    for a in main.select('a.timeline'):
        d = timeline_date(a.get('title'))
        if not d:
            a.unwrap(); continue
        span = main.new_tag('span', attrs={'class': 'trac-date', 'title': d})
        text = a.get_text()
        if text.endswith(' ago'):
            span.string = 'on ' + short_date(d) if a.find_parent(class_='trac-modifiedby') or 'Opened' in (a.parent.get_text() if a.parent else '') else short_date(d)
        elif text.endswith(('late', 'years', 'months', 'weeks', 'days', 'hours')):
            span.string = short_date(d)
        else:
            span.string = text
        a.replace_with(span)
    for strong in main.select('.milestone p.date strong, #content p.date strong'):
        if strong.get_text().strip().endswith('late'):
            strong.string = 'Was due ' + strong.get_text().replace(' late', '').strip()
    # Ticket property links pointed to live queries: keep the value as plain text.
    for a in main.select('table.properties a, .trac-status a, .trac-type a, .trac-resolution a'):
        a.unwrap()
    for a in main.select('a.missing'):
        a.name = 'span'
        a.attrs = {'class': a.get('class', [])}
    for tag, attr in (('a', 'href'), ('img', 'src'), ('link', 'href')):
        for t in main.find_all(tag):
            if not t.get(attr):
                continue
            url, wb = map_url(t[attr])
            if url is None and tag == 'a':
                t.name = 'span'
                t.attrs = {'class': ['not-archived'], 'title': 'This page was not archived'}
                continue
            if not url:
                t.decompose(); continue
            t[attr] = url
            if tag == 'a' and wb:
                t['class'] = t.get('class', []) + ['wayback']
                t['title'] = 'Not part of this archive: opens the copy in the Internet Archive Wayback Machine'
    # "Download in other formats": keep only what is hosted here (wiki plain text).
    for li in main.select('#altlinks li'):
        a = li.find('a')
        if not a or 'wayback' in a.get('class', []):
            li.decompose()
    for alt in main.select('#altlinks'):
        if not alt.select('li'):
            alt.decompose()
    for li in main.select('#ctxtnav li'):
        if li.select_one('.not-archived'):
            li.decompose()   # previous/next ticket that was never captured
    # Sortable column headers in reports linked to live queries.
    for a in main.select('table.listing thead a'):
        a.unwrap()
    return main


def yaml_str(s):
    return json.dumps(s, ensure_ascii=False)


def write_page(dest, fm, body):
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    lines = ['---'] + [f'{k}: {yaml_str(v)}' for k, v in fm.items()] + ['---', '']
    open(dest, 'w', encoding='utf-8').write('\n'.join(lines) + body.strip() + '\n')


def main():
    out = os.path.join(SITE, 'content', 'archive')
    shutil.rmtree(out, ignore_errors=True)
    for d in ('raw-attachment', 'chrome', 'wiki-source'):
        shutil.rmtree(os.path.join(SITE, 'static', 'archive', d), ignore_errors=True)
    pages = sorted(p for p in entries if is_page(p))
    if entries.get('/wiki/WikiStart', {}).get('file'):
        pages.insert(0, '/wiki/WikiStart')
    seen = set()
    for path in pages:
        if path in seen:
            continue
        seen.add(path)
        m = entries[path]
        html = open(os.path.join(MIRROR, 'raw', m['file']), 'rb').read()
        soup = BeautifulSoup(html, 'html.parser')
        title = soup.title.get_text(' ', strip=True) if soup.title else path
        title = re.sub(r'\s*–\s*airprobe$', '', title)
        css = [os.path.basename(l['href']).removesuffix('.css') for l in soup.find_all('link', rel='stylesheet')]
        main_div = clean(soup.find(id='main'), path)
        body = ''.join(str(c) for c in main_div.contents)
        url = new_path(path)
        kind = path.split('/')[1] or 'wiki'
        fm = {
            'title': 'airprobe' if path == '/wiki/WikiStart' else title,
            'url': url,
            'trac_path': path,
            'kind': kind,
            'css': [c for c in css if c != 'trac'],
            'original': m['orig'],
            'captured': datetime.strptime(m['ts'], '%Y%m%d%H%M%S').strftime('%Y-%m-%dT%H:%M:%SZ'),
            'wayback': f"https://web.archive.org/web/{m['ts']}/{m['orig']}",
        }
        if path.startswith('/ticket/'):
            fm['weight'] = int(path.split('/')[-1])
        if path == '/wiki/WikiStart':
            dest = os.path.join(out, '_index.html')
        else:
            dest = os.path.join(out, url.strip('/').removeprefix('archive/') + '.html')
        write_page(dest, fm, body)
        print('page', url)
    # Plain-text wiki sources ("Download in other formats: Plain Text").
    for path, m in entries.items():
        if path.endswith('?format=txt') and m['file'] and is_page(path.split('?')[0]):
            dest = os.path.join(SITE, 'static', 'archive', 'wiki-source', path.split('?')[0][len('/wiki/'):] + '.txt')
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy(os.path.join(MIRROR, 'raw', m['file']), dest)
    # Attachments and Trac's stylesheets/icons, at their old paths under /archive/.
    for path, m in entries.items():
        if m['file'] and '?' not in path and path.startswith(('/raw-attachment/', '/chrome/')):
            dest = os.path.join(SITE, 'static', 'archive', urllib.parse.unquote(path).lstrip('/'))
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copy(os.path.join(MIRROR, 'raw', m['file']), dest)
    # Files that were attached but are not hosted here (large captures, tarballs).
    files = [{'path': p, 'mime': m['mime'], 'wayback': f"https://web.archive.org/web/{m['ts']}id_/{m['orig']}"}
             for p, m in sorted(entries.items()) if not m['file'] and p.startswith(('/raw-attachment/', '/zip-attachment/'))]
    json.dump(files, open(os.path.join(SITE, 'tools', 'not-hosted-files.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
