/* Site features (works with or without the motion engine) */
(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const post = (url, body) => fetch(url, { method: 'POST', body, headers: { 'X-CSRFToken': window.CSRF, 'x-requested-with': 'fetch' } }).then(r => r.json());
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  /* ---------- header colour over dark hero ---------- */
  const hdr = $('#hdr'), nav = $('#navbar');
  if (hdr) {
    const paint = () => {
      const solid = hdr.dataset.transparent !== '1' || scrollY > 60;
      hdr.classList.toggle('text-white', !solid); hdr.classList.toggle('text-ink', solid);
      nav.classList.toggle('nav-solid', solid);
    };
    paint(); addEventListener('scroll', paint, { passive: true });
  }

  /* ---------- static fallback reveals (motion engine off) ---------- */
  if (document.documentElement.classList.contains('motion-off') || !window.gsap) {
    const io = new IntersectionObserver(es => es.forEach(e => e.isIntersecting && (e.target.classList.add('in'), io.unobserve(e.target))));
    $$('.reveal').forEach(el => io.observe(el));
  }

  /* ---------- mobile drawer ---------- */
  const drawer = $('#drawer'), mb = $('#menuBtn');
  const setDrawer = open => {
    drawer.classList.toggle('is-open', open); document.body.style.overflow = open ? 'hidden' : '';
    mb && mb.setAttribute('aria-expanded', open); window.lenis && (open ? lenis.stop() : lenis.start());
  };
  mb && mb.addEventListener('click', () => setDrawer(true));
  drawer && $$('[data-close]', drawer).forEach(b => b.addEventListener('click', () => setDrawer(false)));
  addEventListener('keydown', e => e.key === 'Escape' && drawer && setDrawer(false));

  /* ---------- toasts ---------- */
  setTimeout(() => $$('.toast').forEach(t => { t.style.transition = 'opacity .6s, transform .6s'; t.style.opacity = 0; t.style.transform = 'translateY(-10px)'; }), 6000);
  const toast = msg => {
    let box = $('#toasts'); if (!box) { box = document.createElement('div'); box.id = 'toasts'; box.className = 'fixed inset-x-0 top-24 z-[70] flex flex-col items-center gap-2 px-4 pointer-events-none'; document.body.appendChild(box); }
    const t = document.createElement('div'); t.className = 'toast rounded-full bg-ink px-5 py-3 text-sm text-cream shadow-lift animate-rise'; t.textContent = msg; box.appendChild(t);
    setTimeout(() => { t.style.transition = 'opacity .5s'; t.style.opacity = 0; setTimeout(() => t.remove(), 500); }, 2600);
  };

  /* ---------- category accordion hover ---------- */
  $$('[data-accordion]').forEach(acc => {
    const items = $$('[data-acc-item]', acc);
    const open = it => items.forEach(x => x.classList.toggle('is-open', x === it));
    items.forEach(it => { it.addEventListener('mouseenter', () => matchMedia('(min-width: 1024px)').matches && open(it)); it.addEventListener('focusin', () => open(it)); });
    acc.addEventListener('mouseleave', () => matchMedia('(min-width: 1024px)').matches && open(items[0]));
    open(items[0]);
  });

  /* ---------- hero banner crossfade ---------- */
  const slides = $$('.hero-slide');
  if (slides.length > 1) {
    let i = 0;
    const no = $('#slideNo'), barEl = $('#slideBar');
    const show = n => {
      i = (n + slides.length) % slides.length;
      slides.forEach((s, k) => s.classList.toggle('is-active', k === i));
      no && (no.textContent = String(i + 1).padStart(2, '0'));
      if (barEl) { barEl.style.transition = 'none'; barEl.style.transform = 'scaleX(0)'; requestAnimationFrame(() => { barEl.style.transition = 'transform 7s linear'; barEl.style.transform = 'scaleX(1)'; }); }
      clearTimeout(show.t); show.t = setTimeout(() => show(i + 1), 7000);
    };
    $('#nextSlide')?.addEventListener('click', () => show(i + 1));
    $('#prevSlide')?.addEventListener('click', () => show(i - 1));
    show(0);
  }

  /* ---------- horizontal scroller buttons (non-pinned) ---------- */
  $$('[data-scroll]').forEach(b => b.addEventListener('click', () => {
    const t = document.getElementById(b.dataset.target), card = t.firstElementChild;
    t.scrollBy({ left: (+b.dataset.scroll) * (card ? card.getBoundingClientRect().width + 24 : 400), behavior: 'smooth' });
  }));

  /* ---------- compare + save (heart) ---------- */
  const setBar = (bar, n) => bar && (bar.classList.toggle('is-hidden', !n));
  document.addEventListener('click', async e => {
    const c = e.target.closest('[data-compare]'), s = e.target.closest('[data-save]');
    if (!c && !s) return;
    e.preventDefault(); e.stopPropagation();
    if (c) {
      const j = await post(`/compare/toggle/${c.dataset.compare}/`);
      $$('[data-compare]').forEach(x => x.setAttribute('aria-pressed', j.ids.includes(+x.dataset.compare)));
      $$('[data-compare-label]').forEach(x => x.textContent = j.ids.includes(+x.dataset.compareLabel) ? 'Added to compare' : 'Add to compare');
      $('#compareCount') && ($('#compareCount').textContent = j.count); setBar($('#compareBar'), j.count);
      toast(j.added ? 'Added to compare' : 'Removed from compare');
    } else {
      const j = await post(`/saved/toggle/${s.dataset.save}/`);
      $$('[data-save]').forEach(x => x.setAttribute('aria-pressed', j.ids.includes(+x.dataset.save)));
      $$('[data-saved-count]').forEach(x => { x.textContent = j.count; x.classList.toggle('hidden', !j.count); });
      if (j.added && window.gsap) gsap.fromTo(s, { scale: .6 }, { scale: 1, duration: .6, ease: 'elastic.out(1,.4)' });
      toast(j.added ? 'Saved to your shortlist ♥' : 'Removed from saved');
    }
  });

  /* ---------- instant search suggestions ---------- */
  $$('[data-instant]').forEach(inp => {
    const box = document.getElementById(inp.dataset.instant); let t, idx = -1;
    const close = () => { box.classList.add('hidden'); idx = -1; };
    inp.addEventListener('input', () => {
      clearTimeout(t); const q = inp.value.trim(); if (q.length < 2) return close();
      t = setTimeout(async () => {
        const j = await fetch('/api/search/?q=' + encodeURIComponent(q)).then(r => r.json());
        let h = '';
        if (j.areas.length) h += '<div class="sg-h">Areas</div>' + j.areas.map(a => `<a class="sg-i" href="${a.url}"><span class="sg-ic">⌖</span><span class="flex-1">${esc(a.name)}</span><span class="text-xs text-ink/40">${a.n} listings</span></a>`).join('');
        if (j.properties.length) h += '<div class="sg-h">Properties</div>' + j.properties.map(p => `<a class="sg-i" href="${p.url}"><img src="${p.img}" alt="" class="h-10 w-14 rounded-md object-cover"><span class="min-w-0 flex-1"><span class="block truncate font-medium">${esc(p.title)}</span><span class="block truncate text-xs text-ink/45">${esc(p.loc)}</span></span><span class="font-display text-brass">${esc(p.price)}</span></a>`).join('');
        if (j.projects.length) h += '<div class="sg-h">Projects</div>' + j.projects.map(p => `<a class="sg-i" href="${p.url}"><span class="sg-ic">◆</span><span class="flex-1">${esc(p.name)}</span><span class="text-xs text-ink/40">${esc(p.dev)}</span></a>`).join('');
        box.innerHTML = h || `<div class="p-5 text-sm text-ink/50">No matches — press Enter to search “${esc(q)}”.</div>`;
        box.classList.remove('hidden');
      }, 180);
    });
    inp.addEventListener('keydown', e => {
      const items = $$('.sg-i', box); if (!items.length || box.classList.contains('hidden')) return;
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); idx = (idx + (e.key === 'ArrowDown' ? 1 : -1) + items.length) % items.length; items.forEach((x, k) => x.classList.toggle('is-active', k === idx)); }
      else if (e.key === 'Enter' && idx >= 0) { e.preventDefault(); location.href = items[idx].href; }
      else if (e.key === 'Escape') close();
    });
    document.addEventListener('click', e => !inp.parentElement.contains(e.target) && close());
  });

  /* ---------- listing tabs with animated filtering ---------- */
  $$('[data-filter-tabs]').forEach(tabs => {
    const grid = document.getElementById(tabs.dataset.filterTabs);
    $$('button', tabs).forEach(b => b.addEventListener('click', () => {
      $$('button', tabs).forEach(x => x.classList.toggle('is-active', x === b));
      const f = b.dataset.f, items = $$('[data-kind]', grid);
      const apply = () => items.forEach(it => it.classList.toggle('hidden', f !== 'all' && it.dataset.kind !== f));
      if (window.gsap) gsap.to(items, { autoAlpha: 0, y: 20, duration: .25, stagger: .02, onComplete: () => { apply(); gsap.fromTo(items.filter(i => !i.classList.contains('hidden')), { autoAlpha: 0, y: 30 }, { autoAlpha: 1, y: 0, duration: .6, ease: 'expo.out', stagger: .06 }); window.Motion && Motion.refresh(); } });
      else apply();
    }));
  });

  /* ---------- maps (Leaflet) ---------- */
  $$('[data-map]').forEach(async el => {
    if (!window.L) return;
    const map = L.map(el, { scrollWheelZoom: false, zoomControl: false, attributionControl: true }).setView([23.79, 90.41], 12);
    L.control.zoom({ position: 'bottomright' }).addTo(map);
    L.tileLayer('https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png', { maxZoom: 19, subdomains: 'abcd',
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions">CARTO</a>' }).addTo(map);
    el.addEventListener('click', () => map.scrollWheelZoom.enable(), { once: true });
    const single = el.dataset.lat && el.dataset.lng;
    if (single) {
      const ll = [+el.dataset.lat, +el.dataset.lng];
      L.marker(ll, { icon: L.divIcon({ className: '', html: '<div class="map-home"><span></span></div>', iconSize: [44, 44], iconAnchor: [22, 22] }) }).addTo(map);
      L.circle(ll, { radius: 700, color: '#a8743a', weight: 1, fillOpacity: .07 }).addTo(map);
      map.setView(ll, 14); return;
    }
    const j = await fetch('/api/map/?' + (el.dataset.map || '')).then(r => r.json());
    const fallback = el.dataset.fallbackLat && el.dataset.fallbackLng
      ? [+el.dataset.fallbackLat, +el.dataset.fallbackLng]
      : null;
    const list = el.dataset.list ? document.getElementById(el.dataset.list) : null;
    const markers = {}, bounds = [];
    j.results.filter(p => p.lat).forEach(p => {
      const m = L.marker([p.lat, p.lng], { icon: L.divIcon({ className: '', html: `<div class="map-pin" data-pin="${p.id}">${esc(p.price)}</div>`, iconSize: null }) }).addTo(map);
      m.bindPopup(`<a href="${p.url}" class="block w-60"><img src="${p.img}" alt="" class="h-32 w-full rounded-t-xl object-cover"><div class="p-3"><div class="text-[11px] font-semibold uppercase tracking-wider text-brass">${esc(p.cat)} · ${esc(p.purpose)}</div><div class="mt-0.5 font-display text-[17px] leading-snug text-ink">${esc(p.title)}</div><div class="mt-1 text-xs text-ink/55">${esc(p.loc)}</div><div class="mt-2 font-display text-lg text-brass">${esc(p.price)} <span class="text-xs text-ink/45">${esc(p.unit)}</span></div></div></a>`, { closeButton: false, offset: [0, -8], className: 'map-pop' });
      markers[p.id] = m; bounds.push([p.lat, p.lng]);
    });
    if (bounds.length) map.fitBounds(bounds, { padding: [50, 50], maxZoom: 14 });
    else if (fallback) {
      L.marker(fallback).addTo(map).bindPopup(el.dataset.fallbackLabel || 'Dhaka');
      map.setView(fallback, 12);
    }
    if (list) {
      list.innerHTML = j.results.map(p => `<a href="${p.url}" data-hover="${p.id}" class="map-item"><img src="${p.img}" alt="" loading="lazy" class="h-20 w-24 shrink-0 rounded-xl object-cover"><span class="min-w-0"><span class="block text-[11px] font-semibold uppercase tracking-wider text-brass">${esc(p.cat)}</span><span class="block truncate font-display text-[17px] text-ink">${esc(p.title)}</span><span class="block truncate text-xs text-ink/50">${esc(p.loc)}</span><span class="mt-1 block font-semibold text-ink">${esc(p.price)} <span class="text-xs font-normal text-ink/45">${esc(p.unit)}</span></span></span></a>`).join('') || '<p class="p-6 text-sm text-ink/50">No mapped listings match.</p>';
      $$('[data-hover]', list).forEach(a => {
        const pin = () => document.querySelector(`[data-pin="${a.dataset.hover}"]`);
        a.addEventListener('mouseenter', () => { pin()?.classList.add('is-hot'); markers[a.dataset.hover]?.setZIndexOffset(1000); });
        a.addEventListener('mouseleave', () => { pin()?.classList.remove('is-hot'); markers[a.dataset.hover]?.setZIndexOffset(0); });
      });
      const cnt = document.getElementById(el.dataset.list + 'Count'); cnt && (cnt.textContent = j.results.length);
    }
    setTimeout(() => map.invalidateSize(), 300);
    window.ScrollTrigger && ScrollTrigger.create({ trigger: el, start: 'top bottom', once: true, onEnter: () => { map.invalidateSize(); bounds.length && map.fitBounds(bounds, { padding: [50, 50], maxZoom: 14 }); } });
  });

  /* ---------- EMI calculator ---------- */
  $$('[data-emi]').forEach(emi => {
    const q = k => $(`[data-k="${k}"]`, emi), out = k => $(`[data-o="${k}"]`, emi);
    const tk = n => '৳ ' + Math.round(n).toLocaleString('en-IN');
    const short = n => n >= 1e7 ? `৳ ${(n / 1e7).toFixed(2).replace(/\.?0+$/, '')} Cr` : n >= 1e5 ? `৳ ${(n / 1e5).toFixed(1).replace(/\.0$/, '')} Lac` : tk(n);
    const f = { bdt: short, pct: v => v + '%', rate: v => (+v).toFixed(2) + '%', yrs: v => v + ' years' };
    const calc = () => {
      $$('input[type=range]', emi).forEach(i => { const o = out(i.dataset.k); o && (o.textContent = f[i.dataset.fmt](i.value)); const p = (i.value - i.min) / (i.max - i.min) * 100; i.style.setProperty('--p', p + '%'); });
      const P = +q('price').value * (1 - q('down').value / 100), r = q('rate').value / 1200, n = q('years').value * 12;
      const m = r ? P * r * Math.pow(1 + r, n) / (Math.pow(1 + r, n) - 1) : P / n, total = m * n, interest = total - P;
      out('emi').textContent = tk(m); out('P') && (out('P').textContent = short(P)); out('I') && (out('I').textContent = short(interest)); out('T') && (out('T').textContent = short(total));
      $('[data-bar="P"]', emi) && ($('[data-bar="P"]', emi).style.width = P / total * 100 + '%'); $('[data-bar="I"]', emi) && ($('[data-bar="I"]', emi).style.width = interest / total * 100 + '%');
    };
    $$('input', emi).forEach(i => i.addEventListener('input', calc)); calc();
  });

  /* ---------- subscribe (property alerts) ---------- */
  $$('[data-subscribe]').forEach(f => f.addEventListener('submit', async e => {
    e.preventDefault();
    const j = await post(f.action, new FormData(f));
    const msg = $('[data-sub-msg]', f);
    if (j.ok) { f.reset(); msg.textContent = '✓ You are on the list. We will alert you about matching properties.'; msg.className = 'mt-3 text-sm text-emerald-300'; }
    else { msg.textContent = 'Please enter a valid email address.'; msg.className = 'mt-3 text-sm text-red-300'; }
  }));

  /* ---------- tabs (detail page forms) ---------- */
  $$('[data-tabs]').forEach(w => {
    const btns = $$('[data-tab]', w), panes = $$('[data-pane]', w);
    const show = t => { btns.forEach(b => b.classList.toggle('is-active', b.dataset.tab === t)); panes.forEach(p => p.classList.toggle('hidden', p.dataset.pane !== t)); };
    btns.forEach(b => b.addEventListener('click', () => show(b.dataset.tab))); show(w.dataset.tabs || btns[0]?.dataset.tab);
  });

  /* ---------- gallery lightbox ---------- */
  const lb = $('#lightbox');
  if (lb) {
    const imgs = JSON.parse($('#galleryData').textContent); let k = 0;
    const big = $('#lbImg'), cnt = $('#lbCount');
    const open = n => { k = (n + imgs.length) % imgs.length; big.src = imgs[k]; cnt.textContent = `${k + 1} / ${imgs.length}`; lb.classList.remove('hidden'); lb.classList.add('flex'); document.body.style.overflow = 'hidden'; window.lenis && lenis.stop(); window.gsap && gsap.fromTo(big, { scale: .94, autoAlpha: 0 }, { scale: 1, autoAlpha: 1, duration: .5, ease: 'expo.out' }); };
    const close = () => { lb.classList.add('hidden'); lb.classList.remove('flex'); document.body.style.overflow = ''; window.lenis && lenis.start(); };
    $$('[data-gallery]').forEach(el => el.addEventListener('click', () => open(+el.dataset.gallery)));
    $('#lbPrev').onclick = () => open(k - 1); $('#lbNext').onclick = () => open(k + 1); $('#lbClose').onclick = close;
    lb.addEventListener('click', e => e.target === lb && close());
    addEventListener('keydown', e => { if (lb.classList.contains('hidden')) return; if (e.key === 'ArrowRight') open(k + 1); if (e.key === 'ArrowLeft') open(k - 1); if (e.key === 'Escape') close(); });
    let sx = 0; lb.addEventListener('touchstart', e => sx = e.touches[0].clientX, { passive: true });
    lb.addEventListener('touchend', e => { const dx = e.changedTouches[0].clientX - sx; if (Math.abs(dx) > 50) open(k + (dx < 0 ? 1 : -1)); });
  }

  /* ---------- share ---------- */
  $$('[data-share]').forEach(b => b.addEventListener('click', async () => {
    const data = { title: document.title, url: location.href };
    if (navigator.share) { try { await navigator.share(data); } catch (_) { } } else { await navigator.clipboard.writeText(location.href); toast('Link copied'); }
  }));
})();
