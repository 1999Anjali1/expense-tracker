import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';

import { errorMessage } from '../../core/api-error';
import { AuthService } from '../../core/auth.service';
import { ExpenseService } from '../../core/expense.service';
import { HouseholdService } from '../../core/household.service';
import { BuiltInCategory, Debt, Household, Settlement, SharedExpense } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { DayPipe } from '../../core/day.pipe';
import { PageHeader, TextField } from '../../shared/ui';

function localDate(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}

@Component({
  selector: 'app-household',
  imports: [TranslatePipe, DayPipe, PageHeader, TextField, FormsModule, MoneyPipe],
  templateUrl: './household.html',
  styleUrl: './household.css',
})
export class HouseholdPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly api = inject(HouseholdService);
  private readonly auth = inject(AuthService);
  private readonly expenseApi = inject(ExpenseService);

  protected readonly categories = signal<BuiltInCategory[]>([]);
  protected readonly household = signal<Household | null>(null);
  protected readonly loading = signal(true);
  protected readonly month = signal(localDate().slice(0, 7));
  protected readonly expenses = signal<SharedExpense[]>([]);
  protected readonly payments = signal<Settlement[]>([]);
  protected readonly message = signal('');
  protected readonly error = signal('');
  protected readonly inviteLink = signal('');

  // simple form fields (signals)
  protected readonly newName = signal('');
  protected readonly inviteEmail = signal('');
  protected readonly amount = signal<number | null>(null);
  protected readonly category = signal<BuiltInCategory>('Food');
  protected readonly description = signal('');
  protected readonly spentOn = signal(localDate());
  protected readonly paidBy = signal<number>(0);
  protected readonly splitWith = signal<Set<number>>(new Set());

  protected readonly myId = computed(() => this.auth.user()?.id ?? 0);
  protected readonly isOwner = computed(() => this.household()?.my_role === 'owner');
  protected readonly me = computed(() => this.household()?.members.find((m) => m.user_id === this.myId()));
  protected readonly monthTotal = computed(() => this.expenses().reduce((sum, e) => sum + e.amount, 0));
  protected readonly myShare = computed(() =>
    this.expenses().reduce((sum, e) => sum + (e.shares.find((s) => s.user_id === this.myId())?.amount ?? 0), 0),
  );

  ngOnInit(): void {
    this.expenseApi.builtInCategories().subscribe((list) => this.categories.set(list));
    this.load();
  }

  load(): void {
    this.api.get().subscribe({
      next: (household) => {
        this.household.set(household);
        this.loading.set(false);
        if (household) {
          this.resetExpenseForm(household);
          this.loadLists();
        }
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.loading.set(false);
      },
    });
  }

  private loadLists(): void {
    this.api.expenses(this.month()).subscribe((list) => this.expenses.set(list));
    this.api.settlements().subscribe((list) => this.payments.set(list));
  }

  private resetExpenseForm(household: Household): void {
    this.paidBy.set(this.myId());
    this.splitWith.set(new Set(household.members.map((m) => m.user_id)));
    this.amount.set(null);
    this.description.set('');
  }

  /** "You", the member's email, or "Former member" for someone who deleted their account. */
  name(userId: number | null): string {
    if (userId === this.myId()) return this.i18n.t('You');
    return this.household()?.members.find((m) => m.user_id === userId)?.email ?? this.i18n.t('Former member');
  }

  private done(text: string): void {
    this.message.set(text);
    this.error.set('');
    this.load();
  }

  private failed(err: unknown): void {
    this.error.set(errorMessage(err));
    this.message.set('');
  }

  // ----- create / rename / delete / leave -----
  create(): void {
    if (!this.newName().trim()) return;
    this.api.create(this.newName()).subscribe({ next: () => this.done(this.i18n.t('Household created. Now invite someone.')), error: (e) => this.failed(e) });
  }

  rename(): void {
    const name = prompt(this.i18n.t('New name for the household'), this.household()?.name ?? '');
    if (!name?.trim()) return;
    this.api.rename(name).subscribe({ next: () => this.done(this.i18n.t('Renamed.')), error: (e) => this.failed(e) });
  }

  deleteHousehold(): void {
    if (!confirm(this.i18n.t('Delete the household with ALL its shared expenses and payments, for everyone?'))) return;
    this.api.delete().subscribe({ next: () => this.done(this.i18n.t('Household deleted.')), error: (e) => this.failed(e) });
  }

  leave(): void {
    if (!confirm(this.i18n.t('Leave this household?'))) return;
    this.api.leave().subscribe({ next: () => this.done(this.i18n.t('You left the household.')), error: (e) => this.failed(e) });
  }

  // ----- members and invites (owner) -----
  invite(): void {
    const email = this.inviteEmail().trim();
    if (!email) return;
    this.api.invite(email).subscribe({
      next: (invite) => {
        this.inviteLink.set(invite.link ?? '');
        this.inviteEmail.set('');
        this.done(
          this.i18n.t(
            invite.emailed
              ? 'Invite sent to {email}. You can also copy the link below.'
              : 'Invite ready for {email}. Copy the link below and send it to them.',
            { email: invite.email },
          ),
        );
      },
      error: (e) => this.failed(e),
    });
  }

  copyLink(): void {
    navigator.clipboard?.writeText(this.inviteLink()).then(() => this.message.set(this.i18n.t('Link copied.')));
  }

  cancelInvite(id: number): void {
    this.api.cancelInvite(id).subscribe({ next: () => this.done(this.i18n.t('Invite cancelled.')), error: (e) => this.failed(e) });
  }

  makeOwner(userId: number): void {
    if (!confirm(this.i18n.t('Make {name} the owner? You will become a member.', { name: this.name(userId) }))) return;
    this.api.makeOwner(userId).subscribe({ next: () => this.done(this.i18n.t('Ownership handed over.')), error: (e) => this.failed(e) });
  }

  remove(userId: number): void {
    if (!confirm(this.i18n.t('Remove {name} from the household?', { name: this.name(userId) }))) return;
    this.api.removeMember(userId).subscribe({ next: () => this.done(this.i18n.t('Member removed.')), error: (e) => this.failed(e) });
  }

  // ----- shared expenses -----
  toggleSplit(userId: number): void {
    const next = new Set(this.splitWith());
    if (next.has(userId)) next.delete(userId);
    else next.add(userId);
    this.splitWith.set(next);
  }

  addExpense(): void {
    const amount = this.amount() ?? 0;
    if (!(amount > 0) || !this.description().trim() || this.splitWith().size === 0) {
      this.error.set(this.i18n.t('Enter an amount, a description and at least one person to split with.'));
      this.message.set('');
      return;
    }
    this.api
      .addExpense({
        amount,
        category: this.category(),
        description: this.description(),
        spent_on: this.spentOn(),
        paid_by_id: this.paidBy(),
        split_between: [...this.splitWith()],
      })
      .subscribe({ next: () => this.done(this.i18n.t('Shared expense added.')), error: (e) => this.failed(e) });
  }

  canChange(createdBy: number | null): boolean {
    return createdBy === this.myId() || this.isOwner();
  }

  deleteExpense(expense: SharedExpense): void {
    if (!confirm(this.i18n.t('Delete "{name}"?', { name: expense.description }))) return;
    this.api.deleteExpense(expense.id).subscribe({ next: () => this.done(this.i18n.t('Deleted.')), error: (e) => this.failed(e) });
  }

  changeMonth(month: string): void {
    this.month.set(month || localDate().slice(0, 7));
    this.loadLists();
  }

  shareOf(expense: SharedExpense): number {
    return expense.shares.find((s) => s.user_id === this.myId())?.amount ?? 0;
  }

  // ----- settling up -----
  payDebt(debt: Debt): void {
    if (!confirm(this.i18n.t('Record that you paid {name} this amount?', { name: this.name(debt.to_user_id) }))) return;
    this.api.pay(debt.to_user_id, debt.amount).subscribe({ next: () => this.done(this.i18n.t('Payment recorded.')), error: (e) => this.failed(e) });
  }

  deletePayment(payment: Settlement): void {
    if (!confirm(this.i18n.t('Delete this payment?'))) return;
    this.api.deleteSettlement(payment.id).subscribe({ next: () => this.done(this.i18n.t('Payment deleted.')), error: (e) => this.failed(e) });
  }
}
