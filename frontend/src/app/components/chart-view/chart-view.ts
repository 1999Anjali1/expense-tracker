import { Component, ElementRef, OnDestroy, effect, input, viewChild } from '@angular/core';
import { Chart, ChartConfiguration, registerables } from 'chart.js';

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

  constructor() {
    effect(() => {
      const config = this.config();
      this.chart?.destroy(); // remove the old chart before drawing the new one
      this.chart = new Chart(this.canvas().nativeElement, config as ChartConfiguration);
    });
  }

  ngOnDestroy(): void {
    this.chart?.destroy(); // free memory when leaving the page
  }
}
