<?php

declare(strict_types=1);

namespace App\Tests;

use App\Http\HttpException;
use App\Ml\MlClient;

/**
 * In-memory stand-in for the Flask ml-service used by PHPUnit tests.
 */
final class FakeMlClient implements MlClient
{
    /** @var list<array{method: string, path: string, payload: array<string, mixed>|null}> */
    public array $calls = [];
    public bool $down = false;

    public function call(string $method, string $path, ?array $payload = null): array
    {
        $this->calls[] = ['method' => $method, 'path' => $path, 'payload' => $payload];
        if ($this->down) {
            throw new HttpException(503, 'ML service unavailable');
        }
        return match ($path) {
            '/health' => ['status' => 'ok'],
            '/model-info' => ['model' => 'RandomForestClassifier', 'confidence_threshold' => 0.8],
            '/analyze' => [
                'prediction' => 0,
                'satisfaction' => 'Neutral or dissatisfied',
                'probabilities' => ['satisfied' => 0.3, 'neutral_or_dissatisfied' => 0.7],
                'confidence' => ['score' => 0.7, 'threshold' => 0.8, 'needs_review' => true],
                'explanation' => ['supporting' => [], 'opposing' => []],
                'recommendations' => ['single_changes' => [], 'plan' => null],
            ],
            '/whatif' => ['probability_change' => 0.2, 'class_changed' => false],
            '/recommend' => ['single_changes' => [['feature' => 'Online boarding']]],
            default => throw new HttpException(404, 'unknown'),
        };
    }
}
