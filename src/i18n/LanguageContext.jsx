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

export function LanguageProvider({ children }) {
  const [language, setLanguage] = useState(() => localStorage.getItem('crewsy_language') === 'en' ? 'en' : 'pl');
  useEffect(() => {
    document.documentElement.lang = language;
    document.title = language === 'pl' ? 'Crewsy — zadania zespołu' : 'Crewsy — team tasks';
    localStorage.setItem('crewsy_language', language);
  }, [language]);
  const value = useMemo(() => ({
    language,
    setLanguage,
    toggleLanguage: () => setLanguage((current) => current === 'pl' ? 'en' : 'pl'),
    t: (text) => language === 'en' ? (english[text] || extraEnglish[text] || text) : text,
    content: (text) => language === 'pl' ? (contentTranslations[text] || roleTranslations[text] || text) : text,
    locale: language === 'pl' ? 'pl-PL' : 'en-US',
  }), [language]);
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguage() {
  const value = useContext(LanguageContext);
  if (!value) throw new Error('useLanguage must be used inside LanguageProvider');
  return value;
}





