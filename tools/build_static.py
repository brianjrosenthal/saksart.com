#!/usr/bin/env python3
"""One-off converter: PmWiki-rendered saksart.com -> static site in www/.

Usage: tools/build_static.py CRAWL_DIR
  CRAWL_DIR holds the rendered HTML of each public page, saved as Group.Page.html
  (it is filled by crawling https://www.saksart.com if it is empty).
Images, PDFs and CSS are copied byte-for-byte from pmwiki/.
"""
import os, re, shutil, sys, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'pmwiki')
OUT = os.path.join(ROOT, 'www')
BASE = 'https://www.saksart.com'
NEW_SITE = 'https://www.judyrosenthal.com'
DROP_PAGES = {'About/Contact', 'Flash/Flash', 'Main/HomePage'}
DOCTYPE = ('<!DOCTYPE html PUBLIC "-//W3C//DTD XHTML 1.0 Transitional//EN"\n'
           '    "http://www.w3.org/TR/xhtml1/DTD/xhtml1-transitional.dtd">\n')


def crawl(d):
    os.makedirs(d, exist_ok=True)
    skip = re.compile(r'^/(PmWiki|SiteAdmin|Site|pub|uploads|images)/|\?|RecentChanges')
    seen, queue = set(), ['/Main/HomePage']
    while queue:
        p = queue.pop(0)
        if p in seen:
            continue
        seen.add(p)
        req = urllib.request.Request(BASE + urllib.parse.quote(p), headers={'User-Agent': 'Mozilla/5.0'})
        body = urllib.request.urlopen(req, timeout=30).read()
        open(os.path.join(d, p.strip('/').replace('/', '.') + '.html'), 'wb').write(body)
        for h in re.findall(r'''href=['"]([^'"#]+)''', body.decode('utf-8', 'replace')):
            h = h.replace(BASE, '').rstrip('/')
            if h.startswith('/') and not skip.search(h) and not re.search(r'\.\w{2,4}$', h) and h not in seen:
                queue.append(h)
        time.sleep(0.2)


assets = set()      # site-relative paths (unquoted) that pages reference
problems = []


def rewrite(html, rel, page):
    """Make every saksart.com URL relative; drop links to removed features."""
    # attachments PmWiki could not find ("create/upload" links) and its delta marker
    html = re.sub(r"<a rel='nofollow' class='createlink(?:text)?'[^>]*>.*?</a>", '', html, flags=re.S)
    # contact page is gone
    html = re.sub(r"\s*\*\s*<a class='wikilink' href='[^']*/About/Contact'>Contact</a>", '', html)

    def fix(m):
        attr, q, url = m.group(1), m.group(2), m.group(3)
        u = url.replace(BASE, '').replace('http://www.saksart.com', '')
        if u.startswith(('http:', 'https:', 'mailto:', 'javascript:', '#')):
            return m.group(0)
        if not u.startswith('/'):
            return m.group(0)
        path = u.strip('/')
        if path in ('', 'Main/HomePage', 'Flash/Flash'):
            new = rel or './'
        elif re.match(r'(uploads|images)/', path):
            assets.add(urllib.parse.unquote(path))
            new = rel + path
        elif re.fullmatch(r'\w+/\w+', path):
            if path in DROP_PAGES or path not in PAGES:
                problems.append(f'{page}: link to missing page {path}')
            new = rel + path + '/'
        else:
            problems.append(f'{page}: unhandled url {url}')
            return m.group(0)
        return f'{attr}={q}{new}{q}'

    html = re.sub(r'''\b(href|src)=(['"])([^'"]*)\2''', fix, html)
    # image rollovers on the home page: this.src='/images/x.gif', preload list
    def js(m):
        assets.add(m.group(2))
        return m.group(1) + rel + m.group(2) + m.group(1)
    return re.sub(r"(')/(images/[\w./-]+)'", js, html)


def between(s, a, b, start=0):
    i = s.index(a, start)
    return s[i:s.index(b, i)]


