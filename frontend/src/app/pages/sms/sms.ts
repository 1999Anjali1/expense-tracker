import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import {
  LucideCheck,
  LucideCircleAlert,
  LucideCopy,
  LucideMessageSquareText,
  LucidePencil,
  LucideTrash2,
} from '@lucide/angular';

import { errorMessage } from '../../core/api-error';
import { CategoryService } from '../../core/category.service';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { SmsLinkCreated, SmsLinkStatus, SmsMessage, SmsResult, SmsStatus } from '../../core/models';
import { SmsService } from '../../core/sms.service';
import {
  Badge,
  ButtonDirective,
  Card,
  ConfirmService,
  EmptyState,
  IconButton,
  SelectField,
  SelectOption,
  TextField,
  PageHeader,
} from '../../shared/ui';

type Phone = 'iphone' | 'android';

/**
 * Bank SMS: link a phone (iPhone Shortcuts or Android MacroDroid sends each bank SMS here),
 * paste an SMS by hand, and see what every SMS became: added, waiting for a check, ignored or
 * removed. Wrong or spam ones are removed with one click; the reason can be edited.
 */
@Component({
  selector: 'app-sms',
  imports: [PageHeader, 
    Badge, ButtonDirective, Card, EmptyState, FormsModule, IconButton, LucideCheck, LucideCircleAlert,
    LucideMessageSquareText, SelectField, TextField, TranslatePipe,
  ],
  templateUrl: './sms.html',
})
export class SmsPage implements OnInit {
  private readonly api = inject(SmsService);
  private readonly confirm = inject(ConfirmService);
  protected readonly i18n = inject(I18nService);
  protected readonly cats = inject(CategoryService);

  protected readonly Pencil = LucidePencil;
  protected readonly Trash = LucideTrash2;
  protected readonly copyIcon = LucideCopy;

  protected readonly link = signal<SmsLinkStatus | null>(null);
  protected readonly created = signal<SmsLinkCreated | null>(null);
  protected readonly phone = signal<Phone>('iphone');
  protected readonly copied = signal('');

  protected readonly pasteText = signal('');
  protected readonly pasteResult = signal<SmsResult | null>(null);

  protected readonly tab = signal<SmsStatus>('added');
  protected readonly messages = signal<SmsMessage[]>([]);
  protected readonly counts = signal<Partial<Record<SmsStatus, number>>>({});
  protected readonly loading = signal(false);
  protected readonly busy = signal(false);
  protected readonly error = signal('');
  protected readonly message = signal('');

  protected readonly editingId = signal<number | null>(null);
  protected editDescription = '';
  protected editCategory = '';

  protected readonly tabs: { status: SmsStatus; label: string }[] = [
    { status: 'added', label: 'Added' },
    { status: 'check', label: 'Please check' },
    { status: 'ignored', label: 'Ignored' },
    { status: 'removed', label: 'Removed' },
  ];

  protected readonly categoryOptions = computed((): SelectOption<string>[] => {
    this.i18n.lang();
    return this.cats.allNames().map((name) => ({ value: name, label: this.i18n.t(name) }));
  });

  ngOnInit(): void {
    this.cats.ensureLoaded();
    this.api.linkStatus().subscribe({ next: (status) => this.link.set(status) });
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.api.list(this.tab()).subscribe({
      next: (list) => {
        this.messages.set(list.messages);
        this.counts.set(list.counts);
        this.loading.set(false);
      },
      error: (error) => {
        this.error.set(errorMessage(error));
        this.loading.set(false);
      },
    });
  }

  protected show(status: SmsStatus): void {
    this.tab.set(status);
    this.editingId.set(null);
    this.load();
  }

  // ---------- Linking the phone ----------

  protected makeKey(): void {
    this.busy.set(true);
    this.api.createLink().subscribe({
      next: (created) => {
        this.created.set(created);
        this.link.set({ enabled: true, created_at: new Date().toISOString(), last_used_at: null });
        this.busy.set(false);
      },
      error: (error) => {
        this.error.set(errorMessage(error));
        this.busy.set(false);
      },
    });
  }

