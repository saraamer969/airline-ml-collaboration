<?php

declare(strict_types=1);

namespace App\Auth;

use App\Http\HttpException;
use PDO;

/**
 * User registration, login and bearer-token sessions.
 * Passwords use password_hash(); only a SHA-256 of each token is stored.
 */
final class AuthService
{
    public function __construct(
        private readonly PDO $pdo,
        private readonly int $tokenTtlSeconds = 86400,
    ) {
    }

    /**
     * @return array{user: array<string, mixed>, token: string}
     */
    public function register(string $name, string $email, string $password): array
    {
        $name = trim($name);
        $email = strtolower(trim($email));
        $errors = [];
        if ($name === '' || mb_strlen($name) > 100) {
            $errors['name'] = 'Name is required (max 100 characters).';
        }
        if (filter_var($email, FILTER_VALIDATE_EMAIL) === false) {
            $errors['email'] = 'A valid email address is required.';
        }
        if (strlen($password) < 8) {
            $errors['password'] = 'Password must be at least 8 characters.';
        }
        if ($errors !== []) {
            throw new HttpException(422, 'Validation failed.', $errors);
        }

        $exists = $this->pdo->prepare('SELECT 1 FROM users WHERE email = ?');
        $exists->execute([$email]);
        if ($exists->fetchColumn() !== false) {
            throw new HttpException(409, 'An account with this email already exists.');
        }

        $stmt = $this->pdo->prepare(
            'INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)'
        );
        $stmt->execute([$name, $email, password_hash($password, PASSWORD_DEFAULT), gmdate('c')]);
        $id = (int) $this->pdo->lastInsertId();

        return ['user' => $this->findUser($id), 'token' => $this->issueToken($id)];
    }

    /**
     * @return array{user: array<string, mixed>, token: string}
     */
    public function login(string $email, string $password): array
    {
        $stmt = $this->pdo->prepare('SELECT id, password_hash FROM users WHERE email = ?');
        $stmt->execute([strtolower(trim($email))]);
        $row = $stmt->fetch();
        if (!is_array($row) || !password_verify($password, (string) $row['password_hash'])) {
            throw new HttpException(401, 'Invalid email or password.');
        }
        $id = (int) $row['id'];
        return ['user' => $this->findUser($id), 'token' => $this->issueToken($id)];
    }

    /**
     * @return array<string, mixed>
     */
    public function userFromToken(?string $token): array
    {
        if ($token === null || $token === '') {
            throw new HttpException(401, 'Authentication required.');
        }
        $stmt = $this->pdo->prepare('SELECT user_id FROM sessions WHERE token_hash = ? AND expires_at > ?');
        $stmt->execute([hash('sha256', $token), time()]);
        $userId = $stmt->fetchColumn();
        if ($userId === false) {
            throw new HttpException(401, 'Session expired or invalid token.');
        }
        return $this->findUser((int) $userId);
    }

    public function logout(string $token): void
    {
        $this->pdo->prepare('DELETE FROM sessions WHERE token_hash = ?')->execute([hash('sha256', $token)]);
    }

    private function issueToken(int $userId): string
    {
        $token = bin2hex(random_bytes(32));
        $this->pdo->prepare('DELETE FROM sessions WHERE expires_at <= ?')->execute([time()]);
        $this->pdo->prepare('INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (?, ?, ?)')
            ->execute([hash('sha256', $token), $userId, time() + $this->tokenTtlSeconds]);
        return $token;
    }

    /**
     * @return array<string, mixed>
     */
    private function findUser(int $id): array
    {
        $stmt = $this->pdo->prepare('SELECT id, name, email, created_at FROM users WHERE id = ?');
        $stmt->execute([$id]);
        $user = $stmt->fetch();
        if (!is_array($user)) {
            throw new HttpException(401, 'User not found.');
        }
        $user['id'] = (int) $user['id'];
        return $user;
    }
}
