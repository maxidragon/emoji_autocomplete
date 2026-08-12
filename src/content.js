/**
 * Emoji Autocomplete — content script.
 *
 * Two behaviours, both Discord-flavoured:
 *   1. Typing a complete `:shortcode:` replaces it with the emoji.
 *   2. Typing `:sho` opens a suggestion popup (arrows / Enter / Tab to pick).
 *
 * Works in <input>, <textarea> and contenteditable editors. Text is inserted
 * through execCommand('insertText') so React/Draft.js/ProseMirror-style
 * editors see a real edit and undo keeps working.
 */
(() => {
  'use strict';

  if (window.__emojiAutocompleteLoaded) return;
  window.__emojiAutocompleteLoaded = true;

  const PAIRS = self.EMOJI_PAIRS || [];
  if (!PAIRS.length) return;

  /** @type {{code: string, emoji: string, rank: number}[]} — index is popularity. */
  const LIST = PAIRS.map(([code, emoji], rank) => ({ code, emoji, rank }));
  const BY_CODE = new Map(LIST.map((e) => [e.code, e.emoji]));

  // ---------------------------------------------------------------- settings

  const DEFAULTS = {
    enabled: true,
    autoReplace: true,
    suggest: true,
    enterToAccept: true,
    minChars: 2,
    maxResults: 8,
    disabledSites: [],
  };
  const settings = { ...DEFAULTS };
  /** shortcode -> times picked, used to bump favourites up the list. */
  let usage = {};
  let siteDisabled = false;

  function applySiteDisabled() {
    const host = location.hostname;
    siteDisabled = (settings.disabledSites || []).includes(host);
    if (siteDisabled || !settings.enabled) closePopup();
  }

  try {
    chrome.storage.sync.get(DEFAULTS, (stored) => {
      if (!chrome.runtime.lastError) Object.assign(settings, stored);
      applySiteDisabled();
    });
    chrome.storage.local.get({ usage: {} }, (stored) => {
      if (!chrome.runtime.lastError) usage = stored.usage || {};
    });
    chrome.storage.onChanged.addListener((changes, area) => {
      if (area === 'sync') {
        for (const [key, { newValue }] of Object.entries(changes)) {
          if (key in DEFAULTS) settings[key] = newValue;
        }
        applySiteDisabled();
      } else if (area === 'local' && changes.usage) {
        usage = changes.usage.newValue || {};
      }
    });
  } catch {
    // Extension context gone (reload/update) — fall back to defaults.
  }

  function recordUsage(code) {
    usage[code] = (usage[code] || 0) + 1;
    try {
      chrome.storage.local.set({ usage });
    } catch {}
  }

  // ------------------------------------------------------------------ search

  function search(query, limit) {
    const q = query.toLowerCase();
    const starts = [];
    const contains = [];
    for (const item of LIST) {
      const idx = item.code.indexOf(q);
      if (idx === 0) starts.push(item);
      else if (idx > 0) contains.push(item);
    }
    // Favourites first, then curated popularity, then shorter codes.
    const score = (item) =>
      item.code === q ? -1e9 : item.rank - Math.min(usage[item.code] || 0, 20) * 500;
    const cmp = (a, b) => score(a) - score(b) || a.code.length - b.code.length;
    starts.sort(cmp);
    contains.sort(cmp);
    return starts.concat(contains).slice(0, limit);
  }

  // ------------------------------------------------- editable field plumbing

  const INPUT_TYPES = new Set(['text', 'search', 'email', 'url', 'tel', '']);

  function isTextField(el) {
    const tag = el.tagName;
    return tag === 'TEXTAREA' || tag === 'INPUT';
  }

  function asEditable(node) {
    if (!node || node.nodeType !== 1) return null;
    if (node.closest?.('[data-emoji-autocomplete="off"]')) return null;
    const tag = node.tagName;
    if (tag === 'TEXTAREA') return node.readOnly || node.disabled ? null : node;
    if (tag === 'INPUT') {
      if (node.readOnly || node.disabled) return null;
      return INPUT_TYPES.has((node.type || '').toLowerCase()) ? node : null;
    }
    return node.isContentEditable ? node : null;
  }

  function selectionFor(el) {
    const root = el.getRootNode();
    const sel = typeof root.getSelection === 'function' ? root.getSelection() : null;
    return sel || document.getSelection();
  }

  /**
   * Snapshot of what sits immediately before the caret.
   * @returns {null | {kind: 'field'|'ce', el: Element, text: string, caret: number,
   *                   node?: Text, sel?: Selection}}
   */
  function readContext(el) {
    if (isTextField(el)) {
      const caret = el.selectionStart;
      if (caret == null || caret !== el.selectionEnd) return null;
      return { kind: 'field', el, text: el.value.slice(0, caret), caret };
    }
    const sel = selectionFor(el);
    if (!sel || !sel.isCollapsed || sel.rangeCount === 0) return null;
    const node = sel.anchorNode;
    if (!node || node.nodeType !== 3) return null;
    const caret = sel.anchorOffset;
    return { kind: 'ce', el, node, sel, text: node.data.slice(0, caret), caret };
  }

  let suppressInput = false;

  function replaceRange(ctx, start, end, text) {
    suppressInput = true;
    try {
      if (ctx.kind === 'field') {
        const el = ctx.el;
        const before = el.value;
        el.focus();
        try {
          el.setSelectionRange(start, end);
        } catch {}
        let ok = false;
        try {
          ok = document.execCommand('insertText', false, text);
        } catch {}
        if (!ok || el.value === before) {
          // Managed inputs (React & friends) need the native setter + an event.
          const proto =
            el.tagName === 'TEXTAREA' ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
          const setter = Object.getOwnPropertyDescriptor(proto, 'value')?.set;
          const next = before.slice(0, start) + text + before.slice(end);
          if (setter) setter.call(el, next);
          else el.value = next;
          const caret = start + text.length;
          try {
            el.setSelectionRange(caret, caret);
          } catch {}
          el.dispatchEvent(
            new InputEvent('input', {
              bubbles: true,
              composed: true,
              inputType: 'insertText',
              data: text,
            }),
          );
        }
      } else {
        const range = document.createRange();
        range.setStart(ctx.node, start);
        range.setEnd(ctx.node, Math.min(end, ctx.node.length));
        const sel = ctx.sel || selectionFor(ctx.el);
        sel.removeAllRanges();
        sel.addRange(range);
        let ok = false;
        try {
          ok = document.execCommand('insertText', false, text);
        } catch {}
        if (!ok) {
          range.deleteContents();
          const inserted = document.createTextNode(text);
          range.insertNode(inserted);
          const after = document.createRange();
          after.setStartAfter(inserted);
          after.collapse(true);
          sel.removeAllRanges();
          sel.addRange(after);
          ctx.el.dispatchEvent(
            new InputEvent('input', {
              bubbles: true,
              composed: true,
              inputType: 'insertText',
              data: text,
            }),
          );
        }
      }
    } finally {
      queueMicrotask(() => {
        suppressInput = false;
      });
    }
  }

  // -------------------------------------------------------- caret positioning

  const MIRROR_PROPS = [
    'boxSizing', 'borderTopWidth', 'borderRightWidth', 'borderBottomWidth', 'borderLeftWidth',
    'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft',
    'fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'fontVariant', 'fontStretch',
    'letterSpacing', 'wordSpacing', 'lineHeight', 'textTransform', 'textIndent',
    'textAlign', 'direction', 'tabSize',
  ];

  /** Measure the caret inside an <input>/<textarea> by mirroring it in a hidden div. */
  function mirrorCaretRect(el, caret) {
    const cs = getComputedStyle(el);
    const div = document.createElement('div');
    const s = div.style;
    s.position = 'absolute';
    s.top = '0';
    s.left = '0';
    s.visibility = 'hidden';
    s.pointerEvents = 'none';
    s.overflow = 'hidden';
    for (const prop of MIRROR_PROPS) s[prop] = cs[prop];
    s.width = cs.width;
    s.height = el.tagName === 'TEXTAREA' ? cs.height : 'auto';
    s.whiteSpace = el.tagName === 'TEXTAREA' ? 'pre-wrap' : 'pre';
    s.overflowWrap = 'break-word';

    div.textContent = el.value.slice(0, caret);
    const marker = document.createElement('span');
    marker.textContent = el.value.slice(caret) || '.';
    div.appendChild(marker);
    (document.body || document.documentElement).appendChild(div);

    const box = el.getBoundingClientRect();
    const lineHeight = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.3;
    const left = box.left + marker.offsetLeft - el.scrollLeft;
    const top = box.top + marker.offsetTop - el.scrollTop;
    div.remove();

    return { left, top, bottom: top + lineHeight, height: lineHeight };
  }

  function caretRect(ctx) {
    if (ctx.kind === 'field') return mirrorCaretRect(ctx.el, ctx.caret);
    const sel = ctx.sel || selectionFor(ctx.el);
    if (!sel || sel.rangeCount === 0) return null;
    const range = sel.getRangeAt(0);
    let rect = range.getBoundingClientRect();
    if (!rect || (!rect.width && !rect.height && !rect.top && !rect.left)) {
      rect = range.getClientRects()[0] || ctx.el.getBoundingClientRect();
    }
    return { left: rect.left, top: rect.top, bottom: rect.bottom, height: rect.height || 18 };
  }

  // ------------------------------------------------------------------- popup

  const POPUP_CSS = `
    :host { all: initial; }
    .box {
      position: fixed;
      z-index: 2147483647;
      min-width: 220px;
      max-width: 340px;
      max-height: 268px;
      overflow-y: auto;
      overscroll-behavior: contain;
      box-sizing: border-box;
      padding: 6px;
      border-radius: 10px;
      background: #ffffff;
      border: 1px solid rgba(0, 0, 0, 0.12);
      box-shadow: 0 8px 28px rgba(0, 0, 0, 0.22);
      font: 13px/1.4 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      color: #1f2328;
      scrollbar-width: thin;
    }
    .head {
      padding: 3px 8px 6px;
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      color: #6b7280;
    }
    .item {
      display: flex;
      align-items: center;
      gap: 9px;
      padding: 5px 8px;
      border-radius: 6px;
      cursor: pointer;
      white-space: nowrap;
    }
    .item .glyph {
      font-size: 19px;
      line-height: 1;
      width: 22px;
      text-align: center;
      font-family: "Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji", sans-serif;
    }
    .item .code { overflow: hidden; text-overflow: ellipsis; }
    .item .code b { font-weight: 700; }
    .item[aria-selected="true"] { background: #4f7cff; color: #fff; }
    .hint {
      padding: 5px 8px 2px;
      font-size: 11px;
      color: #9aa1ab;
      border-top: 1px solid rgba(0, 0, 0, 0.08);
      margin-top: 4px;
    }
    @media (prefers-color-scheme: dark) {
      .box { background: #21232a; border-color: rgba(255, 255, 255, 0.14); color: #e6e8eb; }
      .head { color: #9aa1ab; }
      .hint { color: #7d848f; border-top-color: rgba(255, 255, 255, 0.1); }
    }
  `;

  let host = null;
  let shadow = null;
  let box = null;
  let matches = [];
  let selected = 0;
  /** Live info about the `:query` being completed. */
  let active = null;

  function ensurePopup() {
    if (host && host.isConnected) return;
    host = document.createElement('div');
    host.setAttribute('data-emoji-autocomplete', 'off');
    host.style.cssText = 'all: initial; position: absolute; top: 0; left: 0;';
    shadow = host.attachShadow({ mode: 'open' });
    const style = document.createElement('style');
    style.textContent = POPUP_CSS;
    box = document.createElement('div');
    box.className = 'box';
    box.setAttribute('role', 'listbox');
    shadow.append(style, box);
    (document.body || document.documentElement).appendChild(host);

    box.addEventListener('mousedown', (e) => {
      // Keep focus in the page's editor.
      e.preventDefault();
      const item = e.target.closest?.('.item');
      if (item) {
        selected = Number(item.dataset.index);
        accept();
      }
    });
    box.addEventListener('mousemove', (e) => {
      const item = e.target.closest?.('.item');
      if (item && Number(item.dataset.index) !== selected) {
        selected = Number(item.dataset.index);
        paintSelection();
      }
    });
  }

  function highlight(code, query) {
    const idx = code.toLowerCase().indexOf(query.toLowerCase());
    if (idx < 0) return document.createTextNode(`:${code}:`);
    const frag = document.createDocumentFragment();
    frag.append(
      `:${code.slice(0, idx)}`,
      Object.assign(document.createElement('b'), {
        textContent: code.slice(idx, idx + query.length),
      }),
      `${code.slice(idx + query.length)}:`,
    );
    return frag;
  }

  function renderPopup(query) {
    ensurePopup();
    box.textContent = '';
    const head = document.createElement('div');
    head.className = 'head';
    head.textContent = `Emoji matching :${query}`;
    box.appendChild(head);

    matches.forEach((item, i) => {
      const row = document.createElement('div');
      row.className = 'item';
      row.dataset.index = String(i);
      row.setAttribute('role', 'option');
      const glyph = document.createElement('span');
      glyph.className = 'glyph';
      glyph.textContent = item.emoji;
      const code = document.createElement('span');
      code.className = 'code';
      code.appendChild(highlight(item.code, query));
      row.append(glyph, code);
      box.appendChild(row);
    });

    const hint = document.createElement('div');
    hint.className = 'hint';
    hint.textContent = settings.enterToAccept ? '↑↓ navigate · ⏎/⇥ insert · esc' : '↑↓ navigate · ⇥ insert · esc';
    box.appendChild(hint);
    paintSelection();
  }

  function paintSelection() {
    if (!box) return;
    for (const row of box.querySelectorAll('.item')) {
      const isSel = Number(row.dataset.index) === selected;
      row.setAttribute('aria-selected', isSel ? 'true' : 'false');
      if (isSel) row.scrollIntoView({ block: 'nearest' });
    }
  }

  function positionPopup(rect) {
    if (!box || !rect) return;
    const margin = 6;
    box.style.visibility = 'hidden';
    box.style.top = '0px';
    box.style.left = '0px';
    const size = box.getBoundingClientRect();
    let top = rect.bottom + margin;
    if (top + size.height > window.innerHeight - 4) {
      const above = rect.top - size.height - margin;
      top = above >= 4 ? above : Math.max(4, window.innerHeight - size.height - 4);
    }
    let left = rect.left;
    if (left + size.width > window.innerWidth - 4) left = window.innerWidth - size.width - 4;
    box.style.top = `${Math.round(Math.max(4, top))}px`;
    box.style.left = `${Math.round(Math.max(4, left))}px`;
    box.style.visibility = 'visible';
  }

  function popupOpen() {
    return active !== null;
  }

  function closePopup() {
    active = null;
    matches = [];
    selected = 0;
    if (host) host.remove();
  }

  function moveSelection(delta) {
    if (!matches.length) return;
    selected = (selected + delta + matches.length) % matches.length;
    paintSelection();
  }

  function accept() {
    if (!popupOpen() || !matches.length) return;
    const item = matches[selected];
    const { el, start, raw } = active;
    closePopup();
    const ctx = readContext(el);
    if (!ctx) return;
    // Re-check that the text we are about to swap is still the query we matched;
    // if the caret moved, re-derive the range instead of trusting stale offsets.
    if (ctx.text.slice(start) === raw) {
      replaceRange(ctx, start, ctx.caret, item.emoji);
    } else {
      const fresh = matchQuery(ctx.text);
      if (!fresh) return;
      replaceRange(ctx, fresh.start, ctx.caret, item.emoji);
    }
    recordUsage(item.code);
  }

  // ------------------------------------------------------------- the matching

  // A shortcode may only start at a "boundary" so URLs (http://) and times
  // (12:30) are left alone.
  const CODE_CHARS = /[a-zA-Z0-9_+-]/;

  function boundaryOk(text, colonIndex) {
    if (colonIndex === 0) return true;
    return !/[A-Za-z0-9_]/.test(text[colonIndex - 1]);
  }

  /** `:sho` immediately before the caret → {start, end, query, raw}. */
  function matchQuery(text) {
    let i = text.length;
    while (i > 0 && CODE_CHARS.test(text[i - 1])) i--;
    if (i === 0 || text[i - 1] !== ':') return null;
    const start = i - 1;
    if (!boundaryOk(text, start)) return null;
    const query = text.slice(i);
    if (query.length > 40) return null;
    return { start, end: text.length, query, raw: text.slice(start) };
  }

  /** A closed `:shortcode:` immediately before the caret → {start, code}. */
  function matchComplete(text) {
    if (text[text.length - 1] !== ':') return null;
    let i = text.length - 1;
    while (i > 0 && CODE_CHARS.test(text[i - 1])) i--;
    if (i === 0 || text[i - 1] !== ':') return null;
    const start = i - 1;
    if (!boundaryOk(text, start)) return null;
    const code = text.slice(i, text.length - 1);
    if (!code || code.length > 40) return null;
    return { start, code };
  }

  function shouldRun() {
    return settings.enabled && !siteDisabled;
  }

  function update(el) {
    const ctx = readContext(el);
    if (!ctx) return closePopup();

    if (settings.autoReplace) {
      const complete = matchComplete(ctx.text);
      if (complete) {
        const emoji = BY_CODE.get(complete.code.toLowerCase());
        if (emoji) {
          closePopup();
          replaceRange(ctx, complete.start, ctx.caret, emoji);
          recordUsage(complete.code.toLowerCase());
          return;
        }
      }
    }

    if (!settings.suggest) return closePopup();

    const query = matchQuery(ctx.text);
    if (!query || query.query.length < Math.max(1, settings.minChars)) return closePopup();

    const found = search(query.query, Math.max(1, settings.maxResults));
    if (!found.length) return closePopup();

    const keepSelection = active && active.query === query.query;
    matches = found;
    if (!keepSelection) selected = 0;
    active = { el, ...query };
    renderPopup(query.query);
    positionPopup(caretRect(ctx));
  }

  function reposition() {
    if (!popupOpen()) return;
    const ctx = readContext(active.el);
    if (!ctx) return closePopup();
    positionPopup(caretRect(ctx));
  }

  // ------------------------------------------------------------------ events

  let composing = false;

  function eventTarget(e) {
    const path = e.composedPath?.();
    return asEditable(path && path.length ? path[0] : e.target);
  }

  document.addEventListener(
    'input',
    (e) => {
      if (suppressInput || composing || !shouldRun()) return;
      const el = eventTarget(e);
      if (!el) return closePopup();
      update(el);
    },
    true,
  );

  document.addEventListener(
    'keydown',
    (e) => {
      if (!popupOpen() || composing || e.isComposing) return;
      const stop = () => {
        e.preventDefault();
        e.stopPropagation();
        e.stopImmediatePropagation();
      };
      switch (e.key) {
        case 'ArrowDown':
          moveSelection(1);
          stop();
          break;
        case 'ArrowUp':
          moveSelection(-1);
          stop();
          break;
        case 'Tab':
          // Swallow the key first: if accept() ever throws, the keystroke must
          // not fall through to the page (a stray newline in a chat box).
          stop();
          accept();
          break;
        case 'Enter':
          if (settings.enterToAccept && !e.shiftKey) {
            stop();
            accept();
          } else {
            closePopup();
          }
          break;
        case 'Escape':
          closePopup();
          stop();
          break;
        case 'ArrowLeft':
        case 'ArrowRight':
        case 'Home':
        case 'End':
          closePopup();
          break;
      }
    },
    true,
  );

  document.addEventListener('compositionstart', () => {
    composing = true;
    closePopup();
  }, true);
  document.addEventListener('compositionend', (e) => {
    composing = false;
    if (!shouldRun()) return;
    const el = eventTarget(e);
    if (el) update(el);
  }, true);

  document.addEventListener('focusout', () => setTimeout(() => {
    if (popupOpen() && document.activeElement !== active.el) closePopup();
  }, 0), true);
  document.addEventListener('mousedown', (e) => {
    if (popupOpen() && !e.composedPath?.().includes(host)) closePopup();
  }, true);
  document.addEventListener('scroll', reposition, true);
  window.addEventListener('resize', reposition);
  window.addEventListener('blur', closePopup);
})();
