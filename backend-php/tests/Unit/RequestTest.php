<?php

declare(strict_types=1);

namespace App\Tests\Unit;

use App\Http\HttpException;
use App\Http\Request;
use PHPUnit\Framework\TestCase;

final class RequestTest extends TestCase
{
    protected function tearDown(): void
    {
        unset($_SERVER['REDIRECT_HTTP_AUTHORIZATION'], $_SERVER['HTTP_AUTHORIZATION']);
    }

    public function testBearerTokenFromApacheRedirectVariable(): void
    {
        $_SERVER['REQUEST_METHOD'] = 'GET';
        $_SERVER['REQUEST_URI'] = '/api/auth/me/';
        $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] = 'Bearer abc123';
        $request = Request::fromGlobals();
        self::assertSame('abc123', $request->bearerToken());
        self::assertSame('/api/auth/me', $request->path);
    }

    public function testRejectsJsonArrayBody(): void
    {
        $this->expectException(HttpException::class);
        (new Request('POST', '/x', [], '[1,2]'))->json();
    }
}