SUB_HEAD = '''<html>
<head>
  <title>{title}</title>
  <meta http-equiv="Content-Type" content="text/html; charset=utf-8" />
  <meta http-equiv="Content-Language" content="en-us" />
  <meta name="author" content="Saks Art" />
  <meta name="Copyright" content="Copyright (c) 2001-2007 Saks Art" />
  <meta name="description" content="Art by Judith-Ann Saks" />
  <meta name="keywords" content="Judith-Ann Saks, Judy Rosenthal, Fine art, Houston art" />
  <link rel="stylesheet" href="{rel}css/pmwiki.css" type="text/css" />
  <link rel="stylesheet" href="{rel}css/saksart.css" type="text/css" />
  <link rel="stylesheet" href="{rel}css/wiki.css" type="text/css" />
</head>
'''

SUB_BODY = '''<body>
<center>
<div id="main">
    <div id="topright">
		<a class='wikilink' href='/'>Home</a> * <a class='{bio}' href='/About/Biography'>Biography</a>
	</div>
    <div style="margin: 0px 0px 0px 12px;">
        <a href="/"><img src="/images/logos/SubpageLogo264x157.jpg" width="264" height="157" alt="Saks Art" border="0"></a>
    </div>
{menu}

<div id="content" style="margin: 20px;">
	<div id="wikibody">
{text}
	</div>
</div>
<br clear="all">
<div id="copyright">
	<hr>
<p>The rights to all artwork on this web site are owned exclusively by Judith-Ann Saks &copy;, all rights reserved.
For more of her work, please visit <a href="https://www.judyrosenthal.com">www.judyrosenthal.com</a>.
</p><hr>
</div>
</div> <!-- main div -->
</center>
</body>
</html>
'''


PORT_MAG_URL = 'http://www.portarchive.com/1971/09-September%20Page%201%20to%2020.pdf'
PORT_MAG_COPY = 'uploads/About/PortOfHoustonMagazine-1971-09.pdf'   # downloaded 2026-12-11; not in pmwiki/
BIO_ARTICLES = [
    ('June 25, 2009 - "Saks Wins First Place in American Heritage Contest"',
     'https://jhvonline.com/saks-wins-first-prize-in-american-heritage-contest-p7034-152.htm'),
    ('July 26, 2007 - "Local Artist Wins National First Prize"',
     'https://jhvonline.com/local-artist-wins-national-first-prize-for-painting-p2815-96.htm'),
]


BIO_AWARDS = [
    ('NSDAR: "A Patchwork of Our Past", 2009', BIO_ARTICLES[0][1]),
    ('NSDAR: "Jamestowne: A New Day-A Heritage Remembered", 2007', BIO_ARTICLES[1][1]),
]


