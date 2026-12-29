#!/usr/bin/env python3
"""Bouwt de DVSA-website naar de map dist/.

Alleen standaard Python, geen extra pakketten nodig. Cloudflare Pages draait dit
script bij elke wijziging (build command: python3 build.py, output: dist).

Inhoud aanpassen doe je in content/:
  content/site.json          adres, mailadressen, kantinetijden, contributie
  content/melding.json       de gele melding bovenaan de homepage
  content/sponsors.json      alle sponsors met logo, website en groep
  content/nieuws/*.md        nieuwsberichten (zie _VOORBEELD.md.txt)
  content/paginas/*.md       de pagina's onder Club (gedragscode, geschiedenis, ...)
"""
import datetime as dt
import html
import json
import os
import re
import shutil

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(ROOT, 'dist')
CONTENT = os.path.join(ROOT, 'content')
VANDAAG = dt.date.today()
NIEUWS_MAANDEN = 4

SITE = json.load(open(os.path.join(CONTENT, 'site.json'), encoding='utf-8'))
SPONSORDATA = json.load(open(os.path.join(CONTENT, 'sponsors.json'), encoding='utf-8'))
MELDING = json.load(open(os.path.join(CONTENT, 'melding.json'), encoding='utf-8'))
SITE['melding'] = MELDING
SPONSORS = SPONSORDATA['sponsors']
MAANDEN = ['januari', 'februari', 'maart', 'april', 'mei', 'juni', 'juli', 'augustus', 'september', 'oktober', 'november', 'december']


def e(s):
    return html.escape(str(s), quote=True)


# ---------------------------------------------------------------- markdown
def inline(t):
    t = e(t)
    t = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', t)
    t = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', t)
    return t


def markdown(tekst):
    uit = []
    for blok in re.split(r'\n\s*\n', tekst.strip()):
        regels = [r for r in blok.strip().split('\n') if r.strip()]
        if not regels:
            continue
        # foto in de tekst: ![bijschrift](/img/...)
        fotos = [re.fullmatch(r'!\[([^\]]*)\]\(([^)\s]+)\)', r.strip()) for r in regels]
        if len(fotos) > 2 and all(fotos):
            # drie of meer foto's onder elkaar: fotocarrousel
            pijl = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="%s"/></svg>'
            uit.append('<div class="fotoshow tekst-show" data-show><div class="fotoshow-baan">%s</div>'
                       '<button class="car-knop vorige" aria-label="Vorige foto">%s</button><button class="car-knop volgende" aria-label="Volgende foto">%s</button>'
                       '<span class="show-teller" aria-live="polite">1 / %d</span></div>' % (
                ''.join('<img src="%s" alt="%s"%s%s>' % (e(f.group(2)), e(f.group(1)), ' class="actief"' if i == 0 else '', '' if i == 0 else ' loading="lazy"') for i, f in enumerate(fotos)),
                pijl % 'M15 5l-7 7 7 7', pijl % 'M9 5l7 7-7 7', len(fotos)))
            continue
        if len(fotos) > 1 and all(fotos):
            uit.append('<div class="tekst-fotos">%s</div>' % ''.join('<figure class="tekst-foto"><img src="%s" alt="%s" loading="lazy"></figure>' % (e(f.group(2)), e(f.group(1))) for f in fotos))
            continue
        # knop: [[Tekst op de knop]](https://...)
        mk = re.fullmatch(r'\[\[([^\]]+)\]\]\(([^)\s]+)\)', blok.strip())
        if mk:
            extern = mk.group(2).startswith('http')
            uit.append('<p class="tekst-knop"><a class="btn btn-geel btn-groot" href="%s"%s>%s</a></p>' % (
                e(mk.group(2)), ' target="_blank" rel="noopener"' if extern else '', e(mk.group(1))))
            continue
        mf = re.fullmatch(r'!\[([^\]]*)\]\(([^)\s]+)\)', blok.strip())
        if mf:
            onder = '<figcaption>%s</figcaption>' % e(mf.group(1)) if mf.group(1) else ''
            uit.append('<figure class="tekst-foto"><img src="%s" alt="%s" loading="lazy">%s</figure>' % (e(mf.group(2)), e(mf.group(1)), onder))
            continue
        if regels[0].startswith('## '):
            uit.append('<h2>%s</h2>' % inline(regels[0][3:]))
            regels = regels[1:]
            if not regels:
                continue
        if all(re.match(r'\d+\.\s', r) for r in regels):
            uit.append('<ol>%s</ol>' % ''.join('<li>%s</li>' % inline(re.sub(r'^\d+\.\s', '', r)) for r in regels))
        elif all(r.startswith('- ') for r in regels):
            uit.append('<ul>%s</ul>' % ''.join('<li>%s</li>' % inline(r[2:]) for r in regels))
        else:
            uit.append('<p>%s</p>' % '<br>'.join(inline(r) for r in regels))
    return '\n'.join(uit)


def yaml_waarde(w):
    """Eén YAML-waarde zoals een beheerscherm die wegschrijft: 'tekst', "tekst", true/false of gewone tekst."""
    w = w.strip()
    if len(w) >= 2 and w[0] == w[-1] == "'":
        return w[1:-1].replace("''", "'")
    if len(w) >= 2 and w[0] == w[-1] == '"':
        return w[1:-1].replace('\\"', '"').replace('\\n', '\n').replace('\\\\', '\\')
    return w


def lees_frontmatter(blok):
    """Eenvoudige YAML-lezer voor het kopje bovenaan een .md-bestand (ook >- en | blokken)."""
    meta, regels, i = {}, blok.split('\n'), 0
    while i < len(regels):
        regel = regels[i]
        i += 1
        if not regel.strip() or regel.startswith(' ') or ':' not in regel:
            continue
        k, w = regel.split(':', 1)
        w = w.strip()
        if w[:1] in ('>', '|'):
            delen = []
            while i < len(regels) and (regels[i].startswith(' ') or not regels[i].strip()):
                delen.append(regels[i].strip())
                i += 1
            meta[k.strip()] = ' '.join(d for d in delen if d) if w[0] == '>' else '\n'.join(delen).strip()
        else:
            # waarde die doorloopt op ingesprongen regels (lange tekst)
            while i < len(regels) and regels[i].startswith('  ') and regels[i].strip():
                w += ' ' + regels[i].strip()
                i += 1
            meta[k.strip()] = yaml_waarde(w)
    return meta


def lees_md(pad):
    tekst = open(pad, encoding='utf-8').read().replace('\r\n', '\n')
    meta = {}
    m = re.match(r'---\n(.*?)\n---\n?(.*)', tekst, re.S)
    if m:
        meta = lees_frontmatter(m.group(1))
        tekst = m.group(2)
    meta['concept'] = str(meta.get('concept', '')).lower() == 'true'
    meta['body'] = tekst
    return meta


def datum_nl(d):
    return '%d %s %d' % (d.day, MAANDEN[d.month - 1], d.year)


def slugify(s):
    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')


# ---------------------------------------------------------------- inhoud
def laad_nieuws():
    items = []
    map_ = os.path.join(CONTENT, 'nieuws')
    grens = VANDAAG - dt.timedelta(days=NIEUWS_MAANDEN * 31)
    for f in sorted(os.listdir(map_), reverse=True):
        if not f.endswith('.md') or f.startswith('_'):
            continue
        m = lees_md(os.path.join(map_, f))
        d = dt.date.fromisoformat(str(m['datum'])[:10])
        if d < grens:
            continue
        m['date'] = d
        m['slug'] = re.sub(r'^\d{4}-\d{2}-\d{2}-', '', f[:-3])
        m['url'] = '/nieuws/%s/' % m['slug']
        items.append(m)
    items.sort(key=lambda x: x['date'], reverse=True)
    return items


def laad_paginas():
    res = []
    map_ = os.path.join(CONTENT, 'paginas')
    for f in sorted(os.listdir(map_)):
        if f.endswith('.md'):
            m = lees_md(os.path.join(map_, f))
            m['slug'] = f[:-3]
            m['url'] = '/club/%s/' % m['slug']
            m['volgorde'] = int(m.get('volgorde', 9))
            res.append(m)
    return res


def laad_vacatures():
    res = []
    map_ = os.path.join(CONTENT, 'vacatures')
    if os.path.isdir(map_):
        for f in sorted(os.listdir(map_)):
            if f.endswith('.md'):
                m = lees_md(os.path.join(map_, f))
                if str(m.get('open', 'true')).lower() == 'false':
                    continue
                m['slug'] = f[:-3]
                m['url'] = '/vrijwilligers/vacatures/%s/' % m['slug']
                res.append(m)
    return res


NIEUWS = laad_nieuws()
PAGINAS = laad_paginas()
VACATURES = laad_vacatures()


# ---------------------------------------------------------------- layout
NAV = [('Nieuws', '/nieuws/'), ('Wedstrijden', '/wedstrijden/'), ('Teams', '/teams/'), ('DC DVSA', '/dc-dvsa/'),
       ('Club', '/club/'), ('Sponsoren', '/sponsoren/'), ('Contact', '/contact/')]


def sponsor_tegel(s, cls='', extra=''):
    licht = s['achtergrond'].lower() in ('#ffffff', '#fff')
    inner = '<img src="%s" alt="%s" loading="lazy">' % (e(s['logo']), e(s['naam']))
    stijl = 'background:%s' % s['achtergrond']
    c = (cls + (' licht' if licht else '')).strip()
    if s['website']:
        return '<a class="%s" href="%s" target="_blank" rel="noopener" title="%s" style="%s"%s>%s</a>' % (c, e(s['website']), e(s['naam']), stijl, extra, inner)
    return '<div class="%s" title="%s" style="%s"%s>%s</div>' % (c, e(s['naam']), stijl, extra, inner)


def melding_actief():
    m = SITE['melding']
    tot = str(m.get('tot') or '')
    return bool(m.get('aan')) and not (tot and tot < dt.date.today().isoformat())


