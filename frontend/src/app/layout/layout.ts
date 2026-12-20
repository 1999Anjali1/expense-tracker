import { Component } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { TranslatePipe } from '../core/i18n/translate.pipe';

/** The frame around every logged-in page: a sidebar menu on the left, the page on the right. */
@Component({
  selector: 'app-layout',
  imports: [RouterLink, RouterLinkActive, RouterOutlet, TranslatePipe],
  templateUrl: './layout.html',
  styleUrl: './layout.css',
})
export class Layout {
  protected readonly links = [
    { path: '/dashboard', label: 'Dashboard', icon: '🏠' },
    { path: '/expenses', label: 'Expenses', icon: '📋' },
    { path: '/import', label: 'Import', icon: '📥' },
    { path: '/sms', label: 'Bank SMS', icon: '📩' },
    { path: '/accounts', label: 'Accounts', icon: '🏦' },
    { path: '/budgets', label: 'Budgets', icon: '🎯' },
    { path: '/categories', label: 'Categories & tags', icon: '🏷️' },
    { path: '/goals', label: 'Goals', icon: '🏆' },
    { path: '/loans', label: 'Loans', icon: '💳' },
    { path: '/recurring', label: 'Recurring', icon: '🔁' },
    { path: '/income', label: 'Income', icon: '💵' },
    { path: '/calendar', label: 'Calendar', icon: '📅' },
    { path: '/reports', label: 'Reports', icon: '📊' },
    { path: '/household', label: 'Household', icon: '👪' },
    { path: '/settings', label: 'Settings', icon: '⚙️' },
  ];
}
