<?php

declare(strict_types=1);

namespace App\Ml;

/**
 * Contract for the Python research engine (ml-service).
 */
interface MlClient
{
    /**
     * @param array<string, mixed>|null $payload
     * @return array<string, mixed>
     */
    public function call(string $method, string $path, ?array $payload = null): array;
}