def layout(titel, inhoud, actief=None, beschrijving='', melding=False, scripts=('site',), afbeelding='/img/header-team.jpg'):
    nav = ''.join('<a href="%s"%s>%s</a>' % (u, ' aria-current="page"' if n == actief else '', n) for n, u in NAV)
    nav += '<a class="knop-lid" href="/lid-worden/"%s>Lid worden</a>' % (' aria-current="page"' if actief == 'Lid worden' else '')
    mel = ''
    if melding and melding_actief():
        m = SITE['melding']
        kop = '<strong>%s</strong> ' % e(m['kop']) if m.get('kop') else ''
        mel = '<div class="melding"><div class="wrap"><span>%s%s</span><a class="knop" href="%s">%s</a></div></div>' % (kop, e(m.get('tekst', '')), e(m['link']), e(m['knop']))
    boot = next((s for s in SPONSORS if s['naam'] == 'Bootsystems'), None)
    clubp = [p for p in PAGINAS if p['slug'] in ('organisatie', 'gedragscode', 'vertrouwenscontactpersoon')]
    voet = '''<footer class="voet"><div class="wrap">
<div class="voet-raster">
<div><div class="logo"><img src="/img/dvsa-logo.png" alt=""></div>{sportpark}<br>{adres}<br>{pc}</div>
<div><b>Contact</b><a href="mailto:{email}">{email}</a><a href="/contact/">Route en contact</a></div>
<div><b>Club</b><a href="/club/organisatie/">Organisatie</a><a href="/club/gedragscode/">Veilig sporten</a><a href="/vrijwilligers/">Vrijwilligers</a><a href="/club/club-van-100/">Club van 100</a><a href="/club/privacyverklaring/">Privacy</a></div>
<div><b>Volg ons</b><a href="{fb}">Facebook</a><a href="{ig}">Instagram</a><a href="{wa}">WhatsApp-kanaal</a></div>
</div>
<div class="voet-onder"><span style="opacity:.75">© DVSA · opgericht 1945 · Programma, uitslagen en standen via Sportlink</span>
<a class="host" href="https://www.bootsystems.nl/"><span style="opacity:.85">Website gehost door</span><span class="wit"><img src="{bootlogo}" alt="Bootsystems"></span></a></div>
</div></footer>'''.format(sportpark=e(SITE['sportpark']), adres=e(SITE['adres']), pc=e(SITE['postcode_plaats']), email=e(SITE['email']),
                           fb=e(SITE['facebook']), ig=e(SITE['instagram']), wa=e(SITE['whatsapp']), bootlogo=e(boot['logo'] if boot else ''))
    js = ''.join('<script src="/js/%s.js" defer></script>' % s for s in scripts)
    return '''<!doctype html>
<html lang="nl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titel}</title>
<meta name="description" content="{besch}">
<meta property="og:title" content="{titel}">
<meta property="og:description" content="{besch}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="DVSA Amerongen">
<meta property="og:image" content="{ogimg}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/img/dvsa-logo.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Barlow:wght@400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/css/site.css">
</head>
<body{vuurwerk}>
<a class="sr" href="#inhoud">Naar de inhoud</a>
{mel}
<header class="kop"><div class="wrap">
<a class="merk" href="/"><span class="logo"><img src="/img/dvsa-logo.png" alt="DVSA logo"></span><span><b>DVSA</b><small>Door Vriendschap Sterk Amerongen</small></span></a>
<button class="menuknop" aria-label="Menu" aria-expanded="false" aria-controls="hoofdmenu"><svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button>
<nav class="nav" id="hoofdmenu" aria-label="Hoofdmenu">{nav}</nav>
</div></header>
<main id="inhoud">
{inhoud}
</main>
{voet}
{js}
</body>
</html>
'''.format(vuurwerk=(' data-vuurwerk-tot="%s"' % e(SITE['melding'].get('tot') or '')) if (melding_actief() and SITE['melding'].get('vuurwerk')) else '', ogimg=e(afbeelding if afbeelding.startswith('http') else 'https://www.dvsa.nl' + afbeelding), titel=e(titel), besch=e(beschrijving or 'Voetbalvereniging DVSA (Door Vriendschap Sterk Amerongen) op Sportpark De Burgwal in Amerongen.'),
           mel=mel, nav=nav, inhoud=inhoud, voet=voet, js=js)


def hero(titel, tekst, extra='', donker=False, terug=('/', '← Terug naar home')):
    return '''<section class="hero{d}"><div class="wrap"><div><a class="terug" href="{tu}">{tt}</a><h1>{t}</h1><p>{p}</p></div>{x}</div></section>'''.format(
        d=' donker' if donker else '', tu=terug[0], tt=terug[1], t=titel, p=tekst, x=extra)


# Mailadressen verbergen voor spambots: in de HTML staat nergens een leesbaar adres.
# Een link wordt href="#" met het adres gecodeerd in data-m; zichtbare tekst wordt
# "naam (at) dvsa.nl". site.js zet het echte adres terug zodra de pagina geladen is.
MAIL_RE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')


def mail_code(adres):
    import base64
    return base64.b64encode(adres[::-1].encode()).decode()


def mail_tekst(adres):
    naam, dom = adres.split('@', 1)
    return '%s (at) %s' % (naam, dom)


def verberg_mail(html):
    def in_tag(tag):
        def href(m):
            adres, q = m.group(1), m.group(2) or ''
            return 'href="#" data-m="%s"%s' % (mail_code(adres), (' data-q="%s"' % q[1:]) if q else '')
        tag = re.sub(r'href="mailto:([^"?]+)(\?[^"]*)?"', href, tag)
        return MAIL_RE.sub(lambda m: mail_tekst(m.group(0)), tag)
    def in_tekst(t):
        return MAIL_RE.sub(lambda m: '<span data-m="%s">%s</span>' % (mail_code(m.group(0)), mail_tekst(m.group(0))), t)
    uit = []
    for deel in re.split(r'(<script\b.*?</script>|<style\b.*?</style>)', html, flags=re.S):
        if deel.startswith('<script') or deel.startswith('<style'):
            uit.append(deel)
            continue
        for stuk in re.split(r'(<[^>]+>)', deel):
            uit.append(in_tag(stuk) if stuk.startswith('<') else in_tekst(stuk))
    return ''.join(uit)


def schrijf(pad, inhoud):
    vol = os.path.join(DIST, pad.strip('/'), 'index.html') if not pad.endswith('.html') else os.path.join(DIST, pad.strip('/'))
    os.makedirs(os.path.dirname(vol), exist_ok=True)
    open(vol, 'w', encoding='utf-8').write(verberg_mail(inhoud))


def kantine_kaart():
    rijen = ''.join('<div class="kantine-rij"><span>%s</span><span class="%s" style="font-weight:600">%s</span></div>' % (d, 'dicht' if t == 'Gesloten' else '', t) for d, t in SITE['kantine'])
    return '<div class="kaart"><span class="label">Kantine</span><span class="groot" style="margin:6px 0 10px">Openingstijden</span>%s</div>' % rijen


def nieuws_kaart(n, h='h3'):
    cat = slugify(n.get('categorie', ''))
    foto = '<div class="nieuws-foto" style="background-image:url(%s);background-position:center 30%%"></div>' % e(n['foto']) if n.get('foto') else '<div class="nieuws-foto"><img src="/img/dvsa-logo.png" alt=""></div>'
    return '''<a class="nieuws-kaart" href="{u}" data-cat="{c}">{f}<div class="nieuws-body"><div class="meta"><span class="cat {cs}">{c}</span><span>{d}</span></div><{h}>{t}</{h}><p>{i}</p></div></a>'''.format(
        u=n['url'], c=e(n.get('categorie', '')), cs=cat, f=foto, d=datum_nl(n['date']), t=e(n['titel']), i=e(n.get('intro', '')), h=h)


SL = '<span class="badge-sl">Automatisch uit Sportlink</span>'


# ---------------------------------------------------------------- pagina's
def zacht(t):
    # afbreekpunt in lange samengestelde woorden (Evenementen-commissie)
    return re.sub(r'(?<=\w)(commissie|administratie)', r'&shy;\1', e(t))


def kabouter_banner():
    pad = os.path.join(CONTENT, 'kabouters.json')
    if not os.path.exists(pad):
        return ''
    m = json.load(open(pad, encoding='utf-8')).get('melding', {})
    if not m.get('aan') or not m.get('tekst'):
        return ''
    tot = str(m.get('tot') or '')
    if tot and tot < dt.date.today().isoformat():
        return ''
    meer = ' <a href="%s">Lees meer →</a>' % e(m['link']) if m.get('link') else ''
    # verdwijnt ook vanzelf in de browser na de einddatum
    return '<div class="kab-banner" data-tot="%s"><span aria-hidden="true">📣</span><span>%s%s</span></div>' % (e(tot), e(m['tekst']), meer)


def social_blok():
    fb = SITE.get('facebook', '')
    ig = SITE.get('instagram', '')
    ig_feed = SITE.get('instagram_feed', '')
    if not ig_feed:
        return ''  # zonder feed staan de knoppen in de WhatsApp-balk
    ig_naam = '@' + ig.rstrip('/').split('/')[-1] if ig else 'Instagram'
    fb_src = fb  # de breedte wordt in de browser bepaald (site.js)
    fb_kaart = ('<div class="kaart social-kaart"><div class="social-kop"><span class="label blauw">Facebook</span><a class="link" href="%s" target="_blank" rel="noopener">Naar onze pagina →</a></div>'
                '<div class="ig-volg"><span class="fb-logo" aria-hidden="true">f</span><b>DVSA op Facebook</b><p>Clubnieuws, foto\'s, uitslagen en aankondigingen. Volg onze pagina en mis niets.</p>'
                '<a class="btn btn-blauw" href="%s" target="_blank" rel="noopener">Volg ons op Facebook</a></div></div>') % (e(fb), e(fb))
    if ig_feed:
        ig_inhoud = '<behold-widget feed-id="%s"></behold-widget><script type="module" src="https://w.behold.so/widget.js"></script>' % e(ig_feed)
    else:
        ig_inhoud = '<div class="ig-volg"><span class="ig-logo" aria-hidden="true"></span><b>%s</b><p>Foto\'s en filmpjes van wedstrijden, trainingen en alles rond De Burgwal.</p><a class="btn btn-blauw" href="%s" target="_blank" rel="noopener">Volg ons op Instagram</a></div>' % (e(ig_naam), e(ig))
    ig_kaart = '<div class="kaart social-kaart"><div class="social-kop"><span class="label blauw">Instagram</span><a class="link" href="%s" target="_blank" rel="noopener">%s →</a></div>%s</div>' % (e(ig), e(ig_naam), ig_inhoud)
    return '''<section class="sectie"><div class="wrap"><div class="sectie-kop"><div><h2>DVSA op social media</h2><p>Het laatste nieuws, foto's en uitslagen, rechtstreeks van onze kanalen.</p></div></div>
<div class="raster r2 social-raster">%s%s</div></div></section>''' % (fb_kaart, ig_kaart)


def team_van_de_week():
    pad = os.path.join(CONTENT, 'teamvandeweek.json')
    if not os.path.exists(pad):
        return ''
    t = json.load(open(pad, encoding='utf-8'))
    if not t.get('aan') or not t.get('video'):
        return ''
    return '''<section class="sectie"><div class="wrap"><div class="sectie-kop"><div><h2>Team van de week</h2><p>Elke week zetten we een team van DVSA in de spotlight.</p></div></div>
<div class="tvdw"><div class="tvdw-video"><video controls playsinline preload="metadata" poster="%s"><source src="%s" type="video/mp4">Je browser kan deze video niet afspelen.</video></div>
<div class="tvdw-tekst"><span class="label geel">%s%s</span><h3>%s</h3><p>%s</p><a class="btn btn-geel" href="/teams/">Alle teams van DVSA</a></div></div></div></section>''' % (
        e(t.get('poster', '')), e(t['video']), e(t.get('team', '')), (' · ' + e(t['datum'])) if t.get('datum') else '', e(t.get('titel', '')), e(t.get('tekst', '')))


