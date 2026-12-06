import { useEffect, useState } from 'react';
import { AlertTriangle, Clock } from 'lucide-react';
import { useLanguage } from '../i18n/LanguageContext';

// Step 13: time forecasts and "risk of being late". Forecasts are always for ME, nobody sees other people's.

const fill = (text, values) => text.replace(/\{(\w+)\}/g, (_, key) => values[key] ?? '');

export function useHours() {
  const { t, locale } = useLanguage();
  return (hours) => {
    if (hours < 1) return t('mniej niż godzina');
    if (hours < 48) return `${(hours < 10 ? Math.round(hours * 10) / 10 : Math.round(hours)).toLocaleString(locale)} h`;
    return fill(t('{n} dni'), { n: (Math.round(hours / 2.4) / 10).toLocaleString(locale) });
  };
}

const today = () => new Date().toISOString().slice(0, 10);
const percent = (probability) => (probability < 0.01 ? '<1' : probability > 0.99 ? '>99' : Math.round(probability * 100));

// Badge on a task card: "overdue" for any unfinished task past its date, "risk" only on my own tasks.
export function RiskBadge({ task }) {
  const { t } = useLanguage();
  const hours = useHours();
  if (task.status === 'done') return null;
  if (task.due && task.due < today()) {
    return <span className="risk-badge overdue" title={t('Termin minął')}><AlertTriangle size={11} />{t('Po terminie')}</span>;
  }
  const risk = task.risk;
  if (!risk || risk.level !== 'high') return null;
  const title = fill(t('Prognoza dla Ciebie: {h}, do terminu: {left}. Ryzyko: {p}%'),
    { h: hours(risk.predicted_hours), left: hours(Math.max(0, risk.left_hours)), p: percent(risk.probability) });
  return <span className="risk-badge" title={title}><AlertTriangle size={11} />{t('Ryzyko opóźnienia')}</span>;
}

// "~6 h for you" in the recommendations list.
export function EstimateText({ hours: value }) {
  const { t } = useLanguage();
  const hours = useHours();
  if (value == null) return null;
  return <span className="rec-estimate"><Clock size={11} />{fill(t('Zajmie Ci ok. {h}'), { h: hours(value) })}</span>;
}

// Forecast block in the task window: how long it takes me, and the chance of missing the deadline.
export function TaskForecast({ taskId, status, onLoad }) {
  const { t } = useLanguage();
  const hours = useHours();
  const [data, setData] = useState(null);

  useEffect(() => {
    if (!onLoad || status === 'done') return;
    let cancelled = false;
    onLoad(taskId).then((value) => { if (!cancelled) setData(value); }).catch(() => {});
    return () => { cancelled = true; };
    // onLoad is recreated on every App render; reload only when the task changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [taskId, status]);

  if (!data || status === 'done') return null;
  const range = `${hours(data.low_hours)} – ${hours(data.high_hours)}`;
  const risk = data.risk;
  return (
    <div className="detail-section forecast">
      <span className="detail-label">{t(data.assigned_to_me ? 'Prognoza dla Ciebie' : 'Jeśli weźmiesz to zadanie')}</span>
      <div className="forecast-main"><Clock size={15} /><strong>{fill(t('ok. {h}'), { h: hours(data.predicted_hours) })}</strong>
        <span>{fill(t('zwykle {range}'), { range })}</span></div>
      {risk && <div className={`forecast-risk ${risk.level}`}>
        {risk.level === 'overdue'
          ? t('Termin minął')
          : fill(t('Ryzyko, że nie zdążysz przed terminem: {p}%'), { p: percent(risk.probability) })}
      </div>}
      <p className="recs-hint">{t(data.source === 'model'
        ? 'Prognoza modelu uczonego na zadaniach tego projektu. Widzisz ją tylko Ty.'
        : 'Prognoza z profilu umiejętności (model uczy się po 40 zakończonych zadaniach). Widzisz ją tylko Ty.')}</p>
    </div>
  );
}
