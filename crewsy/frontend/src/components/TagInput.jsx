import { useEffect, useState } from 'react';
import { Sparkles, X } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';

export const MAX_TAGS = 10;

// Same rules as the server: '#Docker' -> 'docker', 'CI CD' -> 'ci-cd'; up to 30 chars,
// starts with a letter/digit, then letters, digits and . + # - _
export function normalizeTag(value) {
  const name = (value || '').trim().replace(/^#+/, '').trim().replace(/\s+/g, '-').toLowerCase();
  if (!name || name.length > 30 || !/^[\p{L}\p{N}][\p{L}\p{N}_.+#-]*$/u.test(name)) return null;
  return name;
}

// Adds the draft text to the list. Returns { tags, error }.
export function addTags(tags, text) {
  const next = [...tags];
  for (const part of text.split(/[,;]+/)) {
    if (!part.trim()) continue;
    const name = normalizeTag(part);
    if (!name) return { tags, error: 'Nieprawidłowy tag: do 30 znaków, litery, cyfry i . + # - _' };
    if (!next.includes(name)) next.push(name);
  }
  if (next.length > MAX_TAGS) return { tags, error: 'Maksymalnie 10 tagów' };
  return { tags: next, error: '' };
}

export function TagList({ tags, limit }) {
  if (!tags?.length) return null;
  const shown = limit ? tags.slice(0, limit) : tags;
  return (
    <div className="tag-list">
      {shown.map((tag) => <span className="tag-chip" key={tag}>#{tag}</span>)}
      {limit && tags.length > limit && <span className="tag-chip more">+{tags.length - limit}</span>}
    </div>
  );
}

// Chips + text field. Enter or comma adds a tag, Backspace on an empty field removes the last one.
export default function TagInput({ tags, onChange, draft, onDraftChange, error, onError, suggestions = [] }) {
  const { t } = useLanguage();

  function commit(text) {
    const result = addTags(tags, text);
    onError(result.error ? t(result.error) : '');
    if (!result.error) { onChange(result.tags); onDraftChange(''); }
  }

  function keyDown(event) {
    if (event.key === 'Enter' || event.key === ',') {
      event.preventDefault();
      if (draft.trim()) commit(draft);
    } else if (event.key === 'Backspace' && !draft && tags.length) {
      onChange(tags.slice(0, -1));
    }
  }

  const query = normalizeTag(draft) || '';
  const hints = suggestions.filter((name) => !tags.includes(name) && name.startsWith(query)).slice(0, 8);

  return (
    <div className="tag-input-wrap">
      <div className="tag-input">
        {tags.map((tag) => <span className="tag-chip" key={tag}>#{tag}
          <button type="button" onClick={() => onChange(tags.filter((item) => item !== tag))} aria-label={`${t('Usuń tag')} ${tag}`}><X size={11} /></button>
        </span>)}
        {tags.length < MAX_TAGS && <input value={draft} maxLength={31} onChange={(event) => { onDraftChange(event.target.value); onError(''); }}
          onKeyDown={keyDown} placeholder={tags.length ? '' : t('Dodaj tag i naciśnij Enter')} aria-label={t('Tagi')} />}
      </div>
      {hints.length > 0 && <div className="tag-hints"><span className="muted">{t('Podpowiedzi')}:</span>
        {hints.map((name) => <button type="button" className="tag-chip suggestion" key={name} onClick={() => commit(name)}>#{name}</button>)}</div>}
      {error && <div className="auth-error" role="alert">{error}</div>}
    </div>
  );
}

// Step 15: tags suggested from the title and description (the server's model, or keywords while the project is small).
// Asks the server 0.4 s after the user stops typing; a click adds the tag.
export function AutoTagSuggestions({ title, description, tags, onLoad, onAdd }) {
  const { t } = useLanguage();
  const [items, setItems] = useState([]);
  const chosen = tags.join(',');

  useEffect(() => {
    if (!onLoad || (title.trim().length < 3 && description.trim().length < 3)) { setItems([]); return undefined; }
    let cancelled = false;
    const timer = setTimeout(() => {
      onLoad({ title, description, tags })
        .then((data) => { if (!cancelled) setItems(data.suggestions || []); })
        .catch(() => { if (!cancelled) setItems([]); });
    }, 400);
    return () => { cancelled = true; clearTimeout(timer); };
    // onLoad is recreated on every App render; `chosen` stands for the tags array.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [title, description, chosen]);

  const shown = items.filter((item) => !tags.includes(item.tag));
  if (!shown.length || tags.length >= MAX_TAGS) return null;
  return (
    <div className="tag-hints auto-tags"><span className="muted"><Sparkles size={11} /> {t('Pasują do treści')}:</span>
      {shown.map((item) => <button type="button" className="tag-chip suggestion auto" key={item.tag} onClick={() => onAdd(item.tag)}
        title={`${t('Pewność')}: ${Math.round(item.confidence * 100)}%`}>+ #{item.tag}</button>)}
    </div>
  );
}