def vacature_alert():
    if not VACATURES:
        return ''
    n = len(VACATURES)
    rijen = ''.join('<a class="va-rij" href="%s"><span><b>%s</b><small>%s</small></span><span aria-hidden="true">→</span></a>' % (
        v['url'], zacht(v['titel']), e(' · '.join(x for x in (v.get('soort'), v.get('uren')) if x))) for v in VACATURES)
    return '''<section class="sectie"><div class="wrap"><div class="vac-alert">
<div><span class="va-label"><span class="va-stip"></span>Vacature-alert · %s</span><h2>DVSA zoekt jou!</h2><p>Onze club draait op vrijwilligers. Heb jij zin om mee te bouwen aan DVSA? Bekijk wat er openstaat. Ook als je maar een paar uur hebt.</p><a class="btn" style="background:var(--navy);color:#fff" href="/vrijwilligers/#vacatures">Bekijk de vacatures</a></div>
<div class="va-lijst">%s</div>
</div></div></section>''' % ('%d open plekken' % n if n > 1 else '1 open plek', rijen)


def home():
    sp = {s['naam']: s for s in SPONSORS}
    gb = sp['Goed-Bouw Bouwaannemers']
    collage_namen = ['Davelaar Sport', 'Bootsystems', 'Technivorm Moccamaster', 'Jumbo Amerongen', 'Plus Leersum', 'Volvo Reede', 'Schimmel Bouwbedrijf']
    collage = '<a class="hoofd" href="%s" target="_blank" rel="noopener" style="background:#161617"><span>Hoofdsponsor</span><img src="%s" alt="%s"></a>' % (e(gb['website']), e(gb['logo']), e(gb['naam']))
    collage += sponsor_tegel(sp['ING'], 'breed')
    for i, n in enumerate(collage_namen):
        collage += sponsor_tegel(sp[n], 'klein-weg' if i >= 4 else '')
    rest = [s for s in SPONSORS if s['naam'] not in collage_namen + ['Goed-Bouw Bouwaannemers', 'ING']]
    muur = ''.join(sponsor_tegel(s) for s in rest)
    m = SITE['melding']
    dias = '''<div class="dia actief"><img src="/img/header-team.jpg" alt="Jeugdspelers en trainers van DVSA met Football Makes It Happen"></div>
<div class="dia"><img src="/img/header-actie-jeugd.jpg" alt="Jeugdspelers van DVSA in actie op De Burgwal" style="object-position:center 45%"></div>
<div class="dia"><div class="collage">{collage}</div></div>
<div class="dia"><div class="logomuur"><div class="logomuur-kop"><b>Samen maken we DVSA mogelijk</b><a href="/sponsoren/" style="font-weight:700;color:var(--geel)">Alle sponsoren →</a></div><div class="logomuur-raster">{muur}</div></div></div>'''.format(collage=collage, muur=muur)
    if melding_actief() and m.get('dia'):
        dias += '\n<div class="dia"><a class="poster-dia" href="%s"><img src="%s" alt="%s"></a></div>' % (e(m['link']), e(m['dia']), e(m.get('dia_alt') or m.get('kop', '')))
    # vacatures met een afbeelding komen als tweede dia in de carrousel
    vac_dias = ''.join('\n<div class="dia"><a class="poster-dia" href="%s"><img src="%s" alt="%s"></a></div>' % (e(v['url']), e(v['dia']), e('Vacature: ' + v['titel'])) for v in VACATURES if v.get('dia'))
    if vac_dias:
        eerste = dias.index('</div>') + len('</div>')
        dias = dias[:eerste] + vac_dias + dias[eerste:]
    n_dia = dias.count('class="dia')
    stippen = ''.join('<button aria-label="Dia %d"><span></span></button>' % (i + 1) for i in range(n_dia))
    chips = ''.join(sponsor_tegel(s, 'chip') for s in SPONSORS) * 2
    nieuws = ''.join(nieuws_kaart(n) for n in NIEUWS[:4])
    mini = ''.join(sponsor_tegel(s) for s in SPONSORS if s['naam'] not in ('Goed-Bouw Bouwaannemers', 'ING'))
    ing = sp['ING']
    inhoud = '''
<section class="carrousel" aria-roledescription="carrousel" aria-label="Uitgelicht">
{dias}
<button class="car-knop vorige" aria-label="Vorige"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg></button>
<button class="car-knop volgende" aria-label="Volgende"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l7 7-7 7"/></svg></button>
<div class="stippen">{stippen}</div>
</section>

<section class="lint" aria-label="Onze sponsoren"><span class="lint-label">Onze sponsoren</span><div class="lint-baan"><div class="lint-rij">{chips}</div></div></section>

<section class="wedstrijd-band"><div class="wrap raster zij">
<div class="volgende" data-sl="volgende" data-team="{team}">
<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap"><span class="label" style="color:#fff;font-family:var(--cond);font-size:18px">Volgende wedstrijd · {team}</span><span class="badge-sl" style="background:rgba(255,255,255,.16);color:#fff">Automatisch uit Sportlink</span></div>
<div class="teams-vs">
<div class="team"><div class="embleem" data-veld="embleem-thuis"></div><b data-veld="thuis">{team}</b></div>
<div><div class="tijd" data-veld="tijd">··:··</div><div style="font-weight:600;font-size:18px;margin-top:6px" data-veld="dag">Laden…</div><div style="font-size:15px;opacity:.8" data-veld="plek"></div></div>
<div class="team"><div class="embleem" data-veld="embleem-uit"></div><b data-veld="uit">&nbsp;</b></div>
</div>
<div data-veld="foutplek"></div>
<div style="display:flex;gap:12px;flex-wrap:wrap"><a class="btn btn-wit" href="/wedstrijden/">Volledig programma</a><a class="btn btn-rand" href="/teams/">Alle teams</a></div>
</div>
<div class="stapel">
<div class="kaart"><span class="label">Laatste uitslag · {team}</span><div data-sl="laatste-uitslag" data-team="{team}" style="margin-top:12px;color:var(--tekst)"><p class="laden">Laden…</p></div><a class="link" href="/nieuws/#dvsa-1" style="display:inline-block;margin-top:10px;font-size:15px">Alle wedstrijdverslagen {team} →</a></div>
<div class="kaart" style="color:var(--tekst)"><span class="label">Snel naar</span><div style="margin-top:6px">
<a class="lijst-link" href="/wedstrijden/"><span>Programma deze week</span><span>→</span></a>
<a class="lijst-link" href="/wedstrijden/#programma"><span>Afgelastingen</span><span>→</span></a>
<a class="lijst-link" href="/teams/"><span>Mijn team</span><span>→</span></a>
<a class="lijst-link" href="/contact/"><span>Route naar De Burgwal</span><span>→</span></a></div></div>
</div>
</div></section>
{tvdw}
{vac}
{social}
<section class="sectie"><div class="wrap"><div class="kaart" style="display:flex;justify-content:space-between;align-items:center;gap:32px;flex-wrap:wrap;border:1px solid var(--lijn)">
<div style="max-width:640px"><span class="label blauw">Volg DVSA</span><h2 style="font-size:clamp(30px,4vw,44px);margin:8px 0">Volg DVSA op WhatsApp</h2><p class="tekst-2" style="margin:0 0 18px">Afgelastingen, uitslagen en clubnieuws direct op je telefoon. Scan de code of klik op de knop. Je vindt ons ook op Facebook en Instagram.</p>
<div class="volg-knoppen"><a class="btn btn-blauw" href="{wa}">Volg het kanaal</a>
<a class="social-ikoon fb" href="{fb}" target="_blank" rel="noopener" aria-label="DVSA op Facebook" title="Facebook"><svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><path fill="currentColor" d="M14 8h2.5V4.5H14c-2.5 0-4 1.7-4 4.2V11H7.5v3.5H10V21h3.6v-6.5h2.7l.5-3.5h-3.2V9c0-.6.4-1 1-1z"/></svg></a>
<a class="social-ikoon ig" href="{ig}" target="_blank" rel="noopener" aria-label="DVSA op Instagram" title="Instagram"><svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true"><rect x="3.5" y="3.5" width="17" height="17" rx="5" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="17.2" cy="6.8" r="1.3" fill="currentColor"/></svg></a></div></div>
<img src="/img/whatsapp-qr.png" alt="QR-code voor het WhatsApp-kanaal van DVSA" style="width:170px;height:170px;border-radius:12px;border:1px solid var(--lijn)">
</div></div></section>
<section class="sectie"><div class="wrap">
<div class="sectie-kop"><div><h2>Onze jeugd</h2><p>De uitslagen van de jeugdteams van afgelopen week.</p></div><a class="link" href="/wedstrijden/#uitslagen">Alle uitslagen →</a></div>
<div class="raster zij">
<div class="kaart"><div data-sl="uitslagen" data-soort="jeugd" data-max="8"><p class="laden">Laden…</p></div></div>
<div class="navy-kaart" id="kabouters">{kb}<span class="label geel">Kabouters · 3 t/m 7 jaar</span><span class="groot" style="font-size:34px;margin:10px 0">Elke zaterdag 9:00 – 10:00 lekker ballen op De Burgwal</span><p style="opacity:.88;margin:0 0 18px">Vrijblijvend kennismaken met voetbal. Spelenderwijs dribbelen, passen en scoren, plezier staat voorop.</p><div style="display:flex;gap:10px;flex-wrap:wrap"><a class="btn btn-geel" href="mailto:info@dvsa.nl?subject=Aanmelden%20kabouters">Aanmelden voor kabouters</a><a class="btn btn-rand" href="/lid-worden/">Lid worden</a></div></div>
</div></div></section>

<section class="sectie"><div class="wrap raster zij">
<div><div class="sectie-kop"><h2>Clubnieuws</h2><a class="link" href="/nieuws/">Alle berichten →</a></div><div class="raster r2">{nieuws}</div></div>
<div class="kaart"><div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:10px"><span class="groot">Stand {team}</span><span style="font-size:14px;color:var(--grijs)" data-veld="klasse"></span></div><div data-sl="stand" data-team="{team}"><p class="laden">Laden…</p></div></div>
</div></section>

<section class="sectie"><div class="wrap"><div class="kaart">
<div class="sectie-kop" style="margin-bottom:6px"><div><h2>Zaterdag op De Burgwal</h2><p>Alle thuiswedstrijden van deze week.</p></div>{sl}</div>
<div data-sl="programma" data-thuis="ja"><p class="laden">Laden…</p></div>
<a class="link" href="/wedstrijden/" style="display:inline-block;margin-top:14px">Ook de uitwedstrijden →</a>
</div></div></section>

<section class="sectie"><div class="wrap">
<div class="sectie-kop"><h2>Onze sponsoren</h2><div style="display:flex;gap:24px;align-items:center;flex-wrap:wrap"><a class="link" href="/sponsoren/">Alle sponsoren →</a><a class="btn btn-geel" href="mailto:info@dvsa.nl?subject=Sponsor%20worden">Sponsor worden →</a></div></div>
<div class="raster" style="grid-template-columns:minmax(0,3fr) minmax(0,2fr)">
<a href="{gbu}" target="_blank" rel="noopener" style="height:220px;background:#161617;border-radius:var(--r);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px;border:2px solid var(--blauw);padding:20px"><span class="label" style="color:#BFC6D4">Hoofdsponsor</span><img src="{gbl}" alt="Goed-Bouw Bouwaannemers" style="width:min(460px,90%);height:120px;object-fit:contain"></a>
<a href="{ingu}" target="_blank" rel="noopener" style="height:220px;background:#fff;border-radius:var(--r);display:flex;flex-direction:column;align-items:center;justify-content:center;gap:16px;border:2px solid var(--blauw);padding:20px"><span class="label blauw">Partner</span><img src="{ingl}" alt="ING" style="width:min(300px,90%);height:100px;object-fit:contain"></a>
</div>
<div class="sp-mini" style="margin-top:16px">{mini}</div>
</div></section>

'''.format(tvdw=team_van_de_week(), social=social_blok(), kb=kabouter_banner(), vac=vacature_alert(), dias=dias, stippen=stippen, chips=chips, team=e(SITE['sportlink_eerste_elftal']), nieuws=nieuws, sl=SL, mini=mini,
           gbu=e(gb['website']), gbl=e(gb['logo']), ingu=e(ing['website']), ingl=e(ing['logo']), wa=e(SITE['whatsapp']), fb=e(SITE.get('facebook', '')), ig=e(SITE.get('instagram', '')))
    # grid op smalle schermen
    inhoud = inhoud.replace('grid-template-columns:minmax(0,3fr) minmax(0,2fr)', 'grid-template-columns:repeat(auto-fit,minmax(min(100%,320px),1fr))')
    schrijf('/', layout('DVSA – Door Vriendschap Sterk Amerongen', inhoud, melding=True, scripts=('site', 'sportlink')))


