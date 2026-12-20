<?php

declare(strict_types=1);

namespace App\Controllers;

use App\Auth\AuthService;
use App\Http\Request;
use App\Http\Response;

final class AuthController
{
    public function __construct(private readonly AuthService $auth)
    {
    }

    public function register(Request $request): Response
    {
        $body = $request->json();
        $result = $this->auth->register(
            (string) ($body['name'] ?? ''),
            (string) ($body['email'] ?? ''),
            (string) ($body['password'] ?? ''),
        );
        return Response::json($result, 201);
    }

    public function login(Request $request): Response
    {
        $body = $request->json();
        return Response::json($this->auth->login(
            (string) ($body['email'] ?? ''),
            (string) ($body['password'] ?? ''),
        ));
    }

    public function me(Request $request): Response
    {
        return Response::json(['user' => $this->auth->userFromToken($request->bearerToken())]);
    }

    public function logout(Request $request): Response
    {
        $this->auth->userFromToken($request->bearerToken());
        $this->auth->logout((string) $request->bearerToken());
        return Response::noContent();
    }
}
