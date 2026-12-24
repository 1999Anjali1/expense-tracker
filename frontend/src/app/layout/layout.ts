import { Component, ElementRef, inject, viewChild } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import {
  LucideBanknote,
  LucideCalendarDays,
  LucideChartColumn,
  LucideCreditCard,
  LucideDownload,
  LucideDynamicIcon,
  LucideHouse,
  LucideIconInput,
  LucideLandmark,
  LucideLayoutGrid,
  LucideList,
  LucideMessageSquareText,
  LucidePlus,
  LucideRepeat,
  LucideSettings,
  LucideTags,
  LucideTarget,
  LucideTrophy,
  LucideUsers,
  LucideX,
} from '@lucide/angular';
import { filter } from 'rxjs';

import { QuickAdd } from '../components/quick-add/quick-add';
import { ToastHost } from '../components/toast/toast';
import { TranslatePipe } from '../core/i18n/translate.pipe';
import { QuickAddService } from '../core/quick-add.service';
import { SmsService } from '../core/sms.service';

interface MenuLink {
  path: string;
  label: string;
  icon: LucideIconInput;
}

interface MenuGroup {
  title: string; // '' = no heading
  links: MenuLink[];
}

/**
 * The frame around every logged-in page.
 * - Computer: a grouped menu on the side, the page next to it.
 * - Phone: a floating tab bar at the bottom (Home, Expenses, ➕, SMS, More); "More" opens a sheet
 *   with every other page.
 */
@Component({
  selector: 'app-layout',
  imports: [LucideDynamicIcon, LucideLayoutGrid, LucidePlus, LucideX, QuickAdd, RouterLink, RouterLinkActive, RouterOutlet, ToastHost, TranslatePipe],
  templateUrl: './layout.html',
})
export class Layout {
  private readonly router = inject(Router);
  protected readonly quickAdd = inject(QuickAddService);
  private readonly sheet = viewChild<ElementRef<HTMLDialogElement>>('more');
  protected newSms = 0;

  protected readonly groups: MenuGroup[] = [
    {
      title: '',
      links: [
        { path: '/dashboard', label: 'Dashboard', icon: LucideHouse },
        { path: '/expenses', label: 'Expenses', icon: LucideList },
        { path: '/sms', label: 'Bank SMS', icon: LucideMessageSquareText },
      ],
    },
    {
      title: 'Money',
      links: [
        { path: '/income', label: 'Income', icon: LucideBanknote },
        { path: '/accounts', label: 'Accounts', icon: LucideLandmark },
        { path: '/loans', label: 'Loans', icon: LucideCreditCard },
      ],
    },
    {
      title: 'Plan',
      links: [
        { path: '/budgets', label: 'Budgets', icon: LucideTarget },
        { path: '/goals', label: 'Goals', icon: LucideTrophy },
        { path: '/recurring', label: 'Recurring', icon: LucideRepeat },
      ],
    },
    {
      title: 'Insights',
      links: [
        { path: '/reports', label: 'Reports', icon: LucideChartColumn },
        { path: '/calendar', label: 'Calendar', icon: LucideCalendarDays },
      ],
    },
    {
      title: 'Tools',
      links: [
        { path: '/import', label: 'Import', icon: LucideDownload },
        { path: '/categories', label: 'Categories & tags', icon: LucideTags },
        { path: '/household', label: 'Household', icon: LucideUsers },
        { path: '/settings', label: 'Settings', icon: LucideSettings },
      ],
    },
  ];

  /** The phone's tab bar: the most used pages (the rest is under More). */
  protected readonly tabs: MenuLink[] = [
    { path: '/dashboard', label: 'Home', icon: LucideHouse },
    { path: '/expenses', label: 'Expenses', icon: LucideList },
  ];
  protected readonly tabsAfterAdd: MenuLink[] = [{ path: '/sms', label: 'SMS', icon: LucideMessageSquareText }];

  constructor() {
    // Going to a page closes the More sheet
    this.router.events.pipe(filter((event) => event instanceof NavigationEnd)).subscribe(() => this.closeMore());
    // A small dot on SMS when something waits for a check
    inject(SmsService)
      .list('check')
      .subscribe({ next: (list) => (this.newSms = list.counts.check ?? 0), error: () => {} });
  }

  protected openMore(): void {
    this.sheet()?.nativeElement.showModal();
  }

  protected closeMore(): void {
    const sheet = this.sheet()?.nativeElement;
    if (sheet?.open) sheet.close();
  }
}
