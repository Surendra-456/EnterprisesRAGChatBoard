import { AfterViewInit, Component, ElementRef, Input, OnChanges, OnDestroy, SimpleChanges, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Chart, ChartConfiguration } from 'chart.js/auto';
import { ChartSpec } from './chat-api.service';

@Component({
  selector: 'app-chart-view',
  standalone: true,
  imports: [CommonModule],
  template: `
    <section class="chart-card">
      <h3>{{ spec.title }}</h3>
      <div class="canvas-wrap" *ngIf="spec.type !== 'table'"><canvas #canvas></canvas></div>
      <div class="table-wrap" *ngIf="spec.type === 'table'">
        <table><thead><tr><th>Item</th><th *ngFor="let dataset of spec.datasets">{{ dataset.label }}</th></tr></thead>
          <tbody><tr *ngFor="let row of rows"><td *ngFor="let value of row">{{ value }}</td></tr></tbody></table>
      </div>
    </section>
  `,
})
export class ChartViewComponent implements AfterViewInit, OnChanges, OnDestroy {
  @Input({ required: true }) spec!: ChartSpec;
  @ViewChild('canvas') canvas?: ElementRef<HTMLCanvasElement>;
  rows: (string | number)[][] = [];
  private chart?: Chart;

  ngAfterViewInit(): void { this.render(); }
  ngOnChanges(_changes: SimpleChanges): void { this.rows = this.toRows(); this.render(); }
  ngOnDestroy(): void { this.chart?.destroy(); }

  private toRows(): (string | number)[][] {
    return this.spec.labels.map((label, index) => [label, ...this.spec.datasets.map(dataset => dataset.data[index] ?? '')]);
  }

  private render(): void {
    if (!this.canvas || this.spec.type === 'table') return;
    this.chart?.destroy();
    const config: ChartConfiguration = {
      type: this.spec.type,
      data: {
        labels: this.spec.labels,
        datasets: this.spec.datasets.map((dataset, index) => ({
          label: dataset.label,
          data: dataset.data as number[],
          backgroundColor: this.spec.type === 'pie'
            ? ['#8974ec', '#4cbfa5', '#efb95f', '#e77e83', '#5a9bea']
            : index === 0 ? 'rgba(137,116,236,.72)' : 'rgba(76,191,165,.72)',
          borderColor: index === 0 ? '#8974ec' : '#4cbfa5',
          borderWidth: 2,
          tension: 0.35,
        })),
      },
      options: { responsive: true, maintainAspectRatio: false },
    };
    this.chart = new Chart(this.canvas.nativeElement, config);
  }
}
