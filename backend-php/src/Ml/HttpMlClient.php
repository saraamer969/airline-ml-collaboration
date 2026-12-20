<?php

declare(strict_types=1);

namespace App\Ml;

use App\Http\HttpException;

/**
 * Calls the Flask ml-service over the internal Docker bridge network.
 */
final class HttpMlClient implements MlClient
{
    public function __construct(
        private readonly string $baseUrl,
        private readonly int $timeoutSeconds = 30,
    ) {
    }

    public function call(string $method, string $path, ?array $payload = null): array
    {
        $ch = curl_init($this->baseUrl . $path);
        if ($ch === false) {
            throw new HttpException(502, 'Could not initialise ML service request.');
        }
        $options = [
            CURLOPT_CUSTOMREQUEST => strtoupper($method),
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_CONNECTTIMEOUT => 5,
            CURLOPT_TIMEOUT => $this->timeoutSeconds,
            CURLOPT_HTTPHEADER => ['Accept: application/json', 'Content-Type: application/json'],
        ];
        if ($payload !== null) {
            $options[CURLOPT_POSTFIELDS] = json_encode($payload);
        }
        curl_setopt_array($ch, $options);
        $raw = curl_exec($ch);
        $status = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
        $error = curl_error($ch);

        if (!is_string($raw)) {
            throw new HttpException(503, 'ML service unavailable: ' . $error);
        }
        $data = json_decode($raw, true);
        if (!is_array($data)) {
            throw new HttpException(502, 'ML service returned an invalid response.');
        }
        if ($status >= 400) {
            $message = is_string($data['error'] ?? null) ? $data['error'] : 'ML service error.';
            // Input problems found by the model service are client errors.
            throw new HttpException($status === 400 ? 422 : 502, $message);
        }
        /** @var array<string, mixed> $data */
        return $data;
    }
}
