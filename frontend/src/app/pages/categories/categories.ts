import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormBuilder, FormsModule, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';

import { errorMessage } from '../../core/api-error';
import { CategoryService } from '../../core/category.service';
import { CategoryInfo, TagSummary } from '../../core/models';
import { MoneyPipe } from '../../core/money.pipe';
import { TagService, parseTags } from '../../core/tag.service';
import { I18nService } from '../../core/i18n/i18n.service';
import { TranslatePipe } from '../../core/i18n/translate.pipe';
import { CountPipe } from '../../core/i18n/count';
import { PageHeader } from '../../shared/ui';

/** A few icons to pick with one click (any emoji can be typed too). */
const QUICK_ICONS = ['🎒', '🐶', '🏋️', '✈️', '🎁', '🎮', '☕', '🏠', '👶', '📚', '💇', '🚌', '🕌', '🎉', '💼', '📺'];
/** Colours that read well on white, for a quick pick. */
const QUICK_COLORS = ['#8e44ad', '#16a085', '#d35400', '#c0392b', '#2c3e50', '#27ae60', '#e84393', '#6c5ce7'];

@Component({
  selector: 'app-categories',
  imports: [TranslatePipe, CountPipe, PageHeader, FormsModule, MoneyPipe, ReactiveFormsModule, RouterLink],
  templateUrl: './categories.html',
  styleUrl: './categories.css',
})
export class CategoriesPage implements OnInit {
  protected readonly i18n = inject(I18nService);
  protected readonly api = inject(CategoryService);
  private readonly tagApi = inject(TagService);

  protected readonly quickIcons = QUICK_ICONS;
  protected readonly quickColors = QUICK_COLORS;
  protected readonly builtIn = computed(() => this.api.all().filter((c) => c.builtin));
  protected readonly custom = computed(() => this.api.all().filter((c) => !c.builtin));

  protected readonly editing = signal<CategoryInfo | null>(null);
  protected readonly deleting = signal<CategoryInfo | null>(null);
  protected readonly moveTo = signal('Other');
  /** Where a deleted category's expenses can go: every other category. */
  protected readonly moveChoices = computed(() =>
    this.api.all().filter((c) => c.name !== this.deleting()?.name).map((c) => c.name),
  );
  protected readonly tags = signal<TagSummary[]>([]);
  protected readonly renamingTag = signal<string | null>(null);
  protected readonly newTagName = signal('');
  protected readonly busy = signal(false);
  protected readonly message = signal('');
  protected readonly error = signal('');

  protected readonly form = inject(FormBuilder).nonNullable.group({
    name: ['', [Validators.required, Validators.maxLength(20), Validators.pattern(/^[^/\\?#%]*$/)]],
    icon: ['🏷️', [Validators.required, Validators.maxLength(8)]],
    color: ['#8e44ad', Validators.required],
    hidden: [false],
  });

  ngOnInit(): void {
    this.reload();
  }

  reload(): void {
    this.api.refresh().subscribe({ error: (err) => this.error.set(errorMessage(err)) });
    this.tagApi.list().subscribe((tags) => this.tags.set(tags));
  }

  // ----- Tags -----
  startRenameTag(tag: TagSummary): void {
    this.renamingTag.set(tag.name);
    this.newTagName.set(tag.name);
    this.message.set('');
  }

  saveTagName(tag: TagSummary): void {
    const [name] = parseTags(this.newTagName());
    if (!name || name === tag.name) {
      this.renamingTag.set(null);
      return;
    }
    const merging = this.tags().some((t) => t.name === name);
    this.tagApi.rename(tag.name, name).subscribe({
      next: (tags) => {
        this.tags.set(tags);
        this.renamingTag.set(null);
        this.message.set(this.i18n.t(merging ? '#{from} merged into #{to}.' : '#{from} renamed to #{to}.', { from: tag.name, to: name }));
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  removeTag(tag: TagSummary): void {
    if (!confirm(this.i18n.t('Take #{tag} off {count} expense(s)? The expenses stay.', { tag: tag.name, count: tag.count }))) {
      return;
    }
    this.tagApi.remove(tag.name).subscribe({
      next: () => {
        this.message.set(this.i18n.t('#{tag} removed.', { tag: tag.name }));
        this.tags.update((tags) => tags.filter((t) => t.name !== tag.name));
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  save(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }
    const { name, icon, color, hidden } = this.form.getRawValue();
    const editing = this.editing();
    const request =
      editing?.id != null
        ? this.api.update(editing.id, { name, icon, color, hidden })
        : this.api.create({ name, icon, color });
    this.busy.set(true);
    this.error.set('');
    this.message.set('');
    request.subscribe({
      next: (category) => {
        this.busy.set(false);
        if (editing && editing.name !== category.name) {
          this.message.set(
            this.i18n.t('Renamed to "{name}" — also on {count} expense(s).', { name: category.name, count: category.expense_count }),
          );
        } else {
          this.message.set(this.i18n.t(editing ? '"{name}" saved.' : 'Category "{name}" added.', { name: category.name }));
        }
        this.cancelEdit();
        this.reload();
      },
      error: (err) => {
        this.busy.set(false);
        this.error.set(errorMessage(err));
      },
    });
  }

  edit(category: CategoryInfo): void {
    this.deleting.set(null);
    this.editing.set(category);
    this.message.set('');
    this.form.setValue({ name: category.name, icon: category.icon, color: category.color, hidden: category.hidden });
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  cancelEdit(): void {
    this.editing.set(null);
    this.form.reset({ name: '', icon: '🏷️', color: '#8e44ad', hidden: false });
  }

  pickIcon(icon: string): void {
    this.form.controls.icon.setValue(icon);
  }

  pickColor(color: string): void {
    this.form.controls.color.setValue(color);
  }

  /** Show / hide straight from the list. */
  toggleHidden(category: CategoryInfo): void {
    if (category.id === null) {
      return;
    }
    const { name, icon, color } = category;
    this.api.update(category.id, { name, icon, color, hidden: !category.hidden }).subscribe({
      next: () => {
        this.message.set(this.i18n.t(category.hidden ? '"{name}" is shown again.' : '"{name}" is hidden from the lists.', { name }));
        this.reload();
      },
      error: (err) => this.error.set(errorMessage(err)),
    });
  }

  askDelete(category: CategoryInfo): void {
    this.cancelEdit();
    this.deleting.set(category);
    this.moveTo.set('Other');
    this.message.set('');
  }

  confirmDelete(): void {
    const category = this.deleting();
    if (category?.id == null) {
      return;
    }
    this.busy.set(true);
    this.api.remove(category.id, this.moveTo()).subscribe({
      next: () => {
        this.busy.set(false);
        this.message.set(
          this.i18n.t(category.expense_count ? '"{name}" deleted. {count} expense(s) moved to {to}.' : '"{name}" deleted.', {
            name: category.name,
            count: category.expense_count,
            to: this.i18n.t(this.moveTo()),
          }),
        );
        this.deleting.set(null);
        this.reload();
      },
      error: (err) => {
        this.busy.set(false);
        this.error.set(errorMessage(err));
      },
    });
  }
}
