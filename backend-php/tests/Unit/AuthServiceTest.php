<?php

declare(strict_types=1);

namespace App\Tests\Unit;

use App\Auth\AuthService;
use App\Database;
use App\Http\HttpException;
use PHPUnit\Framework\TestCase;

final class AuthServiceTest extends TestCase
{
    private AuthService $auth;

    protected function setUp(): void
    {
        $this->auth = new AuthService(Database::connect(':memory:'));
    }

    public function testRegisterLoginAndResolveToken(): void
    {
        $reg = $this->auth->register('Ada', 'ADA@example.com', 'secret123');
        self::assertSame('ada@example.com', $reg['user']['email']);
        $login = $this->auth->login('ada@example.com', 'secret123');
        self::assertSame($reg['user']['id'], $this->auth->userFromToken($login['token'])['id']);
    }

    public function testDuplicateEmailIsConflict(): void
    {
        $this->auth->register('Ada', 'ada@example.com', 'secret123');
        $this->expectExceptionCode(409);
        $this->auth->register('Ada 2', 'ada@example.com', 'secret123');
    }

    public function testWrongPasswordIsUnauthorized(): void
    {
        $this->auth->register('Ada', 'ada@example.com', 'secret123');
        $this->expectExceptionCode(401);
        $this->auth->login('ada@example.com', 'wrong-pass');
    }

    public function testWeakInputIsRejected(): void
    {
        try {
            $this->auth->register('', 'not-an-email', 'short');
            self::fail('Expected validation error');
        } catch (HttpException $e) {
            self::assertSame(422, $e->status);
            self::assertSame(['name', 'email', 'password'], array_keys($e->details));
        }
    }

    public function testLogoutRevokesToken(): void
    {
        $token = $this->auth->register('Ada', 'ada@example.com', 'secret123')['token'];
        $this->auth->logout($token);
        $this->expectExceptionCode(401);
        $this->auth->userFromToken($token);
    }
}