def nieuws_paginas():
    cats = ['Alles', 'DVSA 1', 'Jeugd', 'DC DVSA', 'Club']
    knoppen = ''.join('<button role="tab" aria-selected="%s" data-filter="%s">%s</button>' % ('true' if c == 'Alles' else 'false', c, c) for c in cats)
    kaarten = ''.join(nieuws_kaart(n) for n in NIEUWS)
    inhoud = hero('Nieuws', 'Wedstrijdverslagen, jeugdnieuws en alles wat er rond De Burgwal gebeurt. Hier staan de berichten van de afgelopen vier maanden.')
    inhoud += '''<section class="sectie"><div class="wrap">
<div style="display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;margin-bottom:28px"><div class="tabs" data-nieuwsfilter style="margin:0">{k}</div><span id="nieuws-teller" style="color:var(--grijs)">{n} berichten</span></div>
<div class="raster r3">{kaarten}</div>
<div id="nieuws-leeg" class="kaart" hidden style="text-align:center;border:1px dashed #C5CDDB"><span class="groot">Nog geen berichten in deze categorie</span><p class="tekst-2">Trainers en ouders: stuur een kort verslag of een leuke foto van jullie team in, dan zetten we het hier.</p><a class="btn btn-blauw" href="mailto:info@dvsa.nl?subject=Nieuwsbericht%20voor%20de%20website">Stuur een bericht in</a></div>
<p class="kaart" style="margin-top:32px;font-size:15px;color:var(--tekst-2);border:1px solid var(--lijn)">Berichten ouder dan vier maanden verdwijnen automatisch van deze pagina. Heb je zelf een verslag of nieuwtje? Mail het naar <a class="link" href="mailto:info@dvsa.nl">info@dvsa.nl</a>.</p>
</div></section>'''.format(k=knoppen, n=len(NIEUWS), kaarten=kaarten)
    schrijf('/nieuws/', layout('Nieuws – DVSA', inhoud, 'Nieuws'))
    for n in NIEUWS:
        score = ''
        if n.get('uitslag'):
            th, sc, ui = [x.strip() for x in n['uitslag'].split('|')]
            score = '<div class="scorebalk" style="margin-top:28px"><div style="text-align:right"><b>%s</b></div><span class="score">%s</span><div><b>%s</b><div style="font-size:14px;opacity:.85">%s</div></div></div>' % (e(th), e(sc), e(ui), e(n.get('doelpunten', '')))
        meer = ''.join(['<a href="%s" style="display:block;padding:12px 0;border-top:1px solid var(--lijn-2)"><span style="font-size:13px;color:var(--grijs);font-weight:600">%s · %s</span><br><b style="font-family:var(--cond);font-size:21px">%s</b></a>' % (x['url'], e(x['categorie']), datum_nl(x['date']), e(x['titel'])) for x in NIEUWS if x is not n][:3])
        foto = '<img src="%s" alt="" style="width:100%%;max-height:640px;object-fit:cover;object-position:center 30%%;border-radius:20px;margin-bottom:24px">' % e(n['foto']) if n.get('foto') else ''
        if n.get('foto') and str(n.get('poster', '')).lower() == 'true':
            # staande poster of flyer: helemaal tonen, niet bijsnijden
            foto = '<img src="%s" alt="%s" style="display:block;width:100%%;max-width:520px;height:auto;margin:0 auto 24px;border-radius:16px">' % (e(n['foto']), e(n['titel']))
        concept = '<div class="concept">Dit bericht wordt nog overgezet van de oude site.</div>' if n['concept'] else ''
        # sponsor: <naam uit sponsors.json> -> logo met link onder het bericht
        sponsorblok = ''
        if n.get('sponsor'):
            sp = next((x for x in SPONSORDATA['sponsors'] if n['sponsor'].lower() in x['naam'].lower()), None)
            if sp:
                logo = '<img src="%s" alt="%s" style="max-height:80px;max-width:200px;object-fit:contain">' % (e(sp['logo']), e(sp['naam'])) if sp.get('logo') else '<b>%s</b>' % e(sp['naam'])
                link = sp.get('website') or ''
                sponsorblok = '<div class="sponsor-blok"><span class="sponsor-logo" style="background:%s">%s</span><div><span style="font-size:13px;color:var(--grijs);font-weight:600;text-transform:uppercase;letter-spacing:.06em">Mogelijk gemaakt door</span><br><b style="font-family:var(--cond);font-size:24px">%s</b>%s</div></div>' % (
                    e(sp.get('achtergrond') or '#fff'), ('<a href="%s" target="_blank" rel="noopener">%s</a>' % (e(link), logo)) if link else logo, e(sp['naam']),
                    ('<br><a class="link" href="%s" target="_blank" rel="noopener">%s →</a>' % (e(link), e(re.sub(r'^https?://(www\.)?|/$', '', link)))) if link else '')
        inhoud = '''<section class="sectie" style="padding-top:40px"><div class="wrap">
<div class="meta" style="font-size:15px"><a class="link" href="/nieuws/">← Alle nieuws</a><span class="cat {cs}">{c}</span><span>{d}</span></div>
<h1 style="font-size:clamp(40px,6vw,72px);margin:14px 0 12px;line-height:.95">{t}</h1>
<p style="font-size:clamp(18px,2vw,22px);color:var(--tekst-2);max-width:900px;margin:0">{i}</p>
{score}
</div></section>
<section class="sectie" style="padding-top:36px"><div class="wrap raster zij">
<article class="kaart artikel">{concept}{foto}{body}{sponsorblok}
<div style="display:flex;gap:10px;flex-wrap:wrap;align-items:center;border-top:1px solid var(--lijn);padding-top:22px;margin-top:10px;font-size:16px"><b>Deel dit bericht</b>
<a class="btn btn-rand" style="padding:8px 16px;text-decoration:none" href="https://wa.me/?text={wt}">WhatsApp</a>
<a class="btn btn-rand" style="padding:8px 16px;text-decoration:none" href="https://www.facebook.com/sharer/sharer.php?u=https://www.dvsa.nl{u}">Facebook</a></div>
</article>
<aside class="stapel">
<div class="kaart"><span class="groot" style="font-size:24px;margin-bottom:6px">Meer nieuws</span>{meer}<a class="link" href="/nieuws/" style="display:block;margin-top:10px">Alle nieuws →</a></div>
<a class="navy-kaart" href="{wa}"><span class="groot">Nooit meer een verslag missen?</span><p style="opacity:.88;margin:8px 0">Volg het WhatsApp-kanaal van DVSA.</p><b style="color:var(--geel)">Volg het kanaal →</b></a>
</aside>
</div></section>'''.format(cs=slugify(n['categorie']), c=e(n['categorie']), d=datum_nl(n['date']), t=e(n['titel']), i=e(n.get('intro', '')),
                            score=score, concept=concept, foto=foto, body=markdown(n['body']), sponsorblok=sponsorblok, wt=e(n['titel'] + ' https://www.dvsa.nl' + n['url']).replace(' ', '%20'),
                            u=n['url'], meer=meer, wa=e(SITE['whatsapp']))
        schrijf(n['url'], layout('%s – DVSA' % n['titel'], inhoud, 'Nieuws', n.get('intro', ''), afbeelding=n.get('foto') or '/img/header-team.jpg'))


