<?php

declare(strict_types=1);

namespace App\Predictions;

use PDO;

/**
 * Stores each analysed passenger (input + full research-model result).
 */
final class PredictionRepository
{
    public function __construct(private readonly PDO $pdo)
    {
    }

    /**
     * @param array<string, mixed> $passenger
     * @param array<string, mixed> $result
     */
    public function create(int $userId, string $label, array $passenger, array $result): int
    {
        $stmt = $this->pdo->prepare(
            'INSERT INTO predictions (user_id, label, passenger_json, result_json, satisfaction,
                probability_satisfied, needs_review, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)'
        );
        $stmt->execute([
            $userId,
            $label,
            json_encode($passenger),
            json_encode($result),
            (string) ($result['satisfaction'] ?? ''),
            (float) ($result['probabilities']['satisfied'] ?? 0.0),
            !empty($result['confidence']['needs_review']) ? 1 : 0,
            gmdate('c'),
        ]);
        return (int) $this->pdo->lastInsertId();
    }

    /**
     * @return list<array<string, mixed>>
     */
    public function listForUser(int $userId, int $limit = 50): array
    {
        $stmt = $this->pdo->prepare(
            'SELECT id, label, satisfaction, probability_satisfied, needs_review, created_at
             FROM predictions WHERE user_id = ? ORDER BY id DESC LIMIT ?'
        );
        $stmt->bindValue(1, $userId, PDO::PARAM_INT);
        $stmt->bindValue(2, $limit, PDO::PARAM_INT);
        $stmt->execute();
        $rows = [];
        foreach ($stmt->fetchAll() as $row) {
            $rows[] = [
                'id' => (int) $row['id'],
                'label' => $row['label'],
                'satisfaction' => $row['satisfaction'],
                'probability_satisfied' => (float) $row['probability_satisfied'],
                'needs_review' => (bool) $row['needs_review'],
                'created_at' => $row['created_at'],
            ];
        }
        return $rows;
    }

    /**
     * @return array<string, mixed>|null
     */
    public function findForUser(int $id, int $userId): ?array
    {
        $stmt = $this->pdo->prepare('SELECT * FROM predictions WHERE id = ? AND user_id = ?');
        $stmt->execute([$id, $userId]);
        $row = $stmt->fetch();
        if (!is_array($row)) {
            return null;
        }
        return [
            'id' => (int) $row['id'],
            'label' => $row['label'],
            'created_at' => $row['created_at'],
            'passenger' => json_decode((string) $row['passenger_json'], true),
            'result' => json_decode((string) $row['result_json'], true),
        ];
    }

    public function deleteForUser(int $id, int $userId): bool
    {
        $stmt = $this->pdo->prepare('DELETE FROM predictions WHERE id = ? AND user_id = ?');
        $stmt->execute([$id, $userId]);
        return $stmt->rowCount() > 0;
    }

    /**
     * @return array{total: int, satisfied: int, needs_review: int, review_rate: float}
     */
    public function statsForUser(int $userId): array
    {
        $stmt = $this->pdo->prepare(
            "SELECT COUNT(*) AS total,
                    COALESCE(SUM(satisfaction = 'Satisfied'), 0) AS satisfied,
                    COALESCE(SUM(needs_review), 0) AS review
             FROM predictions WHERE user_id = ?"
        );
        $stmt->execute([$userId]);
        $row = (array) $stmt->fetch();
        $total = (int) ($row['total'] ?? 0);
        $review = (int) ($row['review'] ?? 0);
        return [
            'total' => $total,
            'satisfied' => (int) ($row['satisfied'] ?? 0),
            'needs_review' => $review,
            'review_rate' => $total > 0 ? $review / $total : 0.0,
        ];
    }
}