  protected async unlink(): Promise<void> {
    const yes = await this.confirm.ask({
      title: this.i18n.t('Unlink the phone?'),
      message: this.i18n.t('Its key stops working at once. The SMS already received stay.'),
      confirmText: this.i18n.t('Unlink'),
      danger: true,
    });
    if (!yes) return;
    this.api.deleteLink().subscribe(() => {
      this.link.set({ enabled: false, created_at: null, last_used_at: null });
      this.created.set(null);
    });
  }

  protected copy(text: string, what: string): void {
    void navigator.clipboard?.writeText(text).then(() => {
      this.copied.set(what);
      setTimeout(() => this.copied.set(''), 2000);
    });
  }

  // ---------- Paste ----------

  protected paste(): void {
    const text = this.pasteText().trim();
    if (!text) return;
    this.busy.set(true);
    this.api.paste(text).subscribe({
      next: (result) => {
        this.pasteResult.set(result);
        this.pasteText.set('');
        this.busy.set(false);
        this.tab.set(result.status);
        this.load();
      },
      error: (error) => {
        this.error.set(errorMessage(error));
        this.busy.set(false);
      },
    });
  }

  // ---------- Actions on one SMS ----------

  protected async remove(sms: SmsMessage): Promise<void> {
    if (sms.status === 'added') {
      const yes = await this.confirm.ask({
        title: this.i18n.t('Remove "{name}"?', { name: sms.description || sms.merchant || '' }),
        message: this.i18n.t('The expense is deleted. The SMS stays in the Removed list, so you can add it again.'),
        confirmText: this.i18n.t('Remove'),
        danger: true,
      });
      if (!yes) return;
    }
    this.api.remove(sms.id).subscribe({
      next: () => {
        this.message.set(this.i18n.t('Removed.'));
        this.load();
      },
      error: (error) => this.error.set(errorMessage(error)),
    });
  }

  protected add(sms: SmsMessage): void {
    this.api.add(sms.id).subscribe({
      next: () => {
        this.message.set(this.i18n.t('Added as an expense.'));
        this.load();
      },
      error: (error) => this.error.set(errorMessage(error)),
    });
  }

  protected startEdit(sms: SmsMessage): void {
    this.editingId.set(sms.id);
    this.editDescription = sms.description ?? '';
    this.editCategory = sms.category ?? 'Other';
  }

  protected saveEdit(sms: SmsMessage): void {
    const description = this.editDescription.trim();
    if (!description) return;
    this.api.update(sms.id, { description, category: this.editCategory }).subscribe({
      next: (updated) => {
        this.messages.update((list) => list.map((item) => (item.id === updated.id ? updated : item)));
        this.editingId.set(null);
        this.message.set(this.i18n.t('Saved. {shop} will get this category next time.', { shop: sms.merchant ?? '' }));
      },
      error: (error) => this.error.set(errorMessage(error)),
    });
  }

  // ---------- Showing ----------

  /** "19 Dec 2026, 18:14" in the user's language; only the date when the SMS had no time. */
  /** A refund or money received: shown in green with a + */
  protected moneyIn(sms: SmsMessage): boolean {
    return sms.kind === 'refund' || sms.kind === 'income';
  }

  protected when(sms: SmsMessage): string {
    const value = new Date(sms.paid_at ?? sms.received_at);
    const noTime = sms.paid_at !== null && value.getHours() === 0 && value.getMinutes() === 0;
    return value.toLocaleString(this.i18n.locale(), noTime ? { dateStyle: 'medium' } : { dateStyle: 'medium', timeStyle: 'short' });
  }

  protected since(value: string | null): string {
    return value ? new Date(value).toLocaleString(this.i18n.locale(), { dateStyle: 'medium', timeStyle: 'short' }) : '';
  }
}
