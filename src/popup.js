/** Browser-action popup: settings + a quick emoji search that copies on click. */
(() => {
  'use strict';

  const DEFAULTS = {
    enabled: true,
    autoReplace: true,
    suggest: true,
    enterToAccept: true,
    minChars: 2,
    maxResults: 8,
    disabledSites: [],
  };

  const LIST = (self.EMOJI_PAIRS || []).map(([code, emoji], rank) => ({ code, emoji, rank }));
  const note = document.getElementById('note');
  const results = document.getElementById('results');

  let settings = { ...DEFAULTS };
  let host = null;

  function save(patch) {
    settings = { ...settings, ...patch };
    chrome.storage.sync.set(patch);
  }

  function bindToggle(id) {
    const input = document.getElementById(id);
    input.checked = Boolean(settings[id]);
    input.addEventListener('change', () => save({ [id]: input.checked }));
  }

  chrome.storage.sync.get(DEFAULTS, (stored) => {
    settings = { ...DEFAULTS, ...stored };
    ['enabled', 'autoReplace', 'suggest', 'enterToAccept'].forEach(bindToggle);

    const minChars = document.getElementById('minChars');
    minChars.value = settings.minChars;
    minChars.addEventListener('change', () => {
      const value = Math.min(5, Math.max(1, Number(minChars.value) || 2));
      minChars.value = value;
      save({ minChars: value });
    });

    chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
      const url = tabs[0]?.url || '';
      if (!/^https?:/.test(url)) return;
      host = new URL(url).hostname;
      document.getElementById('host').textContent = host;
      document.getElementById('siteRow').hidden = false;
      const site = document.getElementById('site');
      site.checked = !(settings.disabledSites || []).includes(host);
      site.addEventListener('change', () => {
        const disabled = new Set(settings.disabledSites || []);
        if (site.checked) disabled.delete(host);
        else disabled.add(host);
        save({ disabledSites: [...disabled] });
      });
    });
  });

  function render(query) {
    results.textContent = '';
    const q = query.trim().toLowerCase().replace(/^:|:$/g, '');
    if (!q) return;
    const starts = [];
    const contains = [];
    for (const item of LIST) {
      const idx = item.code.indexOf(q);
      if (idx === 0) starts.push(item);
      else if (idx > 0) contains.push(item);
    }
    const cmp = (a, b) => a.rank - b.rank;
    for (const item of starts.sort(cmp).concat(contains.sort(cmp)).slice(0, 40)) {
      const row = document.createElement('div');
      row.className = 'hit';
      row.title = 'Click to copy';
      const glyph = document.createElement('span');
      glyph.className = 'g';
      glyph.textContent = item.emoji;
      const code = document.createElement('span');
      code.className = 'c';
      code.textContent = `:${item.code}:`;
      row.append(glyph, code);
      row.addEventListener('click', async () => {
        try {
          await navigator.clipboard.writeText(item.emoji);
          note.textContent = `Copied ${item.emoji} to the clipboard`;
        } catch {
          note.textContent = 'Could not access the clipboard';
        }
      });
      results.appendChild(row);
    }
    if (!results.childElementCount) note.textContent = 'No emoji matches that.';
    else note.textContent = '';
  }

  const search = document.getElementById('q');
  search.addEventListener('input', () => render(search.value));
  search.focus();
})();
