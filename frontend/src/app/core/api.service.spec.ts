import { TestBed } from '@angular/core/testing';
import { HttpErrorResponse, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ApiService, apiBaseUrl } from './api.service';
import { AuthStore } from './auth.store';
import { authInterceptor, errorMessage } from './auth.interceptor';

describe('ApiService', () => {
  let api: ApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    localStorage.clear();
    TestBed.configureTestingModule({
      providers: [provideHttpClient(withInterceptors([authInterceptor])), provideHttpClientTesting()],
    });
    api = TestBed.inject(ApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('uses same-origin /api when no base URL is configured', () => {
    expect(apiBaseUrl()).toBe('');
    api.health().subscribe();
    http.expectOne('/api/health').flush({ status: 'ok' });
  });

  it('posts what-if changes with the passenger', () => {
    api.whatIf({ Age: 30 }, { 'Seat comfort': 5 }).subscribe();
    const req = http.expectOne('/api/whatif');
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ passenger: { Age: 30 }, changes: { 'Seat comfort': 5 } });
    req.flush({});
  });

  it('clears the session on 401', () => {
    const store = TestBed.inject(AuthStore);
    store.set('expired', { id: 1, name: 'A', email: 'a@b.com' });
    api.listPredictions().subscribe({ error: () => undefined });
    http.expectOne('/api/predictions').flush({ error: 'expired' }, { status: 401, statusText: 'Unauthorized' });
    expect(store.loggedIn()).toBe(false);
  });

  it('formats validation errors from the PHP API', () => {
    const err = new HttpErrorResponse({
      status: 422,
      error: { error: 'Validation failed.', details: { Age: 'Must be a number.' } },
    });
    expect(errorMessage(err)).toBe('Validation failed. Must be a number.');
    expect(errorMessage(new HttpErrorResponse({ status: 0 }))).toContain('Cannot reach the PHP API');
  });
});
