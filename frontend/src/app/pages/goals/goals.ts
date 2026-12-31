import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';

import { errorMessage } from '../../core/api-error';
import { GoalService } from '../../core/goal.service';
import { Contribution, Goal, GoalInput, GoalStatus } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { CountPipe } from '../../core/i18n/count';
import { DayPipe } from '../../core/day.pipe';
import { PageHeader } from '../../shared/ui';

const STATUS_TEXT: Record<GoalStatus, string> = {
  ON_TRACK: 'In progress',
  ACHIEVED: 'Achieved 🎉',
  OVERDUE: 'Date passed',
};

@Component({
  selector: 'app-goals',
  imports: [TranslatePipe, CountPipe, DayPipe, PageHeader, MoneyPipe, ReactiveFormsModule],
  templateUrl: './goals.html',
  styleUrl: './goals.css',
})
export class GoalsPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  private readonly api = inject(GoalService);

  protected readonly statusText = STATUS_TEXT;
  protected readonly goals = signal<Goal[]>([]);
  protected readonly editing = signal<Goal | null>(null);
  protected readonly historyFor = signal<number | null>(null);
  protected readonly history = signal<Contribution[]>([]);
  protected readonly loading = signal(true);
  protected readonly saving = signal(false);
  protected readonly message = signal('');
  protected readonly error = signal('');

  protected readonly totalSaved = computed(() => this.goals().reduce((sum, g) => sum + g.saved, 0));
  protected readonly totalTarget = computed(() => this.goals().reduce((sum, g) => sum + g.target_amount, 0));

  protected readonly form = inject(FormBuilder).nonNullable.group({
    name: ['', [Validators.required, Validators.maxLength(60)]],
    target_amount: [null as number | null, [Validators.required, Validators.min(1)]],
    target_date: [''],
    starting_amount: [0, Validators.min(0)],
  });

  ngOnInit(): void {
    this.load();
  }

  load(): void {
    this.api.list().subscribe({
      next: (goals) => {
        this.goals.set(goals);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.loading.set(false);
      },
    });
  }

  /** Put a changed goal back into the list without reloading everything. */
  private replace(updated: Goal): void {
    this.goals.update((list) => list.map((g) => (g.id === updated.id ? updated : g)));
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const value = this.form.getRawValue();
    const data: GoalInput = {
      name: value.name,
      target_amount: value.target_amount ?? 0,
      target_date: value.target_date || null,
    };
    const editing = this.editing();
    const request = editing
      ? this.api.update(editing.id, data)
      : this.api.create({ ...data, starting_amount: value.starting_amount || 0 });
    this.saving.set(true);
    this.error.set('');
    request.subscribe({
      next: (goal) => {
        this.message.set(this.i18n.t(editing ? '"{name}" saved.' : 'Goal "{name}" added.', { name: goal.name }));
        this.saving.set(false);
        this.cancelEdit();
        this.load();
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(false);
      },
    });
  }

  edit(goal: Goal): void {
    this.editing.set(goal);
    this.message.set('');
    this.form.setValue({
      name: goal.name,
      target_amount: goal.target_amount,
      target_date: goal.target_date ?? '',
      starting_amount: 0,
    });
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  cancelEdit(): void {
    this.editing.set(null);
    this.form.reset({ name: '', target_amount: null, target_date: '', starting_amount: 0 });
  }

  /** direction 1 = add money, -1 = take money out. */
  move(goal: Goal, input: HTMLInputElement, direction: 1 | -1): void {
    const amount = input.valueAsNumber;
    if (!(amount > 0)) {
      this.error.set(this.i18n.t('Enter an amount above 0.'));
      return;
    }
    this.error.set('');
    this.api.contribute(goal.id, amount * direction).subscribe({
      next: (updated) => {
        input.value = '';
        this.replace(updated);
        this.message.set(
          this.i18n.t(
            updated.status === 'ACHIEVED' && goal.status !== 'ACHIEVED'
              ? '🎉 You reached "{name}"!'
              : direction === 1
                ? 'Added to "{name}".'
                : 'Taken out of "{name}".',
            { name: goal.name },
          ),
        );
        if (this.historyFor() === goal.id) this.showHistory(goal, true);
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  showHistory(goal: Goal, keepOpen = false): void {
    if (this.historyFor() === goal.id && !keepOpen) {
      this.historyFor.set(null);
      return;
    }
    this.api.history(goal.id).subscribe((rows) => {
      this.history.set(rows);
      this.historyFor.set(goal.id);
    });
  }

  remove(goal: Goal): void {
    if (!confirm(this.i18n.t('Delete the goal "{name}" and its history?', { name: goal.name }))) return;
    this.api.delete(goal.id).subscribe({
      next: () => {
        this.message.set(this.i18n.t('"{name}" deleted.', { name: goal.name }));
        this.load();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }
}