def subpage(name, s):
    rel = '../../'
    title = re.search(r'<title>(.*?)</title>', s).group(1).strip()
    menu = between(s, '<div id="menu">', '<!--/PageHeaderFmt-->').rstrip()
    text = between(s, "<div id='wikitext'>", '<br clear="all">')
    text = text[:text.rindex('</div>', 0, text.rindex('</div>'))].rstrip()   # drop wikibody/content closers
    # PayPal: remove the price/"add to cart" table and any stray forms
    text = re.sub(r"<table width='260' >(?:(?!</table>).)*paypal.*?</table>\s*", '', text, flags=re.S)
    # dead jhvonline.com link on the Heritage gallery -> the two current article URLs
    text = re.sub(r"""<h2> <a class='urllink' href='http://www\.jhvonline\.com/default\.asp[^']*' rel='nofollow'>These paintings recently won the National DAR Heritage Contest</a></h2>""",
                  lambda m: """<h2>These paintings recently won the National DAR Heritage Contest</h2>
<p>Read about the awards in the Jewish Herald-Voice:\n<br /><a class='urllink' href='https://jhvonline.com/local-artist-wins-national-first-prize-for-painting-p2815-96.htm'>Local artist wins national first prize for painting</a>
<br /><a class='urllink' href='https://jhvonline.com/saks-wins-first-prize-in-american-heritage-contest-p7034-152.htm'>Saks wins first prize in American Heritage contest</a>
</p>
<div class='vspace'></div>""", text)
    # Jamestowne page: link the newspaper article about its award
    text = text.replace('<p>This painting has won a National First Prize for Acrylics.\n</p>',
                        "<p>This painting has won a National First Prize for Acrylics.\n<a class='urllink' href='https://jhvonline.com/local-artist-wins-national-first-prize-for-painting-p2815-96.htm'>Read about the award in the Jewish Herald-Voice</a>.\n</p>")
    if 'paypal' in text.lower() or '<form' in text.lower():
        problems.append(f'{name}: paypal/form left over')
    bio = 'selflink' if name == 'About/Biography' else 'wikilink'
    body = SUB_BODY.format(bio=bio, menu=menu, text=text)
    page = DOCTYPE + SUB_HEAD.format(title=title, rel=rel) + rewrite(body, rel, name)
    if name == 'About/Biography':       # add the online versions of the two Jewish Herald-Voice articles
        for headline, url in BIO_ARTICLES:
            page = page.replace(headline + '</a>', f"{headline}</a> (<a class='urllink' href='{url}'>online article</a>)")
        for award, url in BIO_AWARDS:   # and link the same articles from the awards they report
            page = page.replace(award + '\n', f"{award} (<a class='urllink' href='{url}'>Jewish Herald-Voice article</a>)\n")
        # local copy of the 1971 Port of Houston Magazine issue, in case portarchive.com goes away
        page = page.replace(PORT_MAG_URL + '</a>', PORT_MAG_URL + "</a> (Archive: <a class='urllink' "
                            f"href='{rel}{PORT_MAG_COPY}'>link</a>)")
    return page


def homepage(s):
    head = between(s, '<script language=Javascript>\n    var old_onload', '</head>')
    body = between(s, '<body', '</center>') + '</center>\n</body>\n</html>\n'
    # the intro script runs before the page content is parsed, so its overlay covers the page from the start
    body = re.sub(r'(<body[^>]*>)', r'\1\n<script src="intro/timeline.js"></script>\n<script src="intro/intro.js"></script>',
                  body, count=1)
    old = between(body, "<div id='wikitext'>", '</td>')
    new = ("<div id='wikitext'>\n<p class='vspace'>Click on a picture above to enter this site.\n"
           "<a href='#intro' onclick='SaksIntro.play(); return false;'>Click here to see the introduction</a>\n"
           f"<br />For more recent work, visit <a class='urllink' href='{NEW_SITE}'>www.judyrosenthal.com</a>.\n"
           "</p>\n</div>\n")
    body = body.replace(old, new)
    # contact row with the artist's email is gone; the judyrosenthal.com link above replaces it
    body = re.sub(r'\t<tr>\n\t\t<td width=20><img src="/images/tp.gif" width=10 height=1></td>\n'
                  r'\t\t<td class=CopyrightText>For written permission.*?</tr>\n', '', body, flags=re.S)
    out = f'''<html>
<head>
  <title>Saks Art | Art by Judith-Ann Saks</title>
  <meta http-equiv="Content-Type" content="text/html; charset=utf-8" />
  <meta http-equiv="Content-Language" content="en-us" />
  <meta name="author" content="Saks Art" />
  <meta name="Copyright" content="Copyright (c) 2001-2007 Judith Ann Saks" />
  <meta name="description" content="Art by Judith-Ann Saks" />
  <meta name="keywords" content="Judith-Ann Saks, Judy Rosenthal, Fine art, Houston art" />
  <link rel="stylesheet" href="css/home.css" type="text/css" />
  <link rel="stylesheet" href="css/wiki.css" type="text/css" />
<style type="text/css">
div#main {{
	width: 700px;
	text-align: left;
	position: relative;
}}
</style>
{head}</head>
{body}'''
    return DOCTYPE + rewrite(out, '', 'Main/HomePage')


