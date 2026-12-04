"""Download the newest good Wayback capture of each airprobe Trac page/attachment (see README)."""
import json, re, sys, os, time, urllib.request, urllib.parse, hashlib
SCR = sys.argv[1]; OUT = sys.argv[2]
d = json.load(open(os.path.join(SCR, 'cdx_ccc.json')))[1:]
PFX = 'svn.berlin.ccc.de/projects/airprobe'
best = {}
for ts, orig, st, mt, ln in d:
    u = re.sub(r'^https?://', '', orig).replace(':80/', '/').replace(':443/', '/')
    p = u[len(PFX):] or '/'
    if st != '200': continue
    if p not in best or ts > best[p][0]: best[p] = (ts, orig, mt)
want = []
for p, (ts, orig, mt) in best.items():
    path = p.split('?')[0]
    q = p[len(path):]
    keep = False
    if q == '' and (path in ('/', '/about', '/roadmap', '/report', '/wiki') or path.startswith(('/wiki/', '/ticket/', '/milestone/', '/report/'))): keep = True
    if path.startswith(('/raw-attachment/', '/zip-attachment/', '/chrome/', '/pygments/')) or path.startswith('/attachment/'): keep = q == ''
    if p.endswith('?format=txt') and path.startswith('/wiki/'): keep = True
    if keep: want.append((p, ts, orig, mt))
BOILERPLATE = re.compile(r'^/wiki/(Trac\w*|Wiki(?!Start)\w*|CamelCase|InterTrac|InterWiki|PageTemplates|SandBox)$')
big = ('.cfile', '.tar.bz2', 'encrypted_data', 'gsmdecode', 'zip-attachment')
manifest = []
for p, ts, orig, mt in sorted(want):
    fn = hashlib.sha1(p.encode()).hexdigest()[:16]
    dest = os.path.join(OUT, fn)
    # Large attachments are left in the Wayback Machine; Trac's built-in help pages are not airprobe content.
    skip = (p.startswith('/raw-attachment/') and any(b in p for b in big) or p.startswith('/zip-attachment/')
            or bool(BOILERPLATE.match(p.split('?')[0])))
    manifest.append({'path': p, 'ts': ts, 'orig': orig, 'mime': mt, 'file': None if skip else fn})
    if skip or os.path.exists(dest): continue
    url = f'https://web.archive.org/web/{ts}id_/{orig}'
    for attempt in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'archive-mirror/1.0'}), timeout=60) as r:
                data = r.read()
            open(dest, 'wb').write(data); print('ok', len(data), p, flush=True); break
        except Exception as e:
            print('retry', attempt, p, e, flush=True); time.sleep(10 * (attempt + 1))
    time.sleep(1.5)
json.dump(manifest, open(os.path.join(SCR, 'manifest.json'), 'w'), indent=1)
print('done', len(manifest))
