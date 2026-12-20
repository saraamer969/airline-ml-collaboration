<?php

declare(strict_types=1);

namespace App;

/**
 * Runtime configuration, read from environment variables (.env via Compose).
 */
final class Config
{
    public function __construct(
        public readonly string $dbPath,
        public readonly string $mlServiceUrl,
        public readonly string $corsAllowedOrigins,
        public readonly int $tokenTtlSeconds,
        public readonly int $mlTimeoutSeconds,
        public readonly string $appVersion,
    ) {
    }

    public static function fromEnv(): self
    {
        $env = static fn (string $key, string $default): string =>
            ($v = getenv($key)) !== false && $v !== '' ? $v : $default;

        return new self(
            $env('DB_PATH', '/var/www/data/app.sqlite'),
            rtrim($env('ML_SERVICE_URL', 'http://ml-service:5000'), '/'),
            $env('CORS_ALLOWED_ORIGINS', 'http://localhost:4200'),
            (int) $env('TOKEN_TTL_SECONDS', '86400'),
            (int) $env('ML_TIMEOUT_SECONDS', '60'),
            $env('APP_VERSION', '1.0.0'),
        );
    }
}
