<?php

declare(strict_types=1);

namespace App\Tests\Unit;

use App\Http\Cors;
use App\Http\Request;
use App\Http\Response;
use PHPUnit\Framework\TestCase;

final class CorsTest extends TestCase
{
    public function testAllowedOriginIsEchoed(): void
    {
        $cors = new Cors('http://localhost:4200, http://example.com');
        $res = $cors->apply(new Request('GET', '/', ['origin' => 'http://example.com']), Response::json([]));
        self::assertSame('http://example.com', $res->headers['Access-Control-Allow-Origin']);
        self::assertStringContainsString('Authorization', $res->headers['Access-Control-Allow-Headers']);
    }

    public function testUnknownOriginGetsNoCorsHeaders(): void
    {
        $cors = new Cors('http://localhost:4200');
        $res = $cors->apply(new Request('GET', '/', ['origin' => 'http://evil.test']), Response::json([]));
        self::assertArrayNotHasKey('Access-Control-Allow-Origin', $res->headers);
    }

    public function testWildcard(): void
    {
        $res = (new Cors('*'))->apply(new Request('GET', '/', ['origin' => 'http://a.b']), Response::json([]));
        self::assertSame('*', $res->headers['Access-Control-Allow-Origin']);
    }
}