def wedstrijden():
    tabs = [('programma', 'Programma'), ('uitslagen', 'Uitslagen'), ('stand', 'Stand'), ('trainingen', 'Trainingen')]
    knoppen = ''.join('<button role="tab" id="tab-%s" data-naam="%s" aria-controls="paneel-%s" aria-selected="%s">%s</button>' % (k, k, k, 'true' if i == 0 else 'false', n) for i, (k, n) in enumerate(tabs))
    team = e(SITE['sportlink_eerste_elftal'])
    panelen = '''
<div role="tabpanel" id="paneel-programma" aria-labelledby="tab-programma"><div class="raster zij">
<div class="kaart"><div class="sectie-kop" style="margin-bottom:0"><h2 style="font-size:30px">Programma komende week</h2>{sl}</div><div data-sl="programma" data-dagen="7"><p class="laden">Laden…</p></div>
<p style="font-size:15px;color:var(--grijs);margin:14px 0 0">Verzameltijden en vertrektijden staan in de Voetbal.nl-app.</p></div>
<div class="stapel">
<div class="kaart" data-sl="afgelastingen" style="border-left:6px solid var(--groen)"><span class="label" style="color:inherit">Afgelastingen</span><span class="groot" data-veld="titel" style="margin:6px 0">Alles gaat door</span><div data-veld="lijst"></div><p class="tekst-2" style="font-size:15px;margin:8px 0">Afgelastingen verschijnen hier automatisch. Volg ook het WhatsApp-kanaal voor het laatste nieuws.</p><a class="link" href="{wa}">WhatsApp-kanaal →</a></div>
<div class="kaart"><span class="label">Kantine</span><span class="groot" style="margin:6px 0">Zaterdag open 08:00 – 20:00</span><p class="tekst-2" style="margin:0;font-size:15px">Kom gezellig langs voor een kop koffie langs de lijn.</p></div>
<a class="navy-kaart" href="/contact/"><span class="groot" style="font-size:24px">Route naar De Burgwal</span><p style="opacity:.85;margin:6px 0">{adres}, {pc}</p><b style="color:var(--geel)">Plan je route →</b></a>
</div></div></div>
<div role="tabpanel" id="paneel-uitslagen" aria-labelledby="tab-uitslagen" hidden><div class="kaart"><div class="sectie-kop" style="margin-bottom:0"><h2 style="font-size:30px">Uitslagen afgelopen week</h2>{sl}</div><div data-sl="uitslagen" data-soort="alles"><p class="laden">Laden…</p></div><p style="font-size:15px;color:var(--grijs);margin:14px 0 0">Scores vanuit DVSA gezien. Oudere uitslagen staan op de pagina van elk team.</p></div></div>
<div role="tabpanel" id="paneel-stand" aria-labelledby="tab-stand" hidden><div class="raster zij">
<div class="kaart"><div class="sectie-kop" style="margin-bottom:6px"><h2 style="font-size:30px">Stand {team}</h2><span data-veld="klasse" style="color:var(--grijs)"></span></div><div data-sl="stand" data-team="{team}"><p class="laden">Laden…</p></div></div>
<div class="kaart"><span class="label">Andere teams</span><p class="tekst-2">De stand van DVSA 2, de 45+ en alle jeugdteams staat op de pagina van elk team. Daar vind je ook de bekerstand.</p><a class="link" href="/teams/">Alle teams →</a></div>
</div></div>
<div role="tabpanel" id="paneel-trainingen" aria-labelledby="tab-trainingen" hidden><div class="kaart"><div class="sectie-kop" style="margin-bottom:8px"><h2 style="font-size:30px">Trainingsschema 2026/2027</h2><span class="badge-sl" style="background:#FFF4C7;color:#6B5300">Volgt binnenkort</span></div>
<p class="tekst-2" style="max-width:820px">Het nieuwe trainingsschema komt hier als tabel, zodat je het makkelijk op je telefoon kunt lezen. Tot die tijd hoor je de trainingstijden van je trainer of via de Voetbal.nl-app.</p></div></div>
'''.format(sl=SL, wa=e(SITE['whatsapp']), adres=e(SITE['adres']), pc=e(SITE['postcode_plaats']), team=team)
    inhoud = hero('Wedstrijden', 'Het programma, de uitslagen en de standen van alle DVSA-teams. Alles komt automatisch uit Sportlink, dus het klopt altijd.')
    inhoud += '<section class="sectie"><div class="wrap"><div class="tabs" role="tablist" aria-label="Wedstrijden">%s</div>%s</div></section>' % (knoppen, panelen)
    schrijf('/wedstrijden/', layout('Wedstrijden – DVSA', inhoud, 'Wedstrijden', scripts=('site', 'sportlink')))


def teams():
    inhoud = hero('Teams', 'Van kabouters tot de 45+: alle teams van DVSA op één plek. Klik op een team voor de staf, de selectie, het programma, de uitslagen en de stand.')
    inhoud += '''<div data-sl="teams">
<section class="sectie" style="padding-top:36px"><div class="wrap"><p class="kaart" style="margin:0;font-size:16px;color:var(--tekst-2);border:1px solid var(--lijn)">Deze lijst komt automatisch uit Sportlink. Begint er een nieuw team of verdwijnt er een, dan klopt deze pagina vanzelf.</p><div data-veld="foutplek"></div></div></section>
<section class="sectie"><div class="wrap"><div class="sectie-kop"><div><h2>Jeugd</h2><p data-veld="aantal"></p></div></div><div class="team-raster" data-veld="jeugd"><p class="laden">Laden…</p></div></div></section>
<section class="sectie"><div class="wrap"><div class="sectie-kop"><h2>Senioren</h2></div><div class="team-raster" data-veld="senioren"></div></div></section>
</div>
<section class="sectie"><div class="wrap"><div class="blok-blauw"><div><h2>Ook komen voetballen?</h2><p>Jongens en meiden van alle leeftijden zijn welkom. Je mag eerst drie keer gratis meetrainen om te kijken of het bevalt.</p></div><a class="btn btn-geel btn-groot" href="/lid-worden/">Lid worden</a></div></div></section>'''
    schrijf('/teams/', layout('Teams – DVSA', inhoud, 'Teams', scripts=('site', 'sportlink')))
    # teampagina (één pagina, gevuld via de adresbalk)
    inhoud = '''<section class="hero"><div class="wrap"><div><a class="terug" href="/teams/">← Alle teams</a><h1 data-veld="teamnaam">Team</h1><p>Staf, selectie, programma, uitslagen en stand. Alles komt automatisch uit Sportlink.</p></div></div></section>
<section class="sectie" data-veld="teamfoto-sectie" hidden style="padding-top:32px"><div class="wrap"><img data-veld="teamfoto" alt="" style="display:block;width:100%;height:auto;border-radius:20px"></div></section>
<section class="sectie" data-veld="fotos-sectie" hidden><div class="wrap"><div class="sectie-kop"><h2>Foto's</h2></div>
<div class="fotoshow" data-veld="fotoshow"><div class="fotoshow-baan" data-veld="fotoshow-baan"></div>
<button class="car-knop vorige" aria-label="Vorige foto"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg></button>
<button class="car-knop volgende" aria-label="Volgende foto"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M9 5l7 7-7 7"/></svg></button>
<div class="stippen" data-veld="fotoshow-stippen"></div></div></div></section>
<section class="sectie" data-sl="team"><div class="wrap raster zij">
<div class="stapel">
<div class="kaart"><div class="sectie-kop" style="margin-bottom:0"><h2 style="font-size:28px">Programma</h2>{sl}</div><div data-sl="programma" data-dagen="28" data-team-uit-url><p class="laden">Laden…</p></div></div>
<div class="kaart"><h2 style="font-size:28px;margin-bottom:6px">Uitslagen</h2><div data-sl="uitslagen" data-dagen="60" data-team-uit-url><p class="laden">Laden…</p></div></div>
<div class="kaart"><h2 style="font-size:28px;margin-bottom:6px">Wedstrijdverslagen</h2><div data-veld="teamverslagen"><p class="laden">Laden…</p></div></div>
<div class="kaart"><div style="display:flex;justify-content:space-between;align-items:baseline"><h2 style="font-size:28px">Stand</h2><span data-veld="klasse" style="color:var(--grijs);font-size:15px"></span></div><div data-sl="stand" data-team-uit-url><p class="laden">Laden…</p></div></div>
</div>
<div class="stapel">
<div class="kaart"><h2 style="font-size:28px;margin-bottom:6px">Staf</h2><div data-veld="staf"><p class="laden">Laden…</p></div></div>
<div class="kaart"><div style="display:flex;justify-content:space-between;align-items:baseline"><h2 style="font-size:28px">Selectie</h2><span data-veld="aantal" style="color:var(--grijs)"></span></div><div data-veld="selectie" style="margin-top:8px"><p class="laden">Laden…</p></div>
</div>
</div>
</div></section>'''.format(sl=SL)
    schrijf('/teams/team/', layout('Team – DVSA', inhoud, 'Teams', scripts=('site', 'sportlink')))


def dc_dvsa():
    bord = '<svg width="260" height="260" viewBox="0 0 100 100" aria-hidden="true" style="max-width:40vw;height:auto"><circle cx="50" cy="50" r="48" fill="#0E1A33" stroke="#FFD21F" stroke-width="2"/><circle cx="50" cy="50" r="38" fill="none" stroke="rgba(255,255,255,0.35)" stroke-width="6"/><circle cx="50" cy="50" r="26" fill="none" stroke="#FFD21F" stroke-width="3"/><circle cx="50" cy="50" r="15" fill="none" stroke="rgba(255,255,255,0.35)" stroke-width="5"/><circle cx="50" cy="50" r="5" fill="#FFD21F"/></svg>'
    dc = [n for n in NIEUWS if n.get('categorie') == 'DC DVSA'][:4]
    versl = ''.join('<a href="%s" style="display:block;padding:10px 0;border-top:1px solid var(--lijn-2)"><span style="font-size:13px;color:var(--grijs);font-weight:600">%s</span><br><b style="font-family:var(--cond);font-size:20px">%s</b></a>' % (n['url'], datum_nl(n['date']), e(n['titel'])) for n in dc) or '<p class="laden">Nog geen verslagen.</p>'
    inhoud = hero('DC DVSA', 'De dartsclub van DVSA. Sinds het seizoen 2023-2024 gooien we elke vrijdagavond in de kantine op De Burgwal, in competitie en gewoon voor de gezelligheid.', bord, donker=True)
    inhoud += '''<section class="sectie"><div class="wrap raster r3">
<div class="kaart"><span class="label blauw">Wanneer</span><span class="groot" style="font-size:32px;margin:6px 0">Vrijdagavond</span><p class="tekst-2" style="margin:0">Vanaf 19:00 is de kantine open en staan de borden klaar.</p></div>
<div class="kaart"><span class="label blauw">Waar</span><span class="groot" style="font-size:32px;margin:6px 0">Kantine DVSA</span><p class="tekst-2" style="margin:0">{sp}, {adres} in Amerongen. Gewoon binnenlopen.</p></div>
<div class="kaart"><span class="label blauw">Competitie</span><span class="groot" style="font-size:32px;margin:6px 0">Seizoen 2026/2027</span><p class="tekst-2" style="margin:0">DC DVSA speelt in divisie 1B van de Dartsbond Midden Nederland.</p></div>
</div></section>
<section class="sectie" style="padding-top:0"><div class="wrap"><div class="kaart">
<div class="sectie-kop" style="margin-bottom:6px"><h2 style="font-size:30px">Stand divisie 1B</h2><span data-veld="dbmn-seizoen" style="color:var(--grijs);font-size:15px">Dartsbond Midden Nederland</span></div>
<div data-dbmn-stand data-team="DC DVSA"><p class="laden">Stand laden…</p></div>
<p style="font-size:14px;color:var(--grijs);margin:10px 0 0">W = gespeelde wedstrijden · P = punten · Gem. = punten per wedstrijd. <span class="dbmn-legenda"><i class="st-kampioen"></i>kampioen <i class="st-nacompetitie"></i>nacompetitie <i class="st-degradatie"></i>degradatie</span> · Bron: <a class="link" href="https://www.dbmn.nl/competitie/" target="_blank" rel="noopener">dbmn.nl</a></p>
</div></div></section>
<section class="sectie"><div class="wrap raster zij">
<div class="kaart"><span class="groot">Verslagen</span>{versl}<a class="link" href="/nieuws/" style="display:block;margin-top:10px">Alle dartsverslagen →</a></div>
<div class="geel-kaart"><span class="groot">Zin om mee te gooien?</span><p style="margin:10px 0 16px">Beginner of ervaren: iedereen is welkom. Kom gerust eens kijken op vrijdagavond.</p><a class="btn" style="background:var(--navy);color:#fff" href="mailto:info@dvsa.nl?subject=Meedoen%20met%20DC%20DVSA">Mail de club</a></div>
</div></section>'''.format(sp=e(SITE['sportpark']), adres=e(SITE['adres']), versl=versl)
    schrijf('/dc-dvsa/', layout('DC DVSA – dartsclub van DVSA', inhoud, 'DC DVSA'))


