import { HttpClient } from '@angular/common/http';
import { Injectable, computed, inject, signal } from '@angular/core';
import { Observable, tap } from 'rxjs';

import { environment } from '../../environments/environment';
import { CATEGORY_COLORS } from './charts';
import { CategoryInfo, CategoryInput } from './models';

const FALLBACK_COLOR = '#8395a7';

/**
 * The user's categories: the 6 built-in ones plus their own.
 * Kept in a signal, so every picker, chart and chip shares one copy and updates
 * as soon as a category is added, renamed or hidden.
 */
@Injectable({ providedIn: 'root' })
export class CategoryService {
  private readonly http = inject(HttpClient);
  private readonly api = `${environment.apiUrl}/categories/mine`;
  private loaded = false;

  readonly all = signal<CategoryInfo[]>([]);
  /** Names to offer when adding or editing (hidden ones are left out). */
  readonly names = computed(() => this.all().filter((c) => !c.hidden).map((c) => c.name));
  /** Every name, hidden ones too (for filters: old expenses can still be found). */
  readonly allNames = computed(() => this.all().map((c) => c.name));
  private readonly byName = computed(() => new Map(this.all().map((c) => [c.name, c])));

  /** Load once (pages call this); refresh() loads again after a change. */
  ensureLoaded(): void {
    if (!this.loaded) {
      this.loaded = true;
      this.refresh().subscribe({ error: () => (this.loaded = false) });
    }
  }

  refresh(): Observable<CategoryInfo[]> {
    return this.http.get<CategoryInfo[]>(this.api).pipe(tap((list) => this.all.set(list)));
  }

  /** The colour used in charts and dots. Built-in colours work even before loading. */
  colorOf(name: string): string {
    return this.byName().get(name)?.color ?? CATEGORY_COLORS[name] ?? FALLBACK_COLOR;
  }

  iconOf(name: string): string {
    return this.byName().get(name)?.icon ?? '🏷️';
  }

  create(data: CategoryInput): Observable<CategoryInfo> {
    return this.http.post<CategoryInfo>(this.api, data);
  }

  update(id: number, data: CategoryInput & { hidden: boolean }): Observable<CategoryInfo> {
    return this.http.put<CategoryInfo>(`${this.api}/${id}`, data);
  }

  /** Delete one of your categories; its expenses move to `moveTo`. */
  remove(id: number, moveTo = 'Other'): Observable<void> {
    return this.http.delete<void>(`${this.api}/${id}`, { params: { move_to: moveTo } });
  }
}
