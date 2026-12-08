import { useEffect, useState } from 'react';
import { Hash, Trash2, X } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import { projects as projectsApi } from '../api/client';

// Project hashtags with their task counts; an unneeded tag can be deleted (it is removed from every task).
export default function TagManageModal({ projectId, onClose, onDeleted }) {
  const { t } = useLanguage();
  const [tags, setTags] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    projectsApi.tags(projectId).then(setTags).catch((err) => setError(err.message));
  }, [projectId]);

  const remove = async (tag) => {
    const question = `${t('Usunąć tag')} #${tag.name}?\n${t('Zostanie zdjęty ze wszystkich zadań')} (${tag.tasks_count}).`;
    if (!window.confirm(question)) return;
    setError('');
    try {
      await projectsApi.deleteTag(projectId, tag.id);
      setTags((items) => items.filter((item) => item.id !== tag.id));
      onDeleted(tag.name);
    } catch (err) { setError(err.message); }
  };

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section className="modal task-modal tag-manage-modal" role="dialog" aria-modal="true" onMouseDown={(event) => event.stopPropagation()}>
        <div className="modal-head"><div><span className="eyebrow">{t('Projekt')}</span><h2>{t('Tagi projektu')}</h2></div>
          <button type="button" className="icon-btn" onClick={onClose} aria-label={t('Zamknij')}><X /></button></div>
        {error && <div className="auth-error" role="alert">{error}</div>}
        {!tags && !error && <span className="muted">{t('Ładowanie...')}</span>}
        {tags && !tags.length && <div className="empty-state compact">{t('W projekcie nie ma jeszcze tagów.')}</div>}
        {tags?.map((tag) => <div className="table-row compact-row tag-row" key={tag.id}>
          <span className="tag-name"><Hash size={14} />{tag.name}</span>
          <span className="muted">{tag.tasks_count} {t('zadań')}</span>
          <button type="button" className="icon-btn danger-ghost" title={t('Usuń tag')} aria-label={`${t('Usuń tag')} #${tag.name}`}
            onClick={() => remove(tag)}><Trash2 size={15} /></button>
        </div>)}
      </section>
    </div>
  );
}
