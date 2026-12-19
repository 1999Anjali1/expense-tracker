import { Component, ElementRef, OnDestroy, effect, inject, input, viewChild } from '@angular/core';
import { Chart, ChartConfiguration, registerables } from 'chart.js';

import { ThemeService } from '../../core/theme.service';

Chart.register(...registerables);

export type AnyChartConfig = ChartConfiguration<'doughnut'> | ChartConfiguration<'bar'> | ChartConfiguration<'line'>;

/**
 * Wraps the Chart.js library in an Angular component.
 * Give it a chart configuration; when the configuration changes, the chart is drawn again.
 */
@Component({
  selector: 'app-chart-view',
  template: '<div class="box"><canvas #canvas [attr.aria-label]="label()" role="img"></canvas></div>',
  styles: [':host { display: block; } .box { position: relative; height: 240px; }'],
})
export class ChartView implements OnDestroy {
  readonly config = input.required<AnyChartConfig>();
  readonly label = input('Chart');

  private readonly canvas = viewChild.required<ElementRef<HTMLCanvasElement>>('canvas');
  private chart: Chart | null = null;

  private readonly themes = inject(ThemeService);

  constructor() {
    effect(() => {
      const config = this.config();
      // Text and grid lines that can be read on the current theme (redrawn when it changes)
      const dark = this.themes.theme() === 'dark';
      Chart.defaults.color = dark ? '#c4cfd9' : '#444444';
      Chart.defaults.borderColor = dark ? 'rgba(255, 255, 255, 0.12)' : 'rgba(0, 0, 0, 0.1)';
      Chart.defaults.elements.arc.borderColor = dark ? '#17212b' : '#ffffff'; // between slices
      this.chart?.destroy(); // remove the old chart before drawing the new one
      this.chart = new Chart(this.canvas().nativeElement, config as ChartConfiguration);
    });
  }

  ngOnDestroy(): void {
    this.chart?.destroy(); // free memory when leaving the page
  }
}