def redirect(rel):
    return (f'<!DOCTYPE html>\n<html><head><meta charset="utf-8"><title>Saks Art</title>\n'
            f'<link rel="canonical" href="{rel}"><meta http-equiv="refresh" content="0; url={rel}">\n'
            f'</head><body><a href="{rel}">Saks Art</a></body></html>\n')


def write(path, text):
    p = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(text)


def exact_exists(root, relpath):
    """Case-sensitive existence check (macOS filesystems are not)."""
    d = root
    for part in relpath.split('/'):
        if not os.path.isdir(d) or part not in os.listdir(d):
            return False
        d = os.path.join(d, part)
    return os.path.isfile(d)


# styles PmWiki injected into every page (<!--HTMLHeader-->) plus the skin template's inline block
WIKI_CSS = '''div#wikibody p { font-size: 14px; }
table.category_pieces { width: 660px; }
table.category_pieces td { text-align: center; vertical-align: middle; width: 180px; }
div#wikibody li a { text-decoration: none; }
div#wikibody li a.selflink { font-style: italic; }

ul, ol, pre, dl, p { margin-top:0px; margin-bottom:0px; }
.vspace { margin-top:1.33em; }
.indent { margin-left:40px; }
.outdent { margin-left:40px; text-indent:-40px; }
img { border:0px; }
.frame { border:1px solid #cccccc; padding:4px; background-color:#f9f9f9; }
.lfloat { float:left; margin-right:0.5em; }
.rfloat { float:right; margin-left:0.5em; }
'''

if __name__ == '__main__':
    cdir = sys.argv[1]
    if not os.path.isdir(cdir) or not any(f.endswith('.html') for f in os.listdir(cdir)):
        crawl(cdir)
    raw = {f[:-5].replace('.', '/', 1): open(os.path.join(cdir, f), encoding='utf-8', errors='replace').read()
           for f in sorted(os.listdir(cdir)) if f.endswith('.html')}
    PAGES = set(raw) - DROP_PAGES
    with open(os.path.join(OUT, PORT_MAG_COPY), 'rb') as f:        # the only www/ file with no source elsewhere
        port_mag = f.read()
    for entry in (os.listdir(OUT) if os.path.isdir(OUT) else []):   # keep www/intro (see extract_flash_intro.py)
        if entry != 'intro':
            e = os.path.join(OUT, entry)
            shutil.rmtree(e) if os.path.isdir(e) else os.remove(e)
    write('index.html', homepage(raw['Main/HomePage']))
    write('Main/HomePage/index.html', redirect('../../'))
    write('Flash/Flash/index.html', redirect('../../#intro'))
    for name in sorted(PAGES):
        write(name + '/index.html', subpage(name, raw[name]))
    write('.nojekyll', '')
    os.makedirs(os.path.dirname(os.path.join(OUT, PORT_MAG_COPY)), exist_ok=True)
    with open(os.path.join(OUT, PORT_MAG_COPY), 'wb') as f:
        f.write(port_mag)
    write('css/wiki.css', WIKI_CSS)
    for src, dst in [('saksart/pmwiki.css', 'pmwiki.css'), ('saksart/saksart.css', 'saksart.css'),
                     ('saksart_home/pmwiki.css', 'home.css')]:
        shutil.copyfile(os.path.join(SRC, 'pub/skins', src), os.path.join(OUT, 'css', dst))
    for a in sorted(assets):
        src = a
        if not exact_exists(SRC, a):
            # PmWiki served some attachments whose name differs only in case; static hosts will not
            d, base = os.path.split(a)
            alt = [f for f in os.listdir(os.path.join(SRC, d)) if f.lower() == base.lower()]
            if len(alt) != 1:
                problems.append(f'asset missing in pmwiki/: {a}')
                continue
            src = d + '/' + alt[0]
        os.makedirs(os.path.dirname(os.path.join(OUT, a)), exist_ok=True)
        shutil.copyfile(os.path.join(SRC, src), os.path.join(OUT, a))
    print(f'{len(PAGES) + 1} pages, {len(assets)} assets')
    print('\n'.join(problems) or 'no problems')
