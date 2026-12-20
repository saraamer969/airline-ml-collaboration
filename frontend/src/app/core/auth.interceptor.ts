import { HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, throwError } from 'rxjs';
import { AuthStore } from './auth.store';

/** Adds the bearer token and clears the session when the backend says it expired. */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const store = inject(AuthStore);
  const token = store.token();
  const request = token ? req.clone({ setHeaders: { Authorization: `Bearer ${token}` } }) : req;
  return next(request).pipe(
    catchError((error: unknown) => {
      if (error instanceof HttpErrorResponse && error.status === 401 && token) {
        store.clear();
      }
      return throwError(() => error);
    }),
  );
};

export function errorMessage(error: unknown): string {
  if (error instanceof HttpErrorResponse) {
    if (error.status === 0) {
      return 'Cannot reach the PHP API. Check that the backend container is running.';
    }
    const body = error.error as { error?: string; details?: Record<string, string> } | null;
    const details = body?.details ? ' ' + Object.values(body.details).join(' ') : '';
    return (body?.error ?? error.message) + details;
  }
  return error instanceof Error ? error.message : 'Unexpected error.';
}
