import { createContext, useContext, useEffect, useMemo, useState } from 'react';

const LanguageContext = createContext(null);
const english = {
  'Obszar roboczy': 'Workspace', 'Twoje miejsce pracy': 'Your workspace', 'Projekty': 'Projects',
  'Szukaj zadań...': 'Search tasks...', 'Powiadomienia': 'Notifications', 'Wyloguj': 'Log out',
  'Zmień język': 'Switch language', 'Przełącz na angielski': 'Switch to English', 'Przełącz na polski': 'Switch to Polish',
  'Przegląd': 'Overview', 'Zadania': 'Tasks', 'Grupy': 'Groups', 'Uczestnicy': 'Members',
  'Utwórz projekt': 'Create project', 'Nazwa projektu': 'Project name', 'Krótki opis': 'Short description',
  'Anuluj': 'Cancel', 'Utwórz': 'Create', 'Przestrzeń robocza': 'Workspace', 'Projekt zespołowy': 'Team project',
  'Role i dostęp': 'Roles & access', 'Moje konto': 'My account', 'Tryb demo': 'Demo mode',
  'Wszystkie grupy': 'All groups', 'Wszystkie priorytety': 'Any priority', 'Dowolny priorytet': 'Any priority',
  'Wysoki': 'High', 'Średni': 'Medium', 'Niski': 'Low', 'Do zrobienia': 'To do', 'W trakcie': 'In progress',
  'Gotowe': 'Done', 'Filtry': 'Filters', 'Nowe zadanie': 'New task', 'Utwórz zadanie': 'Create task',
  'Zapisz zadanie': 'Save task', 'Edytuj zadanie': 'Edit task', 'Szczegóły zadania': 'Task details',
  'Opis': 'Description', 'Nie dodano jeszcze opisu.': 'No description has been added yet.',
  'Termin': 'Due date', 'Bez terminu': 'No due date', 'Osoba odpowiedzialna': 'Assignee',
  'Nie przypisano': 'Unassigned', 'Priorytet': 'Priority', 'Status': 'Status', 'Grupa': 'Group',
  'Tytuł': 'Title', 'Dodaj szczegóły, wymagania i kryteria akceptacji': 'Add details, requirements, and acceptance criteria',
  'Co trzeba zrobić?': 'What needs to be done?', 'Zamknij': 'Close', 'Edytuj': 'Edit', 'Usuń': 'Delete',
  'Czy na pewno usunąć to zadanie?': 'Delete this task?', 'Nie znaleziono zadań. Przenieś zadanie tutaj lub utwórz nowe.': 'No tasks here. Move a task here or create a new one.',
  'Tablica projektu': 'Project board', 'Planuj pracę, przypisuj osoby i śledź postęp.': 'Plan work, assign people, and track progress.',
  'Osobna tablica grupy z jej zadaniami.': 'A dedicated board for this group and its tasks.',
  'Utwórz nową grupę': 'Create group', 'Nowa grupa': 'New group', 'Struktura projektu': 'Project structure',
  'Każda grupa ma własną tablicę z zadaniami.': 'Each group has its own task board.',
  'Nazwa grupy': 'Group name', 'Na przykład: Projektowanie': 'For example: Design', 'Kolor': 'Color',
  'Otwórz tablicę': 'Open board', 'Usuń grupę': 'Delete group',
  'Utwórz pierwszą grupę, aby otrzymać osobną tablicę.': 'Create your first group to get a dedicated board.',
  'Ta nazwa grupy jest już używana.': 'A group with this name already exists.',
  'Zespół projektu': 'Project team', 'Uczestnicy i role': 'Members and roles',
  'Dodawaj osoby i przypisuj im role w projekcie.': 'Add people and assign them project roles.',
  'Dodaj uczestnika': 'Add member', 'Imię i nazwisko': 'Full name', 'Imię uczestnika': 'Member name',
  'Rola': 'Role', 'Dodaj': 'Add', 'Dostęp do projektu': 'Project access', 'Ten adres e-mail jest już dodany do projektu.': 'This email is already a project member.',
  'Nie ma jeszcze uczestników.': 'No members yet.',
  'Role w trybie demo są informacyjne. Prawdziwa kontrola uprawnień musi działać po stronie serwera.': 'Roles are informational in demo mode. Real permission checks must be enforced by the server.',
  'Właściciel': 'Owner', 'Administrator': 'Administrator', 'Redaktor': 'Editor', 'Członek': 'Member', 'Obserwator': 'Viewer',
  'Czy na pewno usunąć tę osobę z projektu?': 'Remove this person from the project?',
  'Postęp projektu': 'Project progress', 'Zadania wymagające uwagi': 'Tasks that need attention',
  'Najnowsze zadania': 'Recent tasks', 'Kliknij zadanie, aby zobaczyć pełny opis': 'Select a task to view its full description',
  'Wkrótce do wykonania': 'Upcoming deadlines', 'Niezakończone zadania z terminem': 'Open tasks with a due date',
  'Zespół': 'Team', 'Uczestnicy i ich role': 'Members and their roles',
  'W tym projekcie nie ma jeszcze zadań.': 'This project has no tasks yet.',
  'Brak zbliżających się terminów.': 'No upcoming deadlines.', 'Nikt nie został jeszcze dodany.': 'No members have been added yet.',
  'Zaloguj się, aby wrócić do swoich projektów.': 'Sign in to return to your projects.',
  'Zarejestruj się, aby zacząć pracę z zespołem.': 'Sign up to start working with your team.',
  'Wpisz swoje imię': 'Enter your name', 'Co najmniej 6 znaków': 'At least 6 characters',
  'Logowanie...': 'Signing in...', 'Rejestracja...': 'Creating account...', 'Zaloguj się': 'Sign in',
  'Zarejestruj': 'Sign up', 'Nie masz jeszcze konta?': "Don't have an account?", 'Masz już konto?': 'Already have an account?',
  'Lub': 'Or', 'Otwórz wersję demo bez serwera': 'Open demo without a server',
  'Dane demo są zapisywane tylko w tej przeglądarce.': 'Demo data is saved only in this browser.',
  'Serwer nie zwrócił tokenu dostępu.': 'The server did not return an access token.',
  'Nie udało się zalogować.': 'Sign-in failed.', 'Witaj ponownie': 'Welcome back', 'Utwórz konto': 'Create an account',
  'Szukaj...': 'Search...', 'Liczba zadań': 'Number of tasks', 'Do wykonania': 'Open tasks',
  'Ukończono': 'Completed', 'Aktywne osoby': 'Active people', 'Kategorie zadań': 'Task categories',
  'Ostatnie zmiany w przestrzeni roboczej': 'Latest changes in your workspace',
  'Osoby w projekcie': 'People on this project', 'Dzisiaj': 'Today', 'Zadania otwarte': 'Open tasks',
  'Odwołaj': 'Cancel', 'Wszystkie zadania': 'All tasks',
};

