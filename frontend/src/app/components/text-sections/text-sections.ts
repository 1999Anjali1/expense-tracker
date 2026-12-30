import { Component, input } from '@angular/core';

export interface TextSection {
  heading: string;
  text?: string[];
  list?: string[];
}

/** Longer texts (privacy, deleting an account) as readable sections with headings and lists. */
@Component({
  selector: 'app-text-sections',
  template: `
    @for (section of sections(); track section.heading) {
      <section class="mt-7 first:mt-0">
        <h3 class="m-0 text-base font-bold text-ink">{{ section.heading }}</h3>
        @for (paragraph of section.text; track paragraph) {
          <p class="mt-2 mb-0 text-[15px] leading-7 text-ink-2">{{ paragraph }}</p>
        }
        @if (section.list) {
          <ul class="mt-2 mb-0 grid list-disc gap-1.5 ps-5 text-[15px] leading-7 text-ink-2 marker:text-accent">
            @for (item of section.list; track item) {
              <li>{{ item }}</li>
            }
          </ul>
        }
      </section>
    }
  `,
})
export class TextSections {
  readonly sections = input.required<TextSection[]>();
}
