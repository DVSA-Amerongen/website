// Menu, carrousel, tabbladen en nieuwsfilter
(function () {
  // tijdelijke banners verbergen na hun einddatum
  var vandaag = new Date().toISOString().slice(0, 10);
  document.querySelectorAll('[data-tot]').forEach(function (b) { if (b.dataset.tot && b.dataset.tot < vandaag) b.hidden = true; });

  // fotocarrousels in berichten
  document.querySelectorAll('[data-show]').forEach(function (show) {
    var imgs = show.querySelectorAll('.fotoshow-baan img'), teller = show.querySelector('.show-teller'), nu = 0;
    function toon(i) {
      nu = (i + imgs.length) % imgs.length;
      imgs.forEach(function (x, k) { x.classList.toggle('actief', k === nu); });
      if (teller) teller.textContent = (nu + 1) + ' / ' + imgs.length;
    }
    show.querySelector('.vorige').addEventListener('click', function () { toon(nu - 1); });
    show.querySelector('.volgende').addEventListener('click', function () { toon(nu + 1); });
    // vegen op telefoon
    var x0 = null;
    show.addEventListener('touchstart', function (ev) { x0 = ev.touches[0].clientX; }, { passive: true });
    show.addEventListener('touchend', function (ev) { if (x0 === null) return; var dx = ev.changedTouches[0].clientX - x0; if (Math.abs(dx) > 40) toon(nu + (dx < 0 ? 1 : -1)); x0 = null; });
  });

  // Facebook-tijdlijn pas laden na een klik (privacy)
  document.querySelectorAll('[data-fb-pagina]').forEach(function (vak) {
    var knop = vak.querySelector('button');
    if (!knop) return;
    knop.addEventListener('click', function () {
      // smaller dan de kaart, zodat de foto's in de berichten niet te groot worden
      var breed = Math.max(220, Math.min(380, Math.floor(vak.clientWidth)));
      var hoog = 560;
      var src = 'https://www.facebook.com/plugins/page.php?href=' + encodeURIComponent(vak.dataset.fbPagina) +
        '&tabs=timeline&width=' + breed + '&height=' + hoog +
        '&small_header=true&hide_cover=true&show_facepile=false&adapt_container_width=false&lazy=true&locale=nl_NL';
      var f = document.createElement('iframe');
      f.src = src; f.title = 'Facebook-berichten van DVSA';
      f.width = breed; f.height = hoog;
      f.setAttribute('allow', 'encrypted-media'); f.setAttribute('scrolling', 'no');
      f.style.cssText = 'border:0;overflow:hidden;display:block;margin:0 auto;max-width:100%;border-radius:12px;background:#fff';
      vak.innerHTML = ''; vak.appendChild(f);
      vak.classList.add('geladen');
    });
  });

  // mobiel menu
  var knop = document.querySelector('.menuknop');
  var nav = document.getElementById('hoofdmenu');
  if (knop && nav) {
    knop.addEventListener('click', function () {
      var open = nav.classList.toggle('open');
      knop.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
  }

  // carrousel
  var car = document.querySelector('.carrousel');
  if (car) {
    var dias = car.querySelectorAll('.dia');
    var stippen = car.querySelectorAll('.stippen button');
    var nu = 0, timer;
    function toon(i) {
      nu = (i + dias.length) % dias.length;
      dias.forEach(function (d, k) { d.classList.toggle('actief', k === nu); d.setAttribute('aria-hidden', k === nu ? 'false' : 'true'); });
      stippen.forEach(function (s, k) { s.setAttribute('aria-current', k === nu ? 'true' : 'false'); });
    }
    function stop() { clearInterval(timer); }
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!reduce) timer = setInterval(function () { toon(nu + 1); }, 6000);
    car.querySelector('.vorige').addEventListener('click', function () { stop(); toon(nu - 1); });
    car.querySelector('.volgende').addEventListener('click', function () { stop(); toon(nu + 1); });
    stippen.forEach(function (s, k) { s.addEventListener('click', function () { stop(); toon(k); }); });
    toon(0);
  }

  // tabbladen
  document.querySelectorAll('[role=tablist]').forEach(function (lijst) {
    var tabs = lijst.querySelectorAll('[role=tab]');
    tabs.forEach(function (tab) {
      tab.addEventListener('click', function () {
        tabs.forEach(function (t) {
          var sel = t === tab;
          t.setAttribute('aria-selected', sel ? 'true' : 'false');
          document.getElementById(t.getAttribute('aria-controls')).hidden = !sel;
        });
        if (history.replaceState) history.replaceState(null, '', '#' + tab.dataset.naam);
      });
    });
    var hash = location.hash.slice(1);
    if (hash) { var t = lijst.querySelector('[data-naam="' + hash + '"]'); if (t) t.click(); }
  });

  // nieuwsfilter
  var filter = document.querySelector('[data-nieuwsfilter]');
  if (filter) {
    var kaarten = document.querySelectorAll('[data-cat]');
    var leeg = document.getElementById('nieuws-leeg');
    var teller = document.getElementById('nieuws-teller');
    filter.querySelectorAll('button').forEach(function (b) {
      b.addEventListener('click', function () {
        var cat = b.dataset.filter, n = 0;
        filter.querySelectorAll('button').forEach(function (x) { x.setAttribute('aria-selected', x === b ? 'true' : 'false'); });
        kaarten.forEach(function (k) { var ok = cat === 'Alles' || k.dataset.cat === cat; k.hidden = !ok; if (ok) n++; });
        leeg.hidden = n > 0;
        teller.textContent = n === 1 ? '1 bericht' : n + ' berichten';
      });
    });
    // /nieuws/#dvsa-1 opent direct met dat filter
    var h = location.hash.slice(1);
    if (h) filter.querySelectorAll('button').forEach(function (b) { if (b.dataset.filter.toLowerCase().replace(/[^a-z0-9]+/g, '-') === h) b.click(); });
  }
})();

// Stand DC DVSA uit TeamBeheer (via /api/dbmn-stand), wordt elk uur ververst
(function () {
  var el = document.querySelector('[data-dbmn-stand]');
  if (!el) return;
  function esc(t) { return String(t == null ? '' : t).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  fetch('/api/dbmn-stand').then(function (r) { if (!r.ok) throw new Error(); return r.json(); }).then(function (d) {
    if (!d.stand || !d.stand.length) throw new Error();
    var s = document.querySelector('[data-veld=dbmn-seizoen]');
    if (s && d.seizoen) s.textContent = 'Seizoen 20' + d.seizoen.replace('-', '/20');
    var eigen = (el.dataset.team || '').toLowerCase();
    el.innerHTML = '<div class="rij dbmn-rij rijkop"><span>#</span><span>Team</span><span>W</span><span>P</span><span>Gem.</span></div>' + d.stand.map(function (r) {
      var mijn = r.team.toLowerCase() === eigen;
      return '<div class="rij dbmn-rij' + (mijn ? ' eigen' : '') + (r.status ? ' st-' + r.status : '') + '"><span>' + esc(r.positie) + '</span><span>' + esc(r.team) + '</span><span>' + esc(r.gespeeld) + '</span><span style="font-weight:700">' + esc(r.punten) + '</span><span>' + esc(String(r.gemiddeld).replace('.', ',')) + '</span></div>';
    }).join('');
  }).catch(function () {
    el.innerHTML = '<p class="laden">De stand is even niet beschikbaar. Bekijk hem op <a class="link" href="https://www.dbmn.nl/competitie/" target="_blank" rel="noopener">dbmn.nl</a>.</p>';
  });
})();

// Mailadressen staan gecodeerd in de HTML (tegen spambots); hier worden ze weer leesbaar en klikbaar
(function () {
  function ontcijfer(c) { try { return atob(c).split('').reverse().join(''); } catch (e) { return ''; } }
  document.querySelectorAll('[data-m]').forEach(function (el) {
    var adres = ontcijfer(el.getAttribute('data-m'));
    if (!adres) return;
    if (el.tagName === 'A') {
      var q = el.getAttribute('data-q');
      el.setAttribute('href', 'mailto:' + adres + (q ? '?' + q : ''));
    } else {
      el.textContent = adres;
    }
  });
})();

// Vuurwerk bij het openen van een pagina (aan te zetten via de melding in het beheerscherm, met einddatum)
(function () {
  var tot = document.body.getAttribute('data-vuurwerk-tot');
  if (tot === null) return;
  var vandaag = new Date().toISOString().slice(0, 10);
  if (tot && vandaag > tot) return;
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  var c = document.createElement('canvas'), x = c.getContext('2d');
  if (!x) return;
  c.setAttribute('aria-hidden', 'true');
  c.style.cssText = 'position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:9999';
  document.body.appendChild(c);
  var dpr = Math.min(window.devicePixelRatio || 1, 2), W, H, S;
  function maat() { W = innerWidth; H = innerHeight; S = Math.max(0.6, Math.min(W, H) / 700); c.width = W * dpr; c.height = H * dpr; x.setTransform(dpr, 0, 0, dpr, 0, 0); }
  maat(); addEventListener('resize', maat);
  var kleuren = ['#FFD21F', '#ffffff', '#4DA3FF', '#FFD21F', '#FF8A3D', '#9AD1FF', '#FFE680'];
  var pijlen = [], vonken = [], DUUR = 3800, EIND = 5600, begin = null, vorige = null, volgende = 0;
  function lanceer() {
    var doelY = H * (0.12 + Math.random() * 0.33);
    pijlen.push({ x: W * (0.1 + Math.random() * 0.8), y: H + 10, doelY: doelY, v: (H - doelY) / 0.75, kleur: kleuren[Math.floor(Math.random() * kleuren.length)] });
  }
  function knal(p) {
    var n = 90 + Math.floor(Math.random() * 50), snel = (150 + Math.random() * 110) * S, ring = Math.random() < 0.35;
    for (var i = 0; i < n; i++) {
      var a = (i / n) * Math.PI * 2 + Math.random() * 0.08, v = snel * (ring ? 0.95 + Math.random() * 0.1 : 0.35 + Math.random() * 0.7);
      vonken.push({ x: p.x, y: p.y, px: p.x, py: p.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, leven: 1, duur: 1.2 + Math.random() * 0.8, kleur: Math.random() < 0.18 ? '#ffffff' : p.kleur });
    }
  }
  function stap(nu) {
    if (begin === null) { begin = vorige = nu; }
    var dt = Math.min(0.05, (nu - vorige) / 1000), t = nu - begin; vorige = nu;
    // donkere sluier: maakt het vuurwerk zichtbaar, vervaagt aan het eind
    var sluier = t < 400 ? t / 400 : t > EIND - 900 ? Math.max(0, (EIND - t) / 900) : 1;
    x.clearRect(0, 0, W, H);
    x.fillStyle = 'rgba(14,26,51,' + (0.5 * sluier) + ')'; x.fillRect(0, 0, W, H);
    x.globalCompositeOperation = 'lighter';
    if (t < DUUR && t >= volgende) { lanceer(); if (Math.random() < 0.6) lanceer(); volgende = t + 220 + Math.random() * 300; }
    pijlen = pijlen.filter(function (p) {
      p.y -= p.v * dt;
      x.globalAlpha = 0.9; x.fillStyle = p.kleur; x.beginPath(); x.arc(p.x, p.y, 2.4 * S, 0, 7); x.fill();
      x.globalAlpha = 0.3; x.fillRect(p.x - 1, p.y, 2, 26 * S);
      if (p.y <= p.doelY) { knal(p); return false; }
      return true;
    });
    vonken = vonken.filter(function (v) {
      v.px = v.x; v.py = v.y;
      var rem = Math.pow(0.35, dt);
      v.vx *= rem; v.vy = v.vy * rem + 90 * S * dt;
      v.x += v.vx * dt; v.y += v.vy * dt; v.leven -= dt / v.duur;
      if (v.leven <= 0) return false;
      x.globalAlpha = Math.min(1, v.leven * 1.4) * sluier;
      x.strokeStyle = v.kleur; x.lineWidth = (1.6 + v.leven * 2.6) * S; x.lineCap = 'round';
      x.beginPath(); x.moveTo(v.px, v.py); x.lineTo(v.x, v.y); x.stroke();
      return true;
    });
    x.globalAlpha = 1; x.globalCompositeOperation = 'source-over';
    if (t < EIND) requestAnimationFrame(stap); else c.remove();
  }
  requestAnimationFrame(stap);
})();
