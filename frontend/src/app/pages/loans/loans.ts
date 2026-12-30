import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, FormsModule, ReactiveFormsModule, Validators } from '@angular/forms';
import { Subject, debounceTime } from 'rxjs';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';

import { ChartView } from '../../components/chart-view/chart-view';
import { errorMessage } from '../../core/api-error';
import { AuthService } from '../../core/auth.service';
import { payoffChartConfig } from '../../core/charts';
import { LoanService } from '../../core/loan.service';
import { Loan, LoanPlan, PayoffStrategy, StrategyResult, LoanInput } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { PageHeader } from '../../shared/ui';

const NAMES: Record<PayoffStrategy, string> = {
  minimum: 'Only the monthly payments',
  avalanche: 'Avalanche: highest rate first',
  snowball: 'Snowball: smallest balance first',
};
const COLORS: Record<PayoffStrategy, string> = { minimum: '#8395a7', avalanche: '#2e86de', snowball: '#10ac84' };

/** "37 months" -> "3 years 1 month" */
export function duration(months: number | null): string {
  if (months === null) {
    return 'never (the payments do not cover the interest)';
  }
  const years = Math.floor(months / 12);
  const rest = months % 12;
  const parts = [];
  if (years) {
    parts.push(`${years} year${years === 1 ? '' : 's'}`);
  }
  if (rest || !years) {
    parts.push(`${rest} month${rest === 1 ? '' : 's'}`);
  }
  return parts.join(' ');
}

@Component({
  selector: 'app-loans',
  imports: [PageHeader, ChartView, FormsModule, MoneyPipe, ReactiveFormsModule],
  templateUrl: './loans.html',
  styleUrl: './loans.css',
})
export class LoansPage implements OnInit {
  private readonly api = inject(LoanService);
  private readonly auth = inject(AuthService);

  protected readonly names = NAMES;
  protected readonly duration = duration;
  protected readonly loans = signal<Loan[]>([]);
  protected readonly plan = signal<LoanPlan | null>(null);
  protected readonly extra = signal(0);
  protected readonly editing = signal<Loan | null>(null);
  protected readonly error = signal('');
  protected readonly message = signal('');
  private readonly extraChanged = new Subject<void>();

  protected readonly form = inject(FormBuilder).nonNullable.group({
    name: ['', [Validators.required, Validators.maxLength(60)]],
    balance: [null as number | null, [Validators.required, Validators.min(0.01)]],
    annual_rate: [null as number | null, [Validators.required, Validators.min(0), Validators.max(100)]],
    monthly_payment: [null as number | null, [Validators.required, Validators.min(0.01)]],
  });

  protected readonly best = computed<StrategyResult | null>(() => {
    const plan = this.plan();
    return plan?.strategies.find((s) => s.strategy === plan.recommended) ?? null;
  });

  protected readonly chart = computed(() => {
    const plan = this.plan();
    if (!plan || !this.loans().length) {
      return null;
    }
    // With no extra money the three lines are the same: show one
    const shown = plan.extra > 0 ? plan.strategies : plan.strategies.slice(0, 1);
    return payoffChartConfig(
      shown.map((s) => ({ label: NAMES[s.strategy], balances: s.balances, color: COLORS[s.strategy] })),
      this.auth.currency(),
    );
  });

  constructor() {
    // Typing in "extra per month": ask for a new plan once typing stops
    this.extraChanged.pipe(debounceTime(300), takeUntilDestroyed()).subscribe(() => this.loadPlan());
  }

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.api.list().subscribe({
      next: (loans) => this.loans.set(loans),
      error: (err) => this.error.set(errorMessage(err)),
    });
    this.loadPlan();
  }

  loadPlan(): void {
    this.api.plan(Math.max(0, Number(this.extra()) || 0)).subscribe({
      next: (plan) => this.plan.set(plan),
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  setExtra(value: number): void {
    this.extra.set(value);
    this.extraChanged.next();
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const editing = this.editing();
    // Validation above made sure the amounts are filled in
    const data = this.form.getRawValue() as LoanInput;
    const request = editing ? this.api.update(editing.id, data) : this.api.create(data);
    request.subscribe({
      next: (loan) => {
        this.message.set(`${editing ? 'Saved' : 'Added'} "${loan.name}".`);
        this.error.set('');
        this.cancel();
        this.load();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  edit(loan: Loan): void {
    this.editing.set(loan);
    this.form.setValue({ name: loan.name, balance: loan.balance, annual_rate: loan.annual_rate, monthly_payment: loan.monthly_payment });
  }

  cancel(): void {
    this.editing.set(null);
    this.form.reset({ name: '', balance: null, annual_rate: null, monthly_payment: null });
  }

  remove(loan: Loan): void {
    if (!confirm(`Delete "${loan.name}"?`)) {
      return;
    }
    this.api.delete(loan.id).subscribe({
      next: () => {
        this.message.set(`Deleted "${loan.name}".`);
        this.load();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  monthName(date: string | null): string {
    if (!date) {
      return 'never';
    }
    const [year, month] = date.split('-').map(Number);
    return new Date(year, month - 1, 1).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' });
  }
}
