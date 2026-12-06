import { Sparkles, Gauge, Sprout } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';
import { has } from '../permissions';
import { TagList } from './TagInput';
import { EstimateText } from './Forecast';

// Fill "{n}"-style placeholders after translating the template.
const fill = (text, values) => text.replace(/\{(\w+)\}/g, (_, key) => values[key] ?? '');

function ReasonText({ reason }) {
  const { t, locale } = useLanguage();
  if (reason.kind === 'skill') {
    return fill(t('Masz {n} zadań z {tag}, mediana {h} h (zespół: {team} h)'),
      { n: reason.tasks, tag: `#${reason.tag}`, h: reason.median_hours.toLocaleString(locale), team: reason.team_median_hours.toLocaleString(locale) });
  }
  if (reason.kind === 'experience') return fill(t('Masz już {n} zadań z {tag}'), { n: reason.tasks, tag: `#${reason.tag}` });
  if (reason.kind === 'explore') {          // step 14: "grow a skill" slot
    return reason.tasks
      ? fill(t('Masz dopiero {n} zadań z {tag} — rozwiń tę umiejętność'), { n: reason.tasks, tag: `#${reason.tag}` })
      : fill(t('Nowy dla Ciebie tag {tag} — dobra okazja, żeby się nauczyć'), { tag: `#${reason.tag}` });
  }
  if (reason.kind === 'urgent') {
    return reason.due_at
      ? fill(t('Pilne — termin {date}'), { date: new Date(reason.due_at).toLocaleDateString(locale, { day: 'numeric', month: 'short' }) })
      : t('Pilne — wysoki priorytet');
  }
  return t('Wolne zadanie, nikt go jeszcze nie wziął');
}

// "Recommended for you": free tasks ranked by the server (step 12).
export function RecommendationsPanel({ data, onOpenTask, onTakeTask }) {
  const { t, content } = useLanguage();
  const items = data?.items || [];
  return (
    <div className="panel recs-panel">
      <div className="panel-head"><div><h2>{t('Polecane dla Ciebie')}</h2><span>{t('Wolne zadania dobrane do Twojej historii')}</span></div><Sparkles size={18} /></div>
      {data && !data.has_profile && items.length > 0 && <p className="recs-hint">{t('Zrób kilka zadań z tagami — wtedy rekomendacje dopasują się do Ciebie.')}</p>}
      {items.map(({ task, reason, predicted_hours: hours }) => {
        const canTake = ['task.complete', 'task.edit', 'task.assign'].some((permission) => has(task.permissions, permission));
        return <div className={`rec-item rec-${reason.kind}`} key={task.id}>
          <button type="button" className="rec-main" onClick={() => onOpenTask(task)}>
            {reason.kind === 'explore' && <span className="rec-badge"><Sprout size={11} />{t('Rozwiń umiejętność')}</span>}
            <strong>{content(task.title)}</strong>
            <span className="rec-reason"><ReasonText reason={reason} /></span>
            <EstimateText hours={hours} />
            <TagList tags={task.tags} limit={4} />
          </button>
          {canTake && <button type="button" className="btn secondary rec-take" onClick={() => onTakeTask(task.id)}>{t('Biorę')}</button>}
        </div>;
      })}
      {data && !items.length && <div className="empty-state compact"><span>{data.error || t('Brak wolnych zadań do polecenia.')}</span></div>}
      {!data && <div className="empty-state compact"><span>{t('Ładowanie...')}</span></div>}
    </div>
  );
}

// My own skill profile (only I can see it — no team ranking, by design).
export function MySkillsPanel({ data }) {
  const { t, locale } = useLanguage();
  const tags = (data?.tags || []).filter((item) => item.tasks >= 2).slice(0, 8);
  const label = (speed) => {
    if (speed <= 0.9) return { text: fill(t('szybciej o {p}%'), { p: Math.round((1 - speed) * 100) }), kind: 'fast' };
    if (speed >= 1.1) return { text: fill(t('wolniej o {p}%'), { p: Math.round((speed - 1) * 100) }), kind: 'slow' };
    return { text: t('jak zespół'), kind: 'even' };
  };
  return (
    <div className="panel skills-panel">
      <div className="panel-head"><div><h2>{t('Mój profil umiejętności')}</h2><span>{t('Tylko Ty widzisz swoje statystyki')}</span></div><Gauge size={18} /></div>
      {tags.map((item) => {
        const speed = label(item.speed);
        return <div className="skill-row" key={item.tag}>
          <span className="tag-chip">#{item.tag}</span>
          <span className="skill-count">{item.tasks} {t('zadań')} · {item.median_hours.toLocaleString(locale)} h</span>
          <span className={`skill-speed ${speed.kind}`}>{speed.text}</span>
        </div>;
      })}
      {data && !tags.length && <div className="empty-state compact"><span>{t('Za mało danych — zrób kilka zadań z tagami.')}</span></div>}
      {data && <p className="recs-hint">{t('Porównanie z medianą zespołu dla tych samych tagów.')}</p>}
    </div>
  );
}
