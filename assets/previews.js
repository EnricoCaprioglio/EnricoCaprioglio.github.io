(() => {
  const card = document.createElement('aside');
  card.className = 'note-preview';
  card.hidden = true;
  document.body.append(card);
  let active;
  let timer;

  function hide() {
    clearTimeout(timer);
    card.hidden = true;
    active = null;
  }

  function scheduleHide() {
    clearTimeout(timer);
    timer = setTimeout(hide, 150);
  }

  function beside(point, size, limit) {
    const gap = 12;
    const margin = 8;
    const after = point + gap;
    const before = point - gap - size;
    const start = after + size <= limit - margin ? after : before;
    return Math.max(margin, Math.min(start, limit - margin - size));
  }

  function show(link, x, y) {
    clearTimeout(timer);
    if (link === active) return;
    active = link;
    card.replaceChildren(document.getElementById(link.dataset.preview).content.cloneNode(true));
    card.hidden = false;
    const viewport = document.documentElement;
    card.style.left = beside(x, card.offsetWidth, viewport.clientWidth) + 'px';
    card.style.top = beside(y, card.offsetHeight, viewport.clientHeight) + 'px';
  }

  for (const link of document.querySelectorAll('a[data-preview]')) {
    link.addEventListener('pointerenter', event => {
      if (event.pointerType === 'mouse') show(link, event.clientX, event.clientY);
    });
    link.addEventListener('pointerleave', scheduleHide);
    link.addEventListener('focus', () => {
      if (link.matches(':focus-visible')) {
        const rect = link.getBoundingClientRect();
        show(link, rect.left, rect.bottom);
      }
    });
    link.addEventListener('blur', hide);
  }
  card.addEventListener('pointerenter', () => clearTimeout(timer));
  card.addEventListener('pointerleave', scheduleHide);
  document.addEventListener('keydown', event => { if (event.key === 'Escape') hide(); });
  window.addEventListener('resize', hide);
  window.addEventListener('scroll', hide, { passive: true });
})();