def club():
    feiten = [('1945', 'opgericht op 27 juli'), ('2', 'velden: hoofdveld kunstgras, tweede veld natuurgras'), ('18', 'teams, van kabouters tot 45+'), (str(len(SPONSORS)), 'sponsoren uit de regio')]
    groepen = {}
    for p in sorted(PAGINAS, key=lambda x: x['volgorde']):
        groepen.setdefault(p['groep'], []).append(p)
    extra = {'Meedoen': [{'titel': 'Lidmaatschap en contributie', 'intro': 'Wat het kost en hoe je opzegt.', 'url': '/lid-worden/'},
                         {'titel': 'Vrijwilligers', 'intro': '10 punten per jaar of afkopen voor €100.', 'url': '/vrijwilligers/'}]}

    def lijst(g):
        items = extra.get(g, []) + groepen.get(g, [])
        return '<div class="kaart" style="padding:8px 28px">' + ''.join(
            '<a href="%s" style="display:flex;justify-content:space-between;align-items:center;gap:16px;padding:16px 0;%s"><span><b style="font-family:var(--cond);font-size:22px">%s</b><br><span style="font-size:15px;color:var(--grijs)">%s</span></span><span style="color:var(--blauw);font-size:20px">→</span></a>'
            % (p['url'], 'border-top:1px solid var(--lijn-2)' if i else '', e(p['titel']), e(p.get('intro', ''))) for i, p in enumerate(items)) + '</div>'
    feit = ''.join('<div style="padding:24px 28px"><div class="feit">%s</div><div class="tekst-2">%s</div></div>' % (a, b) for a, b in feiten)
    vs = ''.join('<div><span class="groot" style="font-size:24px">%s</span><p class="tekst-2" style="font-size:16px">%s</p><a class="link" href="%s">%s →</a></div>' % x for x in [
        ('Gedragscode', 'Hoe we met elkaar omgaan op en naast het veld, voor spelers, trainers, ouders en vrijwilligers.', '/club/gedragscode/', 'Lees de gedragscode'),
        ('Vrijwilligersbeleid', 'Werving, VOG, begeleiding en evaluatie van iedereen die met jeugd werkt.', '/club/vrijwilligersbeleid/', 'Lees het beleid'),
        ('Vertrouwens&shy;contactpersoon', 'Iets vervelends meegemaakt of gezien? Elsbeth Kuus luistert, in vertrouwen.', 'mailto:vcp@dvsa.nl', 'Mail vcp@dvsa.nl')])
    inhoud = hero('De club', 'Door Vriendschap Sterk Amerongen: een dorpsclub waar iedereen welkom is en die draait op vrijwilligers. Hier vind je alles over hoe de club werkt.')
    inhoud += '''<section class="wrap" style="margin-top:-28px"><div class="kaart raster r4" style="padding:0;gap:0;box-shadow:0 8px 24px rgba(14,26,51,.08)">{feit}</div></section>
<section class="sectie"><div class="wrap raster" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));align-items:start">
<div><div class="sectie-kop"><h2>Vereniging</h2></div>{v}</div>
<div><div class="sectie-kop"><h2>Meedoen</h2></div>{m}</div>
<div style="padding-top:64px">{kantine}</div>
</div></section>
<section class="sectie"><div class="wrap"><div class="kaart" style="padding:0;overflow:hidden;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,380px),1fr));border:2px solid var(--blauw)">
<div style="background:var(--blauw);color:#fff;padding:36px 40px"><span class="label geel">Veilig sporten</span><h2 style="font-size:40px;margin:10px 0">Iedereen moet zich veilig voelen bij DVSA</h2><p style="opacity:.9;margin:0">Spelers, ouders, trainers en vrijwilligers houden zich aan dezelfde afspraken.</p></div>
<div style="padding:32px 40px;display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:24px">{vs}</div>
</div></div></section>
<section class="sectie"><div class="wrap"><div class="kaart"><span class="groot" style="font-size:24px">Overig</span>{o}</div></div></section>'''.format(
        feit=feit, v=lijst('Vereniging'), m=lijst('Meedoen'), kantine=kantine_kaart(), vs=vs,
        o=''.join('<a class="link" style="display:block;margin-top:8px" href="%s">%s →</a>' % (p['url'], e(p['titel'])) for p in groepen.get('Overig', [])))
    schrijf('/club/', layout('De club – DVSA', inhoud, 'Club'))

    # subpagina's
    menu_groepen = [('Vereniging', groepen.get('Vereniging', [])),
                    ('Meedoen', [{'titel': 'Lidmaatschap', 'url': '/lid-worden/'}, {'titel': 'Vrijwilligers', 'url': '/vrijwilligers/'}] + groepen.get('Meedoen', [])),
                    ('Veilig sporten', groepen.get('Veilig sporten', [])), ('Overig', groepen.get('Overig', []))]
    for p in PAGINAS:
        menu = '<nav class="zijmenu" aria-label="Club">' + ''.join(
            '<span class="groep">%s</span>' % g + ''.join('<a href="%s"%s>%s</a>' % (x['url'], ' aria-current="page"' if x.get('url') == p['url'] else '', e(x['titel'])) for x in items)
            for g, items in menu_groepen) + '</nav>'
        koppen = re.findall(r'^## (.+)$', p['body'], re.M)
        body = markdown(p['body'])
        for k in koppen:
            body = body.replace('<h2>%s</h2>' % inline(k), '<h2 id="%s">%s</h2>' % (slugify(k), inline(k)), 1)
        inhoudsopg = ('<div class="kaart" style="padding:22px 26px"><span class="label">Op deze pagina</span>' + ''.join('<a href="#%s" style="display:block;padding:7px 0;border-top:1px solid var(--lijn-2);font-weight:600;font-size:15px;color:var(--tekst-2)">%s</a>' % (slugify(k), e(k)) for k in koppen) + '</div>') if len(koppen) > 2 else ''
        concept = '<div class="concept">Deze pagina wordt nog gevuld met de tekst van de oude site.</div>' if p['concept'] else ''
        if p['slug'] == 'organisatie':
            i = body.find('</p>') + 4 if '</p>' in body else 0
            body = body[:i] + bestuur_blok() + body[i:]
        inhoud = '''<section class="hero"><div class="wrap"><div><div class="kruimel"><a href="/club/">Club</a><span>›</span><span>{g}</span><span>›</span><span>{t}</span></div><h1>{t}</h1><p>{i}</p></div></div></section>
<section class="sectie"><div class="wrap club-raster">{menu}<article class="kaart artikel">{c}{body}</article>
<aside class="stapel"><div class="navy-kaart"><span class="label geel">Iets gezien of meegemaakt?</span><span class="groot" style="margin:8px 0">Praat met de vertrouwens&shy;contactpersoon</span><p style="opacity:.88;font-size:15px;margin:0 0 14px">Elsbeth Kuus luistert, in vertrouwen.</p><a class="btn btn-geel" href="mailto:vcp@dvsa.nl">vcp@dvsa.nl</a></div>{ih}</aside>
</div></section>'''.format(g=e(p['groep']), t=e(p['titel']), i=e(p.get('intro', '')), menu=menu, c=concept, body=body, ih=inhoudsopg)
        schrijf(p['url'], layout('%s – DVSA' % p['titel'], inhoud, 'Club', p.get('intro', '')))


def bestuur_blok():
    pad = os.path.join(CONTENT, 'bestuur.json')
    if not os.path.exists(pad):
        return ''
    leden = json.load(open(pad, encoding='utf-8')).get('bestuur', [])
    if not leden:
        return ''
    def ini(n):
        w = [x for x in n.split() if x[:1].isupper()]
        return (w[0][0] + (w[-1][0] if len(w) > 1 else '')).upper() if w else '?'
    def kaart(b):
        extra = '<br><small style="color:var(--grijs)">%s</small>' % e(b['extra']) if b.get('extra') else ''
        mail = '<a class="link bestuur-mail" href="mailto:%s">%s</a>' % (e(b['mail']), e(b['mail'])) if b.get('mail') else ''
        return ('<div class="bestuur-kaart"><span class="initialen">%s</span><span><span class="label" style="font-size:12px">%s</span><br>'
                '<b style="font-family:var(--cond);font-size:21px">%s</b>%s</span>%s</div>') % (e(ini(b['naam'])), e(b['functie']), e(b['naam']), extra, mail)
    return '<h2 id="bestuur">Het bestuur</h2><div class="bestuur-raster">%s</div>' % ''.join(kaart(b) for b in leden)


