/* =====================================================================
   Motion engine — GSAP + ScrollTrigger + Lenis, driven by data-attributes
   ---------------------------------------------------------------------
   data-split            headline: words rise from a mask
   data-reveal / .reveal  fade-up on enter (batched)
   data-clip             image wipes in (clip-path) with a slow zoom-out
   data-parallax="0.15"  element drifts at a different scroll speed
   data-highlight        paragraph words light up as you scroll
   data-hscroll          section pins, its [data-track] scrolls sideways
   data-stack            children stack (sticky cards that scale away)
   data-velocity         marquee skews with scroll velocity
   data-magnetic         element is pulled toward the pointer
   data-tilt             3D tilt on hover
   data-cursor="View"    custom cursor shows a label
   data-count="123"      number counts up on enter
   data-progress="64"    bar fills to % on enter
   ===================================================================== */
(() => {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const fine = matchMedia('(pointer: fine)').matches;
  const desktop = matchMedia('(min-width: 1024px)');
  const html = document.documentElement;
  const hasGSAP = typeof window.gsap !== 'undefined';

  /* ---------- static fallback ---------- */
  const showAll = () => {
    html.classList.remove('motion-pending'); html.classList.add('motion-off');
    $$('.reveal').forEach(e => e.classList.add('in'));
    $$('[data-count]').forEach(e => e.textContent = (+e.dataset.count).toLocaleString('en-IN'));
    $$('[data-progress]').forEach(e => e.style.width = e.dataset.progress + '%');
    const pl = $('#preloader'); pl && pl.remove();
    const pt = $('#pt'); pt && (pt.style.display = 'none');
  };
  if (reduce || !hasGSAP) { showAll(); return; }

  gsap.registerPlugin(ScrollTrigger);
  html.classList.remove('motion-pending'); html.classList.add('motion-on');

  /* ---------- smooth scroll ---------- */
  let lenis = null;
  if (window.Lenis && fine) {
    lenis = new Lenis({ duration: 1.15, easing: t => Math.min(1, 1.001 - Math.pow(2, -10 * t)), smoothWheel: true });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(t => lenis.raf(t * 1000));
    gsap.ticker.lagSmoothing(0);
    window.lenis = lenis;
    // anchor links glide
    document.addEventListener('click', e => {
      const a = e.target.closest('a[href^="#"], a[href*="/#"]');
      if (!a) return;
      const url = new URL(a.href, location.href);
      if (url.pathname !== location.pathname || !url.hash) return;
      const t = document.getElementById(url.hash.slice(1));
      if (t) { e.preventDefault(); lenis.scrollTo(t, { offset: -90 }); history.replaceState(null, '', url.hash); }
    });
    // let inner scrollers / maps scroll natively
    $$('[data-lenis-prevent], .leaflet-container, .no-scrollbar').forEach(el => el.setAttribute('data-lenis-prevent', ''));
  }

  /* ---------- split text ---------- */
  const split = el => {
    if (el.dataset.splitDone) return $$('.w > span', el);
    const walk = node => {
      [...node.childNodes].forEach(n => {
        if (n.nodeType === 3) {
          const frag = document.createDocumentFragment();
          n.textContent.split(/(\s+)/).forEach(part => {
            if (!part) return;
            if (/^\s+$/.test(part)) { frag.appendChild(document.createTextNode(' ')); return; }
            const w = document.createElement('span'); w.className = 'w';
            const i = document.createElement('span'); i.textContent = part; w.appendChild(i); frag.appendChild(w);
          });
          n.replaceWith(frag);
        } else if (n.nodeType === 1 && !n.classList.contains('w')) walk(n);
      });
    };
    walk(el); el.dataset.splitDone = 1;
    return $$('.w > span', el);
  };

  /* ---------- page intro: preloader then hero ---------- */
  const heroIntro = () => {
    const tl = gsap.timeline({ defaults: { ease: 'expo.out' } });
    const hero = $('[data-hero]');
    if (hero) {
      tl.from('[data-hero-media]', { scale: 1.25, duration: 2.2, ease: 'power3.out' }, 0)
        .from('[data-hero] [data-split] .w > span', { yPercent: 115, rotate: 4, duration: 1.3, stagger: .06 }, .15)
        .from('[data-hero-fade]', { y: 30, autoAlpha: 0, duration: 1.1, stagger: .1 }, .55)
        .from('#hdr', { y: -40, autoAlpha: 0, duration: 1 }, .4);
    }
    return tl;
  };
  $$('[data-hero] [data-split]').forEach(split);

  const pl = $('#preloader');
  const firstVisit = !sessionStorage.getItem('dpe-seen');
  if (pl && firstVisit) {
    sessionStorage.setItem('dpe-seen', 1);
    lenis && lenis.stop();
    const num = $('#plNum', pl), obj = { v: 0 };
    gsap.timeline({ onComplete: () => { pl.remove(); lenis && lenis.start(); } })
      .from('#plLogo', { y: 30, autoAlpha: 0, duration: .8, ease: 'expo.out' })
      .to(obj, { v: 100, duration: 1.4, ease: 'power2.inOut', onUpdate: () => num.textContent = Math.round(obj.v) }, '<')
      .to('#plBar', { scaleX: 1, duration: 1.4, ease: 'power2.inOut' }, '<')
      .to('#plInner', { y: -40, autoAlpha: 0, duration: .5, ease: 'power2.in' })
      .to(pl, { yPercent: -100, duration: 1.1, ease: 'expo.inOut' }, '-=.1')
      .add(heroIntro(), '-=.75');
  } else {
    pl && pl.remove();
    heroIntro();
  }

  /* ---------- page-transition curtain ---------- */
  const pt = $('#pt');
  if (pt) {
    gsap.set(pt, { scaleY: 1, transformOrigin: 'top' });
    gsap.to(pt, { scaleY: 0, duration: .9, ease: 'expo.inOut', delay: .05 });
    document.addEventListener('click', e => {
      const a = e.target.closest('a[href]');
      if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
      if (a.target === '_blank' || a.hasAttribute('download') || a.dataset.noTransition !== undefined) return;
      const url = new URL(a.href, location.href);
      if (url.origin !== location.origin || url.pathname.startsWith('/portal') || url.pathname.startsWith('/media')) return;
      if (url.pathname === location.pathname && url.search === location.search) return;
      e.preventDefault();
      gsap.set(pt, { transformOrigin: 'bottom' });
      gsap.to(pt, { scaleY: 1, duration: .6, ease: 'expo.inOut', onComplete: () => location.assign(url.href) });
    });
    addEventListener('pageshow', e => { if (e.persisted) gsap.set(pt, { scaleY: 0 }); });
  }

  /* ---------- scroll progress + headroom header ---------- */
  const bar = $('#scrollBar');
  bar && gsap.to(bar, { scaleX: 1, ease: 'none', scrollTrigger: { start: 0, end: 'max', scrub: .3 } });
  const hdr = $('#hdr');
  if (hdr) {
    let lastDir = 0;
    ScrollTrigger.create({
      start: 120, end: 'max',
      onUpdate: self => {
        if (self.direction !== lastDir) { lastDir = self.direction; gsap.to(hdr, { yPercent: self.direction === 1 ? -100 : 0, duration: .45, ease: 'power3.out' }); }
      },
      onLeaveBack: () => gsap.to(hdr, { yPercent: 0, duration: .3 })
    });
  }

  /* ---------- headlines ---------- */
  $$('[data-split]').forEach(el => {
    if (el.closest('[data-hero]')) return;
    const words = split(el);
    gsap.from(words, { yPercent: 115, rotate: 3, duration: 1.1, ease: 'expo.out', stagger: .045,
      scrollTrigger: { trigger: el, start: 'top 85%' } });
  });

  /* ---------- side slide-in: children glide in one after another ---------- */
  $$('[data-slide]').forEach(wrap => {
    const kids = $$(':scope > *', wrap);
    const fromX = wrap.dataset.slide === 'left' ? -140 : 140;
    kids.forEach(k => k.classList.remove('reveal'));
    gsap.set(kids, { x: fromX, autoAlpha: 0, rotate: fromX > 0 ? 3 : -3, scale: .94 });
    ScrollTrigger.batch(kids, {
      start: 'top 90%',
      onEnter: els => gsap.to(els, { x: 0, autoAlpha: 1, rotate: 0, scale: 1, duration: 1.3, ease: 'expo.out', stagger: .16, overwrite: true }),
    });
  });

  /* ---------- reveal batch ---------- */
  gsap.set('.reveal, [data-reveal]', { autoAlpha: 0, y: 40 });
  ScrollTrigger.batch('.reveal, [data-reveal]', {
    start: 'top 88%',
    onEnter: els => gsap.to(els, { autoAlpha: 1, y: 0, duration: 1, ease: 'expo.out', stagger: .09, overwrite: true }),
  });

  /* ---------- clip-path image reveals ---------- */
  $$('[data-clip]').forEach(el => {
    const img = el.querySelector('img');
    const dir = el.dataset.clip || 'up';
    const from = { up: 'inset(100% 0% 0% 0%)', left: 'inset(0% 100% 0% 0%)', right: 'inset(0% 0% 0% 100%)', center: 'inset(18% 18% 18% 18% round 40px)' }[dir];
    const tl = gsap.timeline({ scrollTrigger: { trigger: el, start: 'top 85%' } });
    tl.fromTo(el, { clipPath: from }, { clipPath: 'inset(0% 0% 0% 0% round 0px)', duration: 1.4, ease: 'expo.inOut' });
    img && tl.from(img, { scale: 1.35, duration: 1.8, ease: 'expo.out' }, 0);
  });

  /* ---------- parallax ---------- */
  $$('[data-parallax]').forEach(el => {
    const speed = parseFloat(el.dataset.parallax) || .15;
    gsap.fromTo(el, { yPercent: -speed * 100 }, { yPercent: speed * 100, ease: 'none',
      scrollTrigger: { trigger: el.parentElement, start: 'top bottom', end: 'bottom top', scrub: true } });
  });

  /* ---------- hero: window shrink + content drift on scroll ---------- */
  const heroFrame = $('[data-hero-frame]');
  if (heroFrame) {
    gsap.to(heroFrame, { clipPath: 'inset(0% 2.5% 6% 2.5% round 36px)', ease: 'none',
      scrollTrigger: { trigger: heroFrame, start: 'top top', end: 'bottom top', scrub: true } });
    gsap.to('[data-hero-content]', { yPercent: -18, autoAlpha: .2, ease: 'none',
      scrollTrigger: { trigger: heroFrame, start: 'top top', end: 'bottom top', scrub: true } });
  }

  /* ---------- scroll-highlight paragraph ---------- */
  $$('[data-highlight]').forEach(el => {
    const words = split(el);
    gsap.set(words, { opacity: .14 });
    gsap.to(words, { opacity: 1, stagger: .1, ease: 'none',
      scrollTrigger: { trigger: el, start: 'top 78%', end: 'bottom 45%', scrub: true } });
  });

  /* ---------- counters + progress bars ---------- */
  $$('[data-count]').forEach(el => {
    const end = +el.dataset.count, o = { v: 0 };
    ScrollTrigger.create({ trigger: el, start: 'top 92%', once: true,
      onEnter: () => gsap.to(o, { v: end, duration: 2, ease: 'power3.out', onUpdate: () => el.textContent = Math.round(o.v).toLocaleString('en-IN') }) });
  });
  $$('[data-progress]').forEach(el => gsap.fromTo(el, { width: '0%' }, { width: el.dataset.progress + '%', duration: 1.6, ease: 'expo.out',
    scrollTrigger: { trigger: el, start: 'top 92%' } }));

  /* ---------- pinned horizontal scroll ---------- */
  ScrollTrigger.matchMedia({
    '(min-width: 1024px)': () => {
      $$('[data-hscroll]').forEach(sec => {
        const track = $('[data-track]', sec), prog = $('[data-hprogress]', sec), idx = $('[data-hindex]', sec);
        if (!track) return;
        const dist = () => track.scrollWidth - sec.clientWidth + 80;
        const cards = $$(':scope > *', track);
        const tween = gsap.to(track, { x: () => -dist(), ease: 'none',
          scrollTrigger: { trigger: sec, pin: true, start: 'top top', end: () => '+=' + dist(), scrub: 1, invalidateOnRefresh: true, anticipatePin: 1,
            onUpdate: self => { prog && gsap.set(prog, { scaleX: self.progress }); idx && (idx.textContent = String(Math.min(cards.length, Math.floor(self.progress * cards.length) + 1)).padStart(2, '0')); } } });
        cards.forEach(c => { const im = c.querySelector('img'); im && gsap.fromTo(im, { xPercent: 8 }, { xPercent: -8, ease: 'none',
          scrollTrigger: { trigger: c, containerAnimation: tween, start: 'left right', end: 'right left', scrub: true } }); });
      });
    }
  });

  /* ---------- stacking cards ---------- */
  ScrollTrigger.matchMedia({
    '(min-width: 768px)': () => {
      $$('[data-stack]').forEach(wrap => {
        const cards = $$('[data-stack-card]', wrap);
        cards.forEach((c, i) => {
          if (i === cards.length - 1) return;
          gsap.to(c, { scale: .9 + i * .02, filter: 'brightness(.75)', ease: 'none',
            scrollTrigger: { trigger: cards[i + 1], start: 'top bottom', end: 'top 25%', scrub: true } });
        });
      });
    }
  });

  /* ---------- velocity marquee ---------- */
  $$('[data-velocity]').forEach(row => {
    const inner = row.firstElementChild;
    const dir = row.dataset.velocity === 'reverse' ? 1 : -1;
    const loop = dir === -1
      ? gsap.to(inner, { xPercent: -50, ease: 'none', duration: 38, repeat: -1 })
      : gsap.fromTo(inner, { xPercent: -50 }, { xPercent: 0, ease: 'none', duration: 38, repeat: -1 });
    const skew = gsap.quickTo(inner, 'skewX', { duration: .5, ease: 'power3' });
    ScrollTrigger.create({ onUpdate: s => { const v = gsap.utils.clamp(-14, 14, s.getVelocity() / -220); skew(v); loop.timeScale(1 + Math.abs(v) / 3); } });
  });

  /* ---------- cursor, magnetic, tilt (desktop pointer only) ---------- */
  if (fine) {
    const cur = $('#cursor'), dot = $('#cursorDot'), label = $('#cursorLabel');
    if (cur) {
      const xTo = gsap.quickTo(cur, 'x', { duration: .45, ease: 'power3' }), yTo = gsap.quickTo(cur, 'y', { duration: .45, ease: 'power3' });
      const dx = gsap.quickTo(dot, 'x', { duration: .08 }), dy = gsap.quickTo(dot, 'y', { duration: .08 });
      addEventListener('pointermove', e => { xTo(e.clientX); yTo(e.clientY); dx(e.clientX); dy(e.clientY); html.classList.add('cursor-on'); });
      document.addEventListener('pointerleave', () => html.classList.remove('cursor-on'));
      document.addEventListener('pointerover', e => {
        const t = e.target.closest('[data-cursor], a, button, input, select, textarea, label');
        cur.classList.toggle('is-link', !!t);
        const lab = t && t.dataset ? t.dataset.cursor : '';
        cur.classList.toggle('is-label', !!lab); label.textContent = lab || '';
        cur.classList.toggle('is-text', !!(t && /INPUT|TEXTAREA/.test(t.tagName)));
      });
      addEventListener('pointerdown', () => gsap.to(cur, { scale: .8, duration: .15 }));
      addEventListener('pointerup', () => gsap.to(cur, { scale: 1, duration: .3 }));
    }
    $$('[data-magnetic]').forEach(el => {
      const s = parseFloat(el.dataset.magnetic) || .35;
      const xT = gsap.quickTo(el, 'x', { duration: .6, ease: 'elastic.out(1,.4)' }), yT = gsap.quickTo(el, 'y', { duration: .6, ease: 'elastic.out(1,.4)' });
      el.addEventListener('pointermove', e => { const r = el.getBoundingClientRect(); xT((e.clientX - r.left - r.width / 2) * s); yT((e.clientY - r.top - r.height / 2) * s); });
      el.addEventListener('pointerleave', () => { xT(0); yT(0); });
    });
    $$('[data-tilt]').forEach(el => {
      gsap.set(el, { transformPerspective: 900 });
      const rx = gsap.quickTo(el, 'rotationX', { duration: .6, ease: 'power3' }), ry = gsap.quickTo(el, 'rotationY', { duration: .6, ease: 'power3' });
      el.addEventListener('pointermove', e => { const r = el.getBoundingClientRect(); ry(((e.clientX - r.left) / r.width - .5) * 8); rx(-((e.clientY - r.top) / r.height - .5) * 8); });
      el.addEventListener('pointerleave', () => { rx(0); ry(0); });
    });
  }

  /* ---------- footer wordmark ---------- */
  const wm = $('[data-wordmark]');
  wm && gsap.from(split(wm), { yPercent: 100, duration: 1.4, ease: 'expo.out', stagger: .05, scrollTrigger: { trigger: wm, start: 'top 95%' } });

  /* refresh after images/fonts settle */
  addEventListener('load', () => ScrollTrigger.refresh());
  document.fonts && document.fonts.ready.then(() => ScrollTrigger.refresh());
  window.Motion = { split, refresh: () => ScrollTrigger.refresh() };
})();
