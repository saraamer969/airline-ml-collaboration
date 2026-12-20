<?php

declare(strict_types=1);

namespace App\Tests\Unit;

use App\Http\HttpException;
use App\Http\Request;
use App\Http\Response;
use App\Http\Router;
use PHPUnit\Framework\TestCase;

final class RouterTest extends TestCase
{
    public function testDispatchesWithPathParameters(): void
    {
        $router = new Router();
        $router->add('GET', '/api/items/{id}', fn (Request $r, array $p): Response => Response::json(['id' => $p['id']]));
        $response = $router->dispatch(new Request('GET', '/api/items/42'));
        self::assertSame(['id' => '42'], $response->data());
    }

    public function testUnknownRouteIs404(): void
    {
        $this->expectExceptionObject(new HttpException(404, 'Route not found.'));
        (new Router())->dispatch(new Request('GET', '/nope'));
    }

    public function testWrongMethodIs405(): void
    {
        $router = new Router();
        $router->add('GET', '/api/x', fn (): Response => Response::json([]));
        try {
            $router->dispatch(new Request('POST', '/api/x'));
            self::fail('Expected exception');
        } catch (HttpException $e) {
            self::assertSame(405, $e->status);
        }
    }
}
