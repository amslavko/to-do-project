import { Activity, Users, CircleCheck, Clock3 } from 'lucide-react';
import Stat from '../components/Stat';
import { useLanguage } from '../i18n/LanguageContext';
import { RecommendationsPanel, MySkillsPanel } from '../components/Recommendations';

export default function Dashboard({ tasks, groups, members, onOpenTask, recommendations, mySkills, onTakeTask }) {
  const { t, content, locale } = useLanguage();
  const done = tasks.filter((task) => task.status === 'done').length;
  const active = tasks.filter((task) => task.status !== 'done').length;
  const progress = tasks.length ? Math.round((done / tasks.length) * 100) : 0;
  const upcoming = tasks.filter((task) => task.due && task.status !== 'done')
    .sort((left, right) => new Date(left.due) - new Date(right.due)).slice(0, 4);
  const statusLabel = { todo: t('Do zrobienia'), in_progress: t('W trakcie'), done: t('Gotowe') };

  return (
    <>
      <div className="page-head"><div><span className="eyebrow">{t('Obszar roboczy')}</span><h1>{t('Przegląd')}</h1><p>{t('Szybki przegląd projektu i zespołu.')}</p></div></div>
      <div className="stats-grid">
        <Stat label={t('Zadania otwarte')} value={active} detail={t('Zadania wymagające uwagi')} />
        <Stat label={t('Ukończono')} value={done} detail={`${t('Postęp projektu')}: ${progress}%`} />
        <Stat label={t('Uczestnicy')} value={members.length} detail={t('Aktywni członkowie zespołu')} />
        <Stat label={t('Grupy')} value={groups.length} detail={t('Obszary pracy')} />
      </div>
      <div className="overview-grid recs-grid">
        <RecommendationsPanel data={recommendations} onOpenTask={onOpenTask} onTakeTask={onTakeTask} />
        <MySkillsPanel data={mySkills} />
      </div>
      <div className="panel progress-panel">
        <div className="progress-title"><div><strong>{t('Postęp projektu')}</strong><span>{t('Ukończono')} {done} {t('z')} {tasks.length} {t('zadań')}</span></div><strong>{progress}%</strong></div>
        <div className="progress-track"><span style={{ width: `${progress}%` }} /></div>
      </div>
      <div className="overview-grid">
        <div className="panel">
          <div className="panel-head"><div><h2>{t('Najnowsze zadania')}</h2><span>{t('Kliknij zadanie, aby zobaczyć pełny opis')}</span></div><Activity size={18} /></div>
          {tasks.slice(0, 6).map((task) => <button type="button" className="activity activity-button" key={task.id} onClick={() => onOpenTask(task)}>
            <span className={`status-dot ${task.status}`} />
            <span className="activity-copy"><strong>{content(task.title)}</strong><span>{statusLabel[task.status] || task.status} · {content(task.group)}</span></span>
            <small>{task.priority === 'critical' ? t('Krytyczny') : task.priority === 'high' ? t('Wysoki') : task.priority === 'low' ? t('Niski') : t('Średni')}</small>
          </button>)}
          {!tasks.length && <div className="empty-state compact"><CircleCheck size={22} /><span>{t('W tym projekcie nie ma jeszcze zadań.')}</span></div>}
        </div>
        <div className="panel">
          <div className="panel-head"><div><h2>{t('Wkrótce do wykonania')}</h2><span>{t('Niezakończone zadania z terminem')}</span></div><Clock3 size={18} /></div>
          {upcoming.map((task) => <button type="button" className="activity activity-button" key={task.id} onClick={() => onOpenTask(task)}>
            <span className={`status-dot ${task.status}`} />
            <span className="activity-copy"><strong>{content(task.title)}</strong><span>{content(task.group)}</span></span>
            <small>{new Date(task.due).toLocaleDateString(locale, { day: 'numeric', month: 'short' })}</small>
          </button>)}
          {!upcoming.length && <div className="empty-state compact"><span>{t('Brak zbliżających się terminów.')}</span></div>}
        </div>
      </div>
      <div className="panel team-panel">
        <div className="panel-head"><div><h2>{t('Zespół')}</h2><span>{t('Uczestnicy i ich role')}</span></div><Users size={18} /></div>
        <div className="team-grid">{members.map((member) => <div className="member-row" key={member.id}>
          <div className="avatar">{member.initials}</div><div><strong>{member.name}</strong><span>{content(member.role)}</span></div>
        </div>)}</div>
        {!members.length && <div className="empty-state compact"><span>{t('Nikt nie został jeszcze dodany.')}</span></div>}
      </div>
    </>
  );
}

