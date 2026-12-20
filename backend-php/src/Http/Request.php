<?php

declare(strict_types=1);

namespace App\Http;

final class Request
{
    /**
     * @param array<string, string> $headers lower-cased header names
     * @param array<string, string> $query
     */
    public function __construct(
        public readonly string $method,
        public readonly string $path,
        public readonly array $headers = [],
        public readonly string $body = '',
        public readonly array $query = [],
    ) {
    }

    public static function fromGlobals(): self
    {
        $headers = [];
        foreach ($_SERVER as $key => $value) {
            if (str_starts_with($key, 'HTTP_')) {
                $name = strtolower(str_replace('_', '-', substr($key, 5)));
                $headers[$name] = (string) $value;
            }
        }
        if (isset($_SERVER['CONTENT_TYPE'])) {
            $headers['content-type'] = (string) $_SERVER['CONTENT_TYPE'];
        }
        // Apache/mod_php does not expose Authorization as HTTP_AUTHORIZATION by default.
        if (!isset($headers['authorization'])) {
            $auth = $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? null;
            if ($auth === null && function_exists('getallheaders')) {
                foreach (getallheaders() as $name => $value) {
                    if (strtolower((string) $name) === 'authorization') {
                        $auth = $value;
                    }
                }
            }
            if (is_string($auth) && $auth !== '') {
                $headers['authorization'] = $auth;
            }
        }
        $uri = (string) ($_SERVER['REQUEST_URI'] ?? '/');
        $path = (string) (parse_url($uri, PHP_URL_PATH) ?: '/');
        /** @var array<string, string> $query */
        $query = array_map('strval', $_GET);

        return new self(
            strtoupper((string) ($_SERVER['REQUEST_METHOD'] ?? 'GET')),
            rtrim($path, '/') ?: '/',
            $headers,
            (string) file_get_contents('php://input'),
            $query,
        );
    }

    public function header(string $name): ?string
    {
        return $this->headers[strtolower($name)] ?? null;
    }

    /**
     * Decode the JSON body.
     *
     * @return array<string, mixed>
     * @throws HttpException when the body is not a JSON object
     */
    public function json(): array
    {
        if (trim($this->body) === '') {
            throw new HttpException(400, 'Request body must be a JSON object.');
        }
        try {
            $data = json_decode($this->body, true, 64, JSON_THROW_ON_ERROR);
        } catch (\JsonException) {
            throw new HttpException(400, 'Request body is not valid JSON.');
        }
        if (!is_array($data) || array_is_list($data)) {
            throw new HttpException(400, 'Request body must be a JSON object.');
        }
        /** @var array<string, mixed> $data */
        return $data;
    }

    public function bearerToken(): ?string
    {
        $auth = $this->header('authorization');
        if ($auth !== null && preg_match('/^Bearer\s+(\S+)$/i', $auth, $m) === 1) {
            return $m[1];
        }
        return null;
    }
}
