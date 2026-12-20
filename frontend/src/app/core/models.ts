export type Passenger = Record<string, string | number>;

export interface User {
  id: number;
  name: string;
  email: string;
}

export interface AuthResponse {
  user: User;
  token: string;
}

export interface Contribution {
  feature: string;
  value: string | number | null;
  shap_value: number;
  direction: string;
}

export interface Confidence {
  score: number;
  threshold: number;
  needs_review: boolean;
  level: 'high' | 'low';
  message: string;
  note: string;
}

export interface RatingChange {
  feature: string;
  from: number;
  to: number;
  simulated_probability?: number;
  probability_change?: number;
}

export interface Recommendations {
  base_probability: number;
  single_changes: RatingChange[];
  plan: {
    changes: RatingChange[];
    simulated_probability: number;
    probability_change: number;
    predicted_class: string;
  } | null;
  disclaimer: string;
}

export interface AnalysisResult {
  prediction: number;
  satisfaction: string;
  probabilities: { satisfied: number; neutral_or_dissatisfied: number };
  confidence: Confidence;
  explanation: {
    base_value: number;
    predicted_value: number;
    supporting: Contribution[];
    opposing: Contribution[];
  };
  recommendations: Recommendations;
}

export interface PredictionRecord {
  id: number;
  label: string;
  passenger: Passenger;
  result: AnalysisResult;
  created_at?: string;
}

export interface PredictionSummary {
  id: number;
  label: string;
  satisfaction: string;
  probability_satisfied: number;
  needs_review: boolean;
  created_at: string;
}

export interface PredictionList {
  items: PredictionSummary[];
  stats: { total: number; satisfied: number; needs_review: number; review_rate: number };
}

export interface WhatIfResult {
  original: { probability_satisfied: number; satisfaction: string; needs_review: boolean };
  simulated: { probability_satisfied: number; satisfaction: string; needs_review: boolean };
  changes: RatingChange[];
  probability_change: number;
  class_changed: boolean;
  disclaimer: string;
}

export const SERVICE_RATINGS = [
  'Inflight wifi service',
  'Departure/Arrival time convenient',
  'Ease of Online booking',
  'Gate location',
  'Food and drink',
  'Online boarding',
  'Seat comfort',
  'Inflight entertainment',
  'On-board service',
  'Leg room service',
  'Baggage handling',
  'Checkin service',
  'Inflight service',
  'Cleanliness',
] as const;

export function defaultPassenger(): Passenger {
  const p: Passenger = {
    Gender: 'Female',
    'Customer Type': 'Loyal Customer',
    Age: 35,
    'Type of Travel': 'Business travel',
    Class: 'Business',
    'Flight Distance': 1200,
    'Departure Delay in Minutes': 10,
    'Arrival Delay in Minutes': 15,
  };
  for (const r of SERVICE_RATINGS) {
    p[r] = 3;
  }
  p['Inflight wifi service'] = 2;
  p['Online boarding'] = 2;
  return p;
}