const extraEnglish = {
  'Aktywni członkowie zespołu': 'Active team members',
  'Obszary pracy': 'Work areas',
  'Hasło': 'Password',
  'Adres e-mail': 'Email',
  'Imię i nazwisko': 'Full name',
  'Otwórz menu': 'Open menu',
  'Zamknij menu': 'Close menu',
  'Dodaj zadanie': 'Add task',
  'Do zrobienia': 'To do',
  'Szybki przegląd projektu i zespołu.': 'A quick overview of the project and team.',
  'Zadanie': 'Task',
  'Nie znaleziono zadań. Przenieś zadanie tutaj lub utwórz nowe.': 'No tasks here. Move a task here or create a new one.',
  'Czy na pewno usunąć tę grupę?': 'Delete this group?',
  'Brak grup': 'No groups yet',
  'Wybierz kolor': 'Choose color',
  'gotowe': 'done',
  'zadań': 'tasks',
  'uczestników': 'members',
  'w trakcie': 'in progress',
  'z': 'of',
  'Usuń uczestnika': 'Remove member',
  'Przejdź do wszystkich grup': 'Back to groups',
};
const contentTranslations = {
  'Set up JWT authentication': 'Skonfiguruj uwierzytelnianie JWT',
  'Create project board': 'Utwórz tablicę projektu',
  'Design empty states': 'Zaprojektuj widoki pustej listy',
  'Task filtering': 'Filtrowanie zadań', 'Project roles': 'Role w projekcie',
  'Responsive layout': 'Responsywny układ', 'Color tokens': 'Paleta kolorów',
  'Implement registration and login endpoints.': 'Dodaj endpointy rejestracji i logowania.',
  'Build the main kanban workspace.': 'Zbuduj główną tablicę Kanban.',
  'Add clear states for empty task lists.': 'Dodaj czytelne widoki pustych list zadań.',
  'Add status, priority and assignee filters.': 'Dodaj filtrowanie według statusu, priorytetu i osoby.',
  'Implement role permissions.': 'Wprowadź uprawnienia ról.',
  'Make workspace comfortable on smaller screens.': 'Dostosuj przestrzeń roboczą do mniejszych ekranów.',
  'Finalize design system variables.': 'Dopracuj zmienne systemu projektowego.',
  'Backend': 'Zaplecze', 'Frontend': 'Frontend', 'Design': 'Projektowanie', 'General': 'Ogólne',
};
const roleTranslations = { Owner: 'Właściciel', Admin: 'Administrator', Editor: 'Redaktor', Member: 'Członek', Viewer: 'Obserwator' };
const russian = {
  'Obszar roboczy': 'Рабочее пространство', 'Projekty': 'Проекты', 'Szukaj zadań...': 'Поиск задач...', 'Powiadomienia': 'Уведомления', 'Wyloguj': 'Выйти',
  'Zmień język': 'Сменить язык', 'Przegląd': 'Обзор', 'Zadania': 'Задачи', 'Grupy': 'Группы', 'Uczestnicy': 'Участники',
  'Wszystkie grupy': 'Все группы', 'Wszystkie priorytety': 'Любой приоритет', 'Wysoki': 'Высокий', 'Średni': 'Средний', 'Niski': 'Низкий',
  'Do zrobienia': 'К выполнению', 'W trakcie': 'В работе', 'Gotowe': 'Готово', 'Filtry': 'Фильтры', 'Nowe zadanie': 'Новая задача', 'Utwórz zadanie': 'Создать задачу',
  'Zapisz zadanie': 'Сохранить задачу', 'Edytuj zadanie': 'Редактировать задачу', 'Opis': 'Описание', 'Nie dodano jeszcze opisu.': 'Описание пока не добавлено.',
  'Termin': 'Срок', 'Bez terminu': 'Без срока', 'Osoba odpowiedzialna': 'Исполнитель', 'Wykonawcy': 'Исполнители', 'Nie przypisano': 'Не назначено',
  'Priorytet': 'Приоритет', 'Status': 'Статус', 'Grupa': 'Группа', 'Tytuł': 'Название', 'Dodaj szczegóły, wymagania i kryteria akceptacji': 'Добавьте подробности и критерии приёмки',
  'Co trzeba zrobić?': 'Что нужно сделать?', 'Zamknij': 'Закрыть', 'Edytuj': 'Изменить', 'Usuń': 'Удалить', 'Anuluj': 'Отмена',
  'Czy na pewno usunąć to zadanie?': 'Удалить эту задачу?', 'Nie znaleziono zadań. Przenieś zadanie tutaj lub utwórz nowe.': 'Здесь пока нет задач. Переместите задачу сюда или создайте новую.',
  'Tablica projektu': 'Доска проекта', 'Planuj pracę, przypisuj osoby i śledź postęp.': 'Планируйте работу, назначайте исполнителей и отслеживайте прогресс.',
  'Osobna tablica grupy z jej zadaniami.': 'Отдельная доска задач этой группы.', 'Bez grupy': 'Без группы', 'Wykonawca': 'Исполнитель', 'Wszyscy wykonawcy': 'Все исполнители',
  'Spróbuj ponownie': 'Повторить', 'Ładowanie zadań…': 'Загрузка задач…', 'Można wybrać kilka': 'Можно выбрать несколько', 'Zapisuję…': 'Сохраняю…', 'Bez wykonawcy': 'Без исполнителя',
  'Dodaj zadanie': 'Добавить задачу', 'z': 'из', 'zadań': 'задач', 'Nie udało się załadować zadań.': 'Не удалось загрузить задачи.',
  'Postęp projektu': 'Прогресс проекта', 'Zadania otwarte': 'Открытые задачи', 'Ukończono': 'Завершено', 'Uczestnicy i ich role': 'Участники и их роли',
  'Szybki przegląd projektu i zespołu.': 'Краткий обзор проекта и команды.', 'Najnowsze zadania': 'Последние задачи', 'Wkrótce do wykonania': 'Ближайшие сроки',
  'W tym projekcie nie ma jeszcze zadań.': 'В этом проекте пока нет задач.', 'Brak zbliżających się terminów.': 'Нет ближайших сроков.',
  'Utwórz projekt': 'Создать проект', 'Nazwa projektu': 'Название проекта', 'Krótki opis': 'Краткое описание', 'Utwórz': 'Создать', 'Zespół': 'Команда', 'Grupa': 'Группа',
  'Zadanie': 'Задача', 'Wszystkie zadania': 'Все задачи', 'Czy na pewno usunąć tę grupę?': 'Удалить эту группу?',
};
const russianContent = {
  'Set up JWT authentication': 'Настроить JWT-аутентификацию', 'Create project board': 'Создать доску проекта', 'Design empty states': 'Спроектировать пустые состояния',
  'Task filtering': 'Фильтры задач', 'Project roles': 'Роли проекта', 'Responsive layout': 'Адаптивная вёрстка', 'Color tokens': 'Цветовые токены',
  'Implement registration and login endpoints.': 'Реализовать регистрацию и вход.', 'Build the main kanban workspace.': 'Создать основную канбан-доску.',
  'Add clear states for empty task lists.': 'Добавить понятное пустое состояние списка задач.', 'Add status, priority and assignee filters.': 'Добавить фильтры по статусу, приоритету и исполнителю.',
  'Implement role permissions.': 'Реализовать права ролей.', 'Make workspace comfortable on smaller screens.': 'Адаптировать интерфейс для небольших экранов.', 'Finalize design system variables.': 'Завершить настройку дизайн-системы.',
  Backend: 'Бэкенд', Frontend: 'Фронтенд', Design: 'Дизайн', General: 'Общее',
};

export function LanguageProvider({ children }) {
  const [language, setLanguage] = useState(() => localStorage.getItem('crewsy_language') === 'ru' ? 'ru' : 'pl');
  useEffect(() => {
    document.documentElement.lang = language;
    document.title = language === 'pl' ? 'Crewsy — zadania zespołu' : 'Crewsy — задачи команды';
    localStorage.setItem('crewsy_language', language);
  }, [language]);
  const value = useMemo(() => ({
    language,
    setLanguage,
    toggleLanguage: () => setLanguage((current) => current === 'pl' ? 'ru' : 'pl'),
    t: (text) => language === 'ru' ? (russian[text] || text) : text,
    content: (text) => language === 'pl' ? (contentTranslations[text] || roleTranslations[text] || text) : (russianContent[text] || text),
    locale: language === 'pl' ? 'pl-PL' : 'ru-RU',
  }), [language]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguage() {
  const value = useContext(LanguageContext);
  if (!value) throw new Error('useLanguage must be used inside LanguageProvider');
  return value;
}





