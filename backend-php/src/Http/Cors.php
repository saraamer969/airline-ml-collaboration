<?php

declare(strict_types=1);

namespace App\Http;

/**
 * CORS policy so the Angular UI (another origin/container) can call the API.
 */
final class Cors
{
    /** @var list<string> */
    private array $allowed;

    public function __construct(string $allowedOrigins)
    {
        $this->allowed = array_values(array_filter(array_map('trim', explode(',', $allowedOrigins))));
    }

    public function isPreflight(Request $request): bool
    {
        return $request->method === 'OPTIONS';
    }

    public function apply(Request $request, Response $response): Response
    {
        $origin = $request->header('origin');
        if ($origin === null) {
            return $response;
        }
        if (in_array('*', $this->allowed, true)) {
            $response->headers['Access-Control-Allow-Origin'] = '*';
        } elseif (in_array($origin, $this->allowed, true)) {
            $response->headers['Access-Control-Allow-Origin'] = $origin;
            $response->headers['Vary'] = 'Origin';
        } else {
            return $response;
        }
        $response->headers['Access-Control-Allow-Methods'] = 'GET, POST, DELETE, OPTIONS';
        $response->headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization';
        $response->headers['Access-Control-Max-Age'] = '600';
        return $response;
    }
}
