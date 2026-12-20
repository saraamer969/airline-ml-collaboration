import { TestBed } from '@angular/core/testing';
import { provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { App } from './app';
import { AuthStore } from './core/auth.store';
import { authInterceptor } from './core/auth.interceptor';
import { PredictionRecord } from './core/models';

const record: PredictionRecord = {
  id: 7,
  label: 'Case',
  passenger: {
    'Online boarding': 2,
    'Inflight wifi service': 2,
    'Seat comfort': 3,
  },
  result: {
    prediction: 0,
    satisfaction: 'Neutral or dissatisfied',
    probabilities: { satisfied: 0.3, neutral_or_dissatisfied: 0.7 },
    confidence: {
      score: 0.7,
      threshold: 0.78,
      needs_review: true,
      level: 'low',
      message: '',
      note: 'not calibrated',
    },
    explanation: {
      base_value: 0.43,
      predicted_value: 0.3,
      supporting: [{ feature: 'Online boarding', value: 2, shap_value: -0.2, direction: '' }],
      opposing: [{ feature: 'Class', value: 'Business', shap_value: 0.05, direction: '' }],
    },
    recommendations: {
      base_probability: 0.3,
      single_changes: [{ feature: 'Online boarding', from: 2, to: 4, probability_change: 0.4 }],
      plan: {
        changes: [{ feature: 'Online boarding', from: 2, to: 4 }],
        simulated_probability: 0.7,
        probability_change: 0.4,
        predicted_class: 'Satisfied',
      },
      disclaimer: 'Model-based what-if estimate.',
    },
  },
};

describe('App', () => {
  let http: HttpTestingController;

  beforeEach(async () => {
    localStorage.clear();
    await TestBed.configureTestingModule({
      imports: [App],
      providers: [provideHttpClient(withInterceptors([authInterceptor])), provideHttpClientTesting()],
    }).compileComponents();
    http = TestBed.inject(HttpTestingController);
  });

  it('shows the sign-in form when logged out', async () => {
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/health').flush({ status: 'ok', ml_service: 'ok', version: '1' });
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('h1')?.textContent).toContain('Passenger Satisfaction Insights');
    expect(el.querySelector('[data-testid="auth-form"]')).toBeTruthy();
    expect(el.querySelector('[data-testid="backend-status"]')?.textContent).toContain('ML service ok');
  });

  it('logs in and stores the bearer token', () => {
    const fixture = TestBed.createComponent(App);
    const app = fixture.componentInstance;
    app.authForm = { name: '', email: 'a@b.com', password: 'password1' };
    app.submitAuth();
    const req = http.expectOne('/api/auth/login');
    expect(req.request.body).toEqual({ email: 'a@b.com', password: 'password1' });
    req.flush({ token: 'tok', user: { id: 1, name: 'A', email: 'a@b.com' } });
    expect(TestBed.inject(AuthStore).token()).toBe('tok');
  });

  it('renders prediction, review flag, SHAP and recommendations after analysis', async () => {
    TestBed.inject(AuthStore).set('tok', { id: 1, name: 'A', email: 'a@b.com' });
    const fixture = TestBed.createComponent(App);
    fixture.detectChanges();
    http.expectOne('/api/health').flush({ status: 'ok', ml_service: 'ok', version: '1' });
    fixture.componentInstance.analyze();
    const req = http.expectOne('/api/predictions');
    expect(req.request.headers.get('Authorization')).toBe('Bearer tok');
    req.flush(record);
    fixture.detectChanges();
    await fixture.whenStable();
    const el = fixture.nativeElement as HTMLElement;
    expect(el.querySelector('[data-testid="prediction"]')?.textContent).toContain('Neutral or dissatisfied');
    expect(el.querySelector('[data-testid="confidence"]')?.textContent).toContain('Flagged for review');
    expect(el.querySelector('[data-testid="explanation"]')?.textContent).toContain('Online boarding');
    expect(el.querySelector('[data-testid="whatif"]')?.textContent).toContain('2 → 4');
  });

  it('sends only changed ratings to the what-if endpoint', () => {
    TestBed.inject(AuthStore).set('tok', { id: 1, name: 'A', email: 'a@b.com' });
    const app = TestBed.createComponent(App).componentInstance;
    app.analyze();
    http.expectOne('/api/predictions').flush(record);
    app.whatIfRatings['Online boarding'] = 5;
    app.runWhatIf();
    const req = http.expectOne('/api/whatif');
    expect(req.request.body.changes).toEqual({ 'Online boarding': 5 });
  });

  it('refuses a what-if run without changes', () => {
    TestBed.inject(AuthStore).set('tok', { id: 1, name: 'A', email: 'a@b.com' });
    const app = TestBed.createComponent(App).componentInstance;
    app.analyze();
    http.expectOne('/api/predictions').flush(record);
    app.runWhatIf();
    http.expectNone('/api/whatif');
    expect(app.whatIfError()).toContain('Change at least one rating');
  });

  afterEach(() => http.verify({ ignoreCancelled: true }));
});
