(() => {
  const key = 'luciole-palette';
  const root = document.documentElement;

  function apply(value) {
    if (value === 'macchiato' || value === 'linen') {
      root.dataset.theme = value;
    } else {
      delete root.dataset.theme;
    }
  }

  function restore() {
    try {
      const saved = localStorage.getItem(key);
      apply(saved === 'moss' ? 'macchiato' : saved);
    } catch {
      // The selector still works when the browser disables local storage.
    }
  }

  restore();
  document.addEventListener('DOMContentLoaded', () => {
    const picker = document.getElementById('palette');
    function sync() {
      picker.value = root.dataset.theme || 'simple';
    }
    sync();
    picker.closest('label').hidden = false;
    picker.addEventListener('change', () => {
      apply(picker.value);
      try {
        localStorage.setItem(key, picker.value);
      } catch {
        // Keep the selection for this page.
      }
    });
    window.addEventListener('pageshow', () => { restore(); sync(); });
    window.addEventListener('storage', event => {
      if (event.key === key || event.key === null) { restore(); sync(); }
    });
  });
})();
