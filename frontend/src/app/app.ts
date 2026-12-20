import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { DecimalPipe, PercentPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from './core/api.service';
import { AuthStore } from './core/auth.store';
import { errorMessage } from './core/auth.interceptor';
import {
  Contribution,
  Passenger,
  PredictionList,
  PredictionRecord,
  SERVICE_RATINGS,
  WhatIfResult,
  defaultPassenger,
} from './core/models';

type View = 'analyze' | 'history';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [FormsModule, PercentPipe, DecimalPipe],
  templateUrl: './app.html',
  styleUrl: './app.css',
})
export class App implements OnInit {
  private readonly api = inject(ApiService);
  readonly auth = inject(AuthStore);

  readonly ratings = SERVICE_RATINGS;

  // ---- auth ----
  readonly authMode = signal<'login' | 'register'>('login');
  authForm = { name: '', email: '', password: '' };
  readonly authError = signal('');
  readonly authBusy = signal(false);

  // ---- analysis ----
  readonly view = signal<View>('analyze');
  passenger: Passenger = defaultPassenger();
  label = '';
  readonly busy = signal(false);
  readonly error = signal('');
  readonly record = signal<PredictionRecord | null>(null);
  readonly backendStatus = signal('checking...');

  // ---- what-if ----
  whatIfRatings: Record<string, number> = {};
  readonly whatIf = signal<WhatIfResult | null>(null);
  readonly whatIfBusy = signal(false);
  readonly whatIfError = signal('');

  // ---- history ----
  readonly history = signal<PredictionList | null>(null);

  readonly result = computed(() => this.record()?.result ?? null);
  readonly maxShap = computed(() => {
    const e = this.result()?.explanation;
    const all = [...(e?.supporting ?? []), ...(e?.opposing ?? [])];
    return Math.max(0.0001, ...all.map((c) => Math.abs(c.shap_value)));
  });

  ngOnInit(): void {
    this.api.health().subscribe({
      next: (h) => this.backendStatus.set(`PHP API ${h.status} · ML service ${h.ml_service}`),
      error: () => this.backendStatus.set('PHP API unreachable'),
    });
  }

  // ------------------------------- auth ----------------------------------
  submitAuth(): void {
    this.authBusy.set(true);
    this.authError.set('');
    const { name, email, password } = this.authForm;
    const call =
      this.authMode() === 'register'
        ? this.api.register(name, email, password)
        : this.api.login(email, password);
    call.subscribe({
      next: (res) => {
        this.auth.set(res.token, res.user);
        this.authForm = { name: '', email: '', password: '' };
        this.authBusy.set(false);
      },
      error: (e: unknown) => {
        this.authError.set(errorMessage(e));
        this.authBusy.set(false);
      },
    });
  }

  logout(): void {
    this.api.logout().subscribe({ complete: () => this.auth.clear(), error: () => this.auth.clear() });
    this.record.set(null);
    this.history.set(null);
  }

  // ----------------------------- analysis --------------------------------
  analyze(): void {
    this.busy.set(true);
    this.error.set('');
    this.whatIf.set(null);
    this.api.analyze(this.passenger, this.label).subscribe({
      next: (rec) => {
        this.showRecord(rec);
        this.busy.set(false);
      },
      error: (e: unknown) => {
        this.error.set(errorMessage(e));
        this.busy.set(false);
      },
    });
  }

  private showRecord(rec: PredictionRecord): void {
    this.record.set(rec);
    this.whatIfRatings = {};
    for (const r of SERVICE_RATINGS) {
      this.whatIfRatings[r] = Number(rec.passenger[r]);
    }
    this.whatIf.set(null);
  }

  barWidth(c: Contribution): number {
    return (Math.abs(c.shap_value) / this.maxShap()) * 100;
  }

  // ------------------------------ what-if --------------------------------
  changedRatings(): Record<string, number> {
    const rec = this.record();
    const changes: Record<string, number> = {};
    if (!rec) {
      return changes;
    }
    for (const r of SERVICE_RATINGS) {
      const value = Number(this.whatIfRatings[r]);
      if (value !== Number(rec.passenger[r]) && value >= 1) {
        changes[r] = value;
      }
    }
    return changes;
  }

  applyPlan(): void {
    const plan = this.result()?.recommendations.plan;
    if (!plan) {
      return;
    }
    for (const c of plan.changes) {
      this.whatIfRatings[c.feature] = c.to;
    }
    this.runWhatIf();
  }

  resetWhatIf(): void {
    const rec = this.record();
    if (rec) {
      this.showRecord(rec);
    }
  }

  runWhatIf(): void {
    const rec = this.record();
    const changes = this.changedRatings();
    if (!rec || Object.keys(changes).length === 0) {
      this.whatIfError.set('Change at least one rating (1-5) to run a simulation.');
      return;
    }
    this.whatIfBusy.set(true);
    this.whatIfError.set('');
    this.api.whatIf(rec.passenger, changes).subscribe({
      next: (res) => {
        this.whatIf.set(res);
        this.whatIfBusy.set(false);
      },
      error: (e: unknown) => {
        this.whatIfError.set(errorMessage(e));
        this.whatIfBusy.set(false);
      },
    });
  }

  // ------------------------------ history --------------------------------
  openHistory(): void {
    this.view.set('history');
    this.api.listPredictions().subscribe({
      next: (list) => this.history.set(list),
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }

  openRecord(id: number): void {
    this.api.getPrediction(id).subscribe({
      next: (rec) => {
        this.passenger = { ...rec.passenger };
        this.label = rec.label;
        this.showRecord(rec);
        this.view.set('analyze');
      },
      error: (e: unknown) => this.error.set(errorMessage(e)),
    });
  }

  deleteRecord(id: number): void {
    this.api.deletePrediction(id).subscribe({ next: () => this.openHistory() });
  }

  newAnalysis(): void {
    this.passenger = defaultPassenger();
    this.label = '';
    this.record.set(null);
    this.whatIf.set(null);
    this.view.set('analyze');
  }
}
