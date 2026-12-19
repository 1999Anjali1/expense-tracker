import { JsonPipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { LucideChevronLeft, LucideChevronRight, LucidePencil, LucidePlus, LucideReceipt, LucideTrash2 } from '@lucide/angular';

import { I18nService } from '../../core/i18n/i18n.service';
import { ThemeService } from '../../core/theme.service';
import {
  Badge,
  ButtonDirective,
  Card,
  ConfirmService,
  EmptyState,
  IconButton,
  SearchField,
  SelectField,
  SelectOption,
  TextField,
} from '../../shared/ui';

/**
 * /ui: every shared component on one page (a small "style guide"), to check them in light,
 * dark and Arabic. Not in the menu; it shows no user data.
 */
@Component({
  selector: 'app-ui-kit',
  imports: [
    Badge, ButtonDirective, Card, EmptyState, IconButton, JsonPipe, LucidePlus, ReactiveFormsModule,
    SearchField, SelectField, TextField,
  ],
  templateUrl: './ui-kit.html',
})
export class UiKitPage {
  protected readonly theme = inject(ThemeService);
  protected readonly i18n = inject(I18nService);
  private readonly confirm = inject(ConfirmService);

  protected readonly Pencil = LucidePencil;
  protected readonly Trash = LucideTrash2;
  protected readonly Previous = LucideChevronLeft;
  protected readonly Next = LucideChevronRight;
  protected readonly Receipt = LucideReceipt;

  protected readonly categories: SelectOption<string>[] = [
    { value: 'Food', label: 'Food' },
    { value: 'Transport', label: 'Transport' },
    { value: 'Bills', label: 'Bills' },
  ];
  protected readonly accounts: SelectOption<number | null>[] = [
    { value: null, label: 'No account' },
    { value: 1, label: 'Cash' },
    { value: 2, label: 'QNB card' },
  ];

  protected readonly form = inject(FormBuilder).group({
    description: ['Karak tea', Validators.required],
    amount: [12.5 as number | null, [Validators.required, Validators.min(0.01)]],
    category: ['Food'],
    account_id: [2 as number | null],
    search: [''],
  });

  protected readonly answer = signal('');

  protected async askDelete(): Promise<void> {
    const yes = await this.confirm.ask({
      title: 'Delete "Karak tea"?',
      message: 'This cannot be undone.',
      danger: true,
    });
    this.answer.set(yes ? 'You chose Delete' : 'You chose Cancel');
  }
}
