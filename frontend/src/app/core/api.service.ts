import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';
import {
  AuthResponse,
  Passenger,
  PredictionList,
  PredictionRecord,
  Recommendations,
  User,
  WhatIfResult,
} from './models';

declare global {
  interface Window {
    __env?: { apiBaseUrl?: string };
  }
}

/** API base URL is injected at container start (public/env.js); '' = same origin via nginx proxy. */
export function apiBaseUrl(): string {
  const configured = typeof window !== 'undefined' ? window.__env?.apiBaseUrl : undefined;
  return (configured ?? '').replace(/\/+$/, '');
}

@Injectable({ providedIn: 'root' })
export class ApiService {
  private readonly http = inject(HttpClient);
  private readonly base = `${apiBaseUrl()}/api`;

  health(): Observable<{ status: string; ml_service: string; version: string }> {
    return this.http.get<{ status: string; ml_service: string; version: string }>(
      `${this.base}/health`,
    );
  }

  register(name: string, email: string, password: string): Observable<AuthResponse> {
    return this.http.post<AuthResponse>(`${this.base}/auth/register`, { name, email, password });
  }

  login(email: string, password: string): Observable<AuthResponse> {
    return this.http.post<AuthResponse>(`${this.base}/auth/login`, { email, password });
  }

  me(): Observable<{ user: User }> {
    return this.http.get<{ user: User }>(`${this.base}/auth/me`);
  }

  logout(): Observable<void> {
    return this.http.post<void>(`${this.base}/auth/logout`, {});
  }

  analyze(passenger: Passenger, label: string): Observable<PredictionRecord> {
    return this.http.post<PredictionRecord>(`${this.base}/predictions`, { passenger, label });
  }

  listPredictions(): Observable<PredictionList> {
    return this.http.get<PredictionList>(`${this.base}/predictions`);
  }

  getPrediction(id: number): Observable<PredictionRecord> {
    return this.http.get<PredictionRecord>(`${this.base}/predictions/${id}`);
  }

  deletePrediction(id: number): Observable<void> {
    return this.http.delete<void>(`${this.base}/predictions/${id}`);
  }

  whatIf(passenger: Passenger, changes: Record<string, number>): Observable<WhatIfResult> {
    return this.http.post<WhatIfResult>(`${this.base}/whatif`, { passenger, changes });
  }

  recommend(passenger: Passenger, maxStep: number, maxChanges: number): Observable<Recommendations> {
    return this.http.post<Recommendations>(`${this.base}/recommendations`, {
      passenger,
      max_step: maxStep,
      max_changes: maxChanges,
    });
  }
}
