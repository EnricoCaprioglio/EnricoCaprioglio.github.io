// Optional client-side filtering. Tag links work even without JavaScript.
for (const browser of document.querySelectorAll('.tag-browser')) {
  const controls = browser.querySelector('.tag-controls');
  const search = browser.querySelector('input');
  const status = browser.querySelector('.tag-status');
  const items = [...browser.querySelectorAll('[data-tag]')];
  controls.hidden = false;
  const filter = () => {
    const query = search.value.trim().replace(/^#+/, '').trim().toLowerCase();
    let count = 0;
    for (const item of items) {
      item.hidden = !item.dataset.tag.toLowerCase().includes(query);
      if (!item.hidden) count++;
    }
    status.textContent = count ? `${count} of ${items.length} tags` : 'No matching tags.';
  };
  search.addEventListener('input', filter);
  filter();
}