def sponsoren():
    def kaart(s):
        tegel = sponsor_tegel(s, 'sp-tegel')
        naam = '<a class="sp-naam" href="%s" target="_blank" rel="noopener">%s</a>' % (e(s['website']), e(s['naam'])) if s['website'] else '<span class="sp-naam">%s</span>' % e(s['naam'])
        return '<div class="sp-kaart">%s%s</div>' % (tegel, naam)

    def sectie(titel, sub, groep):
        items = [s for s in SPONSORS if s['groep'] == groep]
        return '<section class="sectie"><div class="wrap"><div class="sectie-kop"><div><h2>%s</h2><p>%s</p></div></div><div class="sp-raster">%s</div></div></section>' % (titel, sub, ''.join(kaart(s) for s in items))
    gb = next(s for s in SPONSORS if s['groep'] == 'hoofd')
    partners = ''
    for s in [s for s in SPONSORS if s['groep'] == 'partner']:
        naam = '<a class="sp-naam" style="font-size:19px" href="%s" target="_blank" rel="noopener">%s</a>' % (e(s['website']), e(s['naam'])) if s['website'] else '<span class="sp-naam" style="font-size:19px">%s</span>' % e(s['naam'])
        partners += '<div class="sp-kaart" style="border:2px solid var(--blauw);border-radius:20px;padding:14px 14px 20px">%s%s<span style="font-size:15px;color:var(--grijs);padding:0 4px">%s</span></div>' % (sponsor_tegel(s, 'sp-tegel', ' style="height:150px"').replace('style="background', 'style="height:150px;background').replace(' style="height:150px">', '>'), naam, e(s.get('rol', '')))
    inhoud = hero('Onze sponsoren', 'DVSA draait op vrijwilligers én op ondernemers uit Amerongen en omgeving. Dankzij hen kunnen honderden kinderen en volwassenen elke week voetballen op De Burgwal. Klik op een naam om hun website te bezoeken.',
                  '<a class="btn btn-geel btn-groot" href="mailto:info@dvsa.nl?subject=Sponsor%20worden">Sponsor worden</a>')
    inhoud += '''<section class="sectie"><div class="wrap"><div class="sectie-kop"><div><h2>Hoofdsponsor</h2><p>Al jaren de grootste steun van de club.</p></div></div>
<div class="kaart" style="padding:0;overflow:hidden;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));border:2px solid var(--blauw)">
<a href="{u}" target="_blank" rel="noopener" style="min-height:240px;background:#161617;display:flex;align-items:center;justify-content:center;padding:32px"><img src="{l}" alt="Logo {n}" style="width:min(500px,100%);height:160px;object-fit:contain"></a>
<div style="padding:40px 48px;display:flex;flex-direction:column;justify-content:center;gap:12px"><span class="label blauw">Hoofdsponsor</span><a href="{u}" target="_blank" rel="noopener" class="groot" style="font-size:clamp(26px,4vw,34px);color:var(--blauw);text-decoration:underline;overflow-wrap:anywhere">{n}</a><p class="tekst-2" style="margin:0;font-size:18px">{r} Samen met Skilton houtskeletbouw bouwen ze mee aan de club.</p></div>
</div></div></section>
<section class="sectie"><div class="wrap"><div class="sectie-kop"><div><h2>Partners</h2><p>Sponsoren met een bijzondere rol binnen de club.</p></div></div><div class="raster r4">{p}</div></div></section>
{bord}{bal}{over}
<section class="sectie"><div class="wrap"><div class="kaart" style="display:flex;gap:32px;align-items:center;flex-wrap:wrap;border:1px solid var(--lijn)"><span class="groot" style="font-size:26px">Ook dank aan</span><span class="tekst-2" style="font-size:18px">{dank}</span></div></div></section>
<section class="sectie"><div class="wrap"><div class="blok-navy"><div><h2>Ook zichtbaar worden langs het veld?</h2><p>Een bord langs het hoofdveld, een balsponsoring of een vermelding op de website: er is altijd een vorm die bij jouw bedrijf past.</p></div><a class="btn btn-geel btn-groot" href="mailto:info@dvsa.nl?subject=Sponsor%20worden">Mail de club</a></div></div></section>'''.format(
        u=e(gb['website']), l=e(gb['logo']), n=e(gb['naam']), r=e(gb.get('rol', '')), p=partners,
        bord=sectie('Bordsponsoren', 'Hun reclamebord staat langs de velden van sportpark De Burgwal.', 'bord'),
        bal=sectie('Balsponsoren', 'Zij zorgen dat er elke wedstrijd met een goede bal gespeeld wordt.', 'bal'),
        over=sectie('Overige sponsoren', 'Met een spandoek, korting, materiaal of een andere bijdrage.', 'overig'),
        dank=' · '.join(e(x) for x in SPONSORDATA.get('ook_dank_aan', [])))
    schrijf('/sponsoren/', layout('Sponsoren – DVSA', inhoud, 'Sponsoren'))


def contact():
    mails = ''.join('<a class="kaart" href="mailto:%s" style="border:1px solid var(--lijn);display:block"><span class="label blauw">%s</span><span class="groot" style="font-size:21px;margin:6px 0;overflow-wrap:anywhere">%s</span><span class="tekst-2" style="font-size:15px">%s</span></a>' % (e(m['adres']), e(m['rol']), e(m['adres']).replace('@', '<wbr>@'), e(m['uitleg'])) for m in SITE['mailadressen'])
    mails += '<div class="kaart" style="background:var(--blauw);color:#fff"><span class="label geel">Langskomen</span><span class="groot" style="font-size:22px;margin:6px 0">Zaterdag in de kantine</span><span style="font-size:15px;opacity:.9">Kom gerust even langs. Op zaterdag is de kantine open van 08:00 tot 20:00.</span></div>'
    q = (SITE['adres'] + ' ' + SITE['postcode_plaats']).replace(' ', '+')
    inhoud = hero('Contact', 'Vragen over lid worden, een team, sponsoring of iets anders? Mail de juiste persoon of kom langs op zaterdag.')
    inhoud += '''<section class="sectie"><div class="wrap raster zij">
<div><div class="sectie-kop"><div><h2>Mail de club</h2><p>Elke mail komt bij de juiste persoon terecht.</p></div></div><div class="raster r2" style="gap:16px">{mails}</div></div>
<div class="stapel" style="padding-top:8px">
<div class="kaart"><span class="label">Bezoek- en postadres</span><span class="groot" style="margin:6px 0">{sp}</span><p class="tekst-2" style="margin:0 0 16px">{adres}<br>{pc}</p><a class="btn btn-blauw" href="https://www.google.com/maps/search/?api=1&amp;query={q}">Plan je route</a></div>
{kantine}
</div></div></section>
<section class="sectie"><div class="wrap"><div class="kaart" style="padding:0;overflow:hidden"><iframe title="Kaart Sportpark De Burgwal" src="https://www.google.com/maps?q={q}&amp;output=embed" style="width:100%;height:400px;border:0;display:block" loading="lazy"></iframe></div></div></section>
<section class="sectie"><div class="wrap"><div class="kaart" style="display:flex;justify-content:space-between;align-items:center;gap:20px;flex-wrap:wrap;border:1px solid var(--lijn)"><span class="groot">Volg DVSA</span><div style="display:flex;gap:10px;flex-wrap:wrap"><a class="btn" style="background:var(--bg)" href="{fb}">Facebook</a><a class="btn" style="background:var(--bg)" href="{ig}">Instagram</a><a class="btn" style="background:var(--bg)" href="{wa}">WhatsApp-kanaal</a></div></div></div></section>'''.format(
        mails=mails, sp=e(SITE['sportpark']), adres=e(SITE['adres']), pc=e(SITE['postcode_plaats']), q=e(q), kantine=kantine_kaart(),
        fb=e(SITE['facebook']), ig=e(SITE['instagram']), wa=e(SITE['whatsapp']))
    schrijf('/contact/', layout('Contact – DVSA', inhoud, 'Contact'))


def lid_worden():
    cta = '<a class="btn btn-geel btn-groot" href="%s">Naar het aanmeldformulier</a>' % e(SITE['aanmeldformulier'])
    stappen = ''.join('<div class="kaart"><span class="stap">%s</span><span class="groot" style="margin:14px 0 8px">%s</span><p class="tekst-2" style="margin:0">%s</p></div>' % x for x in [
        ('1', 'Train 3 keer gratis mee', 'Eerst kijken of het bevalt? Je mag drie keer gratis meetrainen voordat je lid wordt. Mail info@dvsa.nl, dan zoeken we het juiste team.'),
        ('2', 'Vul het formulier in', 'Het aanmeldformulier gaat rechtstreeks naar onze ledenadministratie en de KNVB. Houd je IBAN bij de hand, en bij kinderen de gegevens van een ouder.'),
        ('3', 'Welkom bij de club', 'Je hoort van ons in welk team je speelt en wanneer je traint. De contributie betaal je via ClubCollect.')])
    contr = ''.join('<div class="rij" style="grid-template-columns:minmax(0,1fr) minmax(0,1.2fr) 90px"><b>%s</b><span style="color:var(--grijs)">%s</span><span class="cijfer" style="text-align:right">%s</span></div>' % tuple(e(x) for x in r) for r in SITE['contributie'])
    inhoud = hero('Word lid van DVSA', 'Super dat je wilt komen voetballen! Jong of oud, beginner of ervaren: bij DVSA is iedereen welkom. Je mag eerst drie keer gratis meetrainen.', cta)
    inhoud += '''<section class="sectie"><div class="wrap raster r3">{stappen}</div></section>
<section class="sectie"><div class="wrap raster zij">
<div class="kaart"><div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px"><span class="groot" style="font-size:32px">Contributie</span><span style="color:var(--grijs);font-size:15px">Seizoen 2026/2027 · per jaar</span></div>{contr}
<p class="tekst-2" style="font-size:15px;margin:16px 0 0">Opzeggen kan tot 1 juni door een mail te sturen naar <a class="link" href="mailto:ledenadministratie@dvsa.nl">ledenadministratie@dvsa.nl</a>. Daarna loopt het lidmaatschap een jaar door.</p></div>
<div class="stapel">
<div class="navy-kaart" id="kabouters">{kb}<span class="label geel">Kabouters · 3 t/m 7 jaar</span><span class="groot" style="margin:10px 0">Elke zaterdag 9:00 – 10:00 lekker ballen</span><p style="opacity:.88;margin:0 0 16px">Vrijblijvend kennismaken met voetbal. Spelenderwijs dribbelen, passen en scoren, plezier staat voorop.</p><a class="btn btn-geel" href="mailto:info@dvsa.nl?subject=Aanmelden%20kabouters">Aanmelden voor kabouters</a></div>
<div class="kaart"><span class="label">Samen maken we de club</span><span class="groot" style="font-size:26px;margin:6px 0">Vrijwilligerstaken</span><p class="tekst-2" style="font-size:15px">Elk lid doet 10 punten per jaar; een punt staat voor een uur helpen. Je plant je taken zelf in via de Voetbal.nl-app. Afkopen kan ook, voor €100 per jaar.</p><a class="link" href="/vrijwilligers/">Hoe het werkt →</a></div>
</div></div></section>
<section class="sectie"><div class="wrap"><div class="blok-blauw"><div><h2>Klaar om te beginnen?</h2><p>Vragen over het aanmelden? Mail ledenadministratie@dvsa.nl.</p></div>{cta}</div></div></section>'''.format(kb=kabouter_banner(), stappen=stappen, contr=contr, cta=cta)
    schrijf('/lid-worden/', layout('Lid worden – DVSA', inhoud, 'Lid worden'))


