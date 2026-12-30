import { Routes } from '@angular/router';

import { authGuard, guestGuard } from './core/auth.guards';

export const routes: Routes = [
  {
    path: 'login',
    title: 'Log in · Expense Tracker',
    canActivate: [guestGuard],
    loadComponent: () => import('./pages/login/login').then((m) => m.LoginPage),
  },
  {
    path: 'forgot-password',
    title: 'Forgot password · Expense Tracker',
    canActivate: [guestGuard],
    loadComponent: () => import('./pages/forgot-password/forgot-password').then((m) => m.ForgotPasswordPage),
  },
  {
    // no guard: the link from the email must work even if someone is logged in here
    path: 'reset-password',
    title: 'New password · Expense Tracker',
    loadComponent: () => import('./pages/reset-password/reset-password').then((m) => m.ResetPasswordPage),
  },
  {
    path: 'register',
    title: 'Create account · Expense Tracker',
    canActivate: [guestGuard],
    loadComponent: () => import('./pages/register/register').then((m) => m.RegisterPage),
  },
  {
    // Open to everybody, logged in or not: app stores and search engines need these addresses
    path: 'privacy',
    title: 'Privacy policy · Expense Tracker',
    loadComponent: () => import('./pages/privacy/privacy').then((m) => m.PrivacyPage),
  },
  {
    path: 'delete-account',
    title: 'Delete your account · Expense Tracker',
    loadComponent: () => import('./pages/delete-account/delete-account').then((m) => m.DeleteAccountPage),
  },
  {
    // The shared UI components on one page (style guide); no user data, so no login needed
    path: 'ui',
    title: 'UI components · Expense Tracker',
    loadComponent: () => import('./pages/ui-kit/ui-kit').then((m) => m.UiKitPage),
  },
  {
    // Every page in "children" is shown inside the layout (sidebar + page)
    path: '',
    canActivate: [authGuard],
    loadComponent: () => import('./layout/layout').then((m) => m.Layout),
    children: [
      { path: '', redirectTo: 'dashboard', pathMatch: 'full' },
      {
        path: 'dashboard',
        title: 'Dashboard · Expense Tracker',
        loadComponent: () => import('./pages/dashboard/dashboard').then((m) => m.DashboardPage),
      },
      {
        path: 'expenses',
        title: 'Expenses · Expense Tracker',
        loadComponent: () => import('./pages/expenses/expenses').then((m) => m.ExpensesPage),
      },
      {
        path: 'sms',
        title: 'Bank SMS · Expense Tracker',
        loadComponent: () => import('./pages/sms/sms').then((m) => m.SmsPage),
      },
      {
        path: 'loans',
        title: 'Loans · Expense Tracker',
        loadComponent: () => import('./pages/loans/loans').then((m) => m.LoansPage),
      },
      {
        path: 'goals',
        title: 'Goals · Expense Tracker',
        loadComponent: () => import('./pages/goals/goals').then((m) => m.GoalsPage),
      },
      {
        path: 'categories',
        title: 'Categories & tags · Expense Tracker',
        loadComponent: () => import('./pages/categories/categories').then((m) => m.CategoriesPage),
      },
      {
        path: 'recurring',
        title: 'Recurring · Expense Tracker',
        loadComponent: () => import('./pages/recurring/recurring').then((m) => m.RecurringPage),
      },
      {
        path: 'accounts',
        title: 'Accounts · Expense Tracker',
        loadComponent: () => import('./pages/accounts/accounts').then((m) => m.AccountsPage),
      },
      {
        path: 'import',
        title: 'Import · Expense Tracker',
        loadComponent: () => import('./pages/import/import').then((m) => m.ImportPage),
      },
      {
        path: 'budgets',
        title: 'Budgets · Expense Tracker',
        loadComponent: () => import('./pages/budgets/budgets').then((m) => m.BudgetsPage),
      },
      {
        path: 'calendar',
        title: 'Calendar · Expense Tracker',
        loadComponent: () => import('./pages/calendar/calendar').then((m) => m.CalendarPage),
      },
      {
        path: 'reports',
        title: 'Reports · Expense Tracker',
        loadComponent: () => import('./pages/reports/reports').then((m) => m.ReportsPage),
      },
      {
        path: 'income',
        title: 'Income · Expense Tracker',
        loadComponent: () => import('./pages/income/income').then((m) => m.IncomePage),
      },
      {
        path: 'household',
        title: 'Household · Expense Tracker',
        loadComponent: () => import('./pages/household/household').then((m) => m.HouseholdPage),
      },
      {
        path: 'household/join',
        title: 'Join a household · Expense Tracker',
        loadComponent: () => import('./pages/household-join/household-join').then((m) => m.HouseholdJoinPage),
      },
      {
        path: 'settings',
        title: 'Settings · Expense Tracker',
        loadComponent: () => import('./pages/settings/settings').then((m) => m.SettingsPage),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