def vrijwilligers():
    blokken = ''
    for n, t, d, hl in [('10', 'punten per jaar', 'Elk lid doet 10 punten per seizoen aan vrijwilligerstaken.', False),
                        ('1 uur', '= 1 punt', 'Elk uur dat je helpt, levert één punt op. Tien uur per jaar dus.', False),
                        ('€ 100', 'per jaar afkopen', 'Lukt het niet om te helpen? Dan kun je je punten afkopen voor €100 per jaar.', True)]:
        st = ' style="background:var(--blauw);color:#fff"' if hl else ''
        blokken += '<div class="kaart"%s><div class="feit"%s>%s</div><span class="groot" style="font-size:24px;text-transform:uppercase;margin:6px 0">%s</span><p style="margin:0;%s">%s</p></div>' % (st, ' style="color:#fff"' if hl else '', n, t, 'opacity:.9' if hl else 'color:var(--tekst-2)', d)
    stappen = ''.join('<div style="display:flex;gap:20px;align-items:flex-start;padding:20px 0;%s"><span class="stap">%s</span><span><span class="groot" style="font-size:26px">%s</span><span class="tekst-2">%s</span></span></div>' % ('border-top:1px solid var(--lijn-2)' if i else '', a, b, c) for i, (a, b, c) in enumerate([
        ('1', 'Open de Voetbal.nl-app', 'Alle vrijwilligerstaken van DVSA staan in de app, met datum, tijd en hoeveel punten ze opleveren.'),
        ('2', 'Kies een taak die past', 'Plan zelf in wanneer het jou uitkomt. Wie op tijd plant, heeft de meeste keus.'),
        ('3', 'Kom helpen en verdien je punten', 'Elk uur telt als één punt. Bij 10 punten zit je seizoen erop.')]))
    U = 'https://dvsa.sportlink-clubsites.nl/wp-content/uploads/dvsa/'
    docs = ''.join('<a href="%s" style="display:flex;justify-content:space-between;gap:12px;padding:12px 0;border-top:1px solid var(--lijn-2);font-weight:600"><span>%s</span><span style="font-size:12px;background:var(--lichtblauw);color:var(--blauw);padding:3px 8px;border-radius:6px;align-self:center">PDF</span></a>' % (U + f, t) for t, f in
                   [('Vrijwilligerstaken: zo werkt het', 'vrijwilligerstaken.pdf'), ('Handleiding vrijwilligerstaken in de app', 'handleiding-vrijwilligerstaken.pdf'),
                    ('Beschrijving kantinedienst', 'beschrijving-kantinedienst.pdf'), ('Kleedkamers en toiletten schoonmaken', 'kleedkamers-schoonmaken-instructie.pdf')])
    inhoud = hero('Vrijwilligers', 'DVSA draait helemaal op vrijwilligers: achter de bar, langs de lijn en in de kleedkamers. Daarom helpt elk lid een paar uur per jaar mee.')
    if VACATURES:
        def vk(v):
            tags = ''.join('<span class="vac-tag">%s</span>' % e(v[k]) for k in ('uren', 'plek') if v.get(k))
            return ('<a class="kaart vac-kaart" href="%s"><span class="label blauw">Vacature · %s</span><span class="groot" style="font-size:28px;margin:6px 0">%s</span>'
                    '<p class="tekst-2" style="margin:0 0 14px">%s</p><div class="vac-tags">%s</div><span class="link" style="margin-top:16px;display:inline-block">Bekijk de vacature →</span></a>') % (
                v['url'], e(v.get('soort', 'Vrijwilliger')), e(v['titel']), e(v.get('kort', '')), tags)
        inhoud += '''<section class="sectie" id="vacatures"><div class="wrap"><div class="sectie-kop"><div><h2>Openstaande vacatures</h2><p>Zin in een vaste rol bij DVSA? Hier zoeken we nu mensen voor.</p></div></div><div class="raster r2">%s</div></div></section>''' % ''.join(vk(v) for v in VACATURES)
    inhoud += '''<section class="sectie"><div class="wrap raster r3">{blokken}</div></section>
<section class="sectie"><div class="wrap raster zij">
<div class="stapel"><div class="sectie-kop" style="margin:0"><div><h2>Zo plan je je taken in</h2><p>In drie stappen, helemaal via je telefoon.</p></div></div><div class="kaart" style="padding:8px 32px">{stappen}</div>
<div class="sectie-kop" style="margin:12px 0 0"><h2>Wat kun je doen?</h2></div>
<div class="raster r2"><div class="kaart"><span class="groot" style="font-size:26px">Kantinedienst</span><p class="tekst-2">Op zaterdag de kantine openen, achter de bar en de kassa staan en weer afsluiten.</p></div><div class="kaart"><span class="groot" style="font-size:26px">Kleedkamers schoonmaken</span><p class="tekst-2">De kleedkamers en toiletten netjes houden volgens de schoonmaakinstructie.</p></div></div>
<p class="tekst-2" style="margin:0">En meer: in de app zie je welke taken er openstaan.</p></div>
<div class="stapel"><div class="kaart"><span class="label">Handleidingen</span><span class="groot" style="margin:6px 0 8px">Downloads</span>{docs}</div>
<div class="geel-kaart"><span class="groot">Liever afkopen?</span><p style="margin:10px 0 16px">Voor €100 per jaar ben je klaar met je vrijwilligerspunten. Laat het weten aan de ledenadministratie.</p><a class="btn" style="background:var(--navy);color:#fff" href="mailto:ledenadministratie@dvsa.nl?subject=Vrijwilligerstaken%20afkopen">Mail de ledenadministratie</a></div></div>
</div></section>
<section class="sectie"><div class="wrap"><div class="blok-navy"><div><h2>Meer doen dan 10 uur?</h2><p>De club zoekt altijd mensen voor een vaste rol, zoals in een commissie of als leider van een team. Heb je zin om meer te betekenen, mail ons dan.</p></div><a class="btn btn-geel btn-groot" href="mailto:info@dvsa.nl?subject=Vaste%20vrijwilliger">Ik wil helpen</a></div></div></section>'''.format(blokken=blokken, stappen=stappen, docs=docs)
    schrijf('/vrijwilligers/', layout('Vrijwilligers – DVSA', inhoud, 'Club', 'DVSA zoekt vrijwilligers! Bekijk de openstaande vacatures en help mee op De Burgwal.', afbeelding='/img/deel/vacature-alert.jpg'))
    for v in VACATURES:
        mail = v.get('contact') or 'info@dvsa.nl'
        feiten = ''.join('<div class="kantine-rij"><span>%s</span><b>%s</b></div>' % (k, e(v[x])) for k, x in (('Soort', 'soort'), ('Tijd', 'uren'), ('Waar', 'plek')) if v.get(x))
        inhoud = '''<section class="hero"><div class="wrap"><div><div class="kruimel"><a href="/club/">Club</a><span>›</span><a href="/vrijwilligers/#vacatures">Vrijwilligers</a><span>›</span><span>Vacature</span></div><h1 class="vac-h1">{tk}</h1><p>{k}</p></div></div></section>
<section class="sectie"><div class="wrap raster zij"><article class="kaart artikel">{body}</article>
<aside class="stapel"><div class="geel-kaart"><span class="label">Vacature</span><span class="groot" style="margin:6px 0 10px;overflow-wrap:break-word">{tk}</span>{feiten}<a class="btn" style="background:var(--navy);color:#fff;margin-top:18px" href="mailto:{m}?subject={onderwerp}">Ik heb interesse</a></div>
<a class="link" href="/vrijwilligers/#vacatures">← Alle vacatures</a></aside></div></section>'''.format(
            t=e(v['titel']), tk=re.sub(r'(?<=\w)(commissie|administratie)', r'&shy;\1', e(v['titel'])), k=e(v.get('kort', '')), body=markdown(v['body']), feiten=feiten, m=e(mail),
            onderwerp=('Vacature ' + v['titel']).replace(' ', '%20'))
        schrijf(v['url'], layout('Vacature %s – DVSA' % v['titel'], inhoud, 'Club', v.get('kort', ''), afbeelding='/img/deel/vacature-alert.jpg'))


def niet_gevonden():
    inhoud = hero('Pagina niet gevonden', 'Deze pagina bestaat niet (meer). Misschien stond hij op de oude website. Kijk in het menu of ga terug naar de homepage.', '<a class="btn btn-geel btn-groot" href="/">Naar de homepage</a>')
    schrijf('404.html', layout('Pagina niet gevonden – DVSA', inhoud))


def redirects():
    vast = [('/adres-route', '/contact/'), ('/club_aanmelden', '/lid-worden/'), ('/lidmaatschap-contributie', '/lid-worden/'),
            ('/programma', '/wedstrijden/'), ('/uitslagen', '/wedstrijden/#uitslagen'), ('/standen', '/nieuws/'),
            ('/vereniging', '/club/'), ('/accomodatie', '/club/'), ('/bestuursvergaderingen', '/club/'), ('/verantwoording-leden-maart-mei', '/club/'),
            ('/bestuursvergadering-9-04-2025', '/club/'), ('/samenwerking-rac-fc-utrecht', '/club/'), ('/demo-max', '/'), ('/tifo-dvsa-supportersclub', '/club/'), ('/test-pagina', '/nieuws/'),
            ('/verslagen-dvsa-1', '/nieuws/'), ('/verslagen-jo-13-1-jm', '/nieuws/'), ('/minis-kabouters-ve-zaterdag-gemengd', '/lid-worden/#kabouters')]
    for p in PAGINAS:
        if p.get('oud_adres'):
            vast.append((p['oud_adres'], p['url']))
    # nooit een regel die naar zichzelf wijst (voorkomt een doorverwijslus)
    vast = [(a, b) for a, b in vast if a.rstrip('/') != b.split('#')[0].rstrip('/')]
    for n in NIEUWS:
        if n.get('oud_adres'):
            vast.append((n['oud_adres'], n['url']))
    regels = ['# Oude adressen van de WordPress/Sportlink-site naar de nieuwe pagina\'s'] + ['%s %s 301' % (a, b) for a, b in vast]
    regels.append('/dvsa-* /teams/ 301')
    regels.append('/st-dvsa-* /teams/ 301')
    open(os.path.join(DIST, '_redirects'), 'w').write('\n'.join(regels) + '\n')


def main():
    if os.path.exists(DIST):
        shutil.rmtree(DIST)
    shutil.copytree(os.path.join(ROOT, 'static'), DIST)
    os.makedirs(os.path.join(DIST, 'data'), exist_ok=True)
    shutil.copy(os.path.join(CONTENT, 'teamfotos.json'), os.path.join(DIST, 'data', 'teamfotos.json'))
    verslagen = []
    for n in NIEUWS:
        if n.get('uitslag') and n['uitslag'].count('|') == 2:
            th, sc, ui = [x.strip() for x in n['uitslag'].split('|')]
            verslagen.append({'thuis': th, 'uit': ui, 'score': sc, 'datum': str(n['date']), 'url': n['url'], 'titel': n['titel'], 'categorie': n.get('categorie', '')})
    json.dump(verslagen, open(os.path.join(DIST, 'data', 'verslagen.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    # verslagen per team: via 'team:' in het bericht of de teamnamen in 'uitslag:'
    teamverslagen = []
    for n in NIEUWS:
        tms = [t.strip() for t in str(n.get('team') or '').split(',') if t.strip()]
        if n.get('uitslag') and n['uitslag'].count('|') == 2:
            th, sc, ui = [x.strip() for x in n['uitslag'].split('|')]
            tms += [th, ui]
        if tms:
            teamverslagen.append({'teams': tms, 'datum': datum_nl(n['date']), 'url': n['url'], 'titel': n['titel'], 'intro': n.get('intro', '')})
    json.dump(teamverslagen, open(os.path.join(DIST, 'data', 'teamverslagen.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    home(); nieuws_paginas(); wedstrijden(); teams(); dc_dvsa(); club(); sponsoren(); contact(); lid_worden(); vrijwilligers(); niet_gevonden(); redirects()
    n = sum(1 for _, _, fs in os.walk(DIST) for f in fs if f.endswith('.html'))
    print('Klaar: %d pagina\'s in dist/' % n)


if __name__ == '__main__':
    main()
