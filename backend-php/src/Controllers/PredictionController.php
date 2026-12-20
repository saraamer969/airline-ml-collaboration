<?php

declare(strict_types=1);

namespace App\Controllers;

use App\Auth\AuthService;
use App\Http\HttpException;
use App\Http\Request;
use App\Http\Response;
use App\Ml\MlClient;
use App\Predictions\PredictionRepository;
use App\Validation\PassengerSchema;

/**
 * Orchestrates research-model calls and stores prediction records.
 */
final class PredictionController
{
    public function __construct(
        private readonly AuthService $auth,
        private readonly PredictionRepository $predictions,
        private readonly MlClient $ml,
    ) {
    }

    /** POST /api/predictions : predict + explain + recommend, then store. */
    public function create(Request $request): Response
    {
        $user = $this->auth->userFromToken($request->bearerToken());
        $body = $request->json();
        $passenger = PassengerSchema::validate($body['passenger'] ?? null);
        $label = trim((string) ($body['label'] ?? ''));
        if ($label === '') {
            $label = sprintf('%s, %s, age %s', $passenger['Class'], $passenger['Type of Travel'], $passenger['Age']);
        }
        $label = mb_substr($label, 0, 120);

        $result = $this->ml->call('POST', '/analyze', [
            'passenger' => $passenger,
            'max_step' => $this->intInRange($body['max_step'] ?? 2, 1, 4, 'max_step'),
            'max_changes' => $this->intInRange($body['max_changes'] ?? 2, 1, 4, 'max_changes'),
        ]);
        $id = $this->predictions->create((int) $user['id'], $label, $passenger, $result);

        return Response::json([
            'id' => $id,
            'label' => $label,
            'passenger' => $passenger,
            'result' => $result,
        ], 201);
    }

    public function index(Request $request): Response
    {
        $user = $this->auth->userFromToken($request->bearerToken());
        $userId = (int) $user['id'];
        return Response::json([
            'items' => $this->predictions->listForUser($userId),
            'stats' => $this->predictions->statsForUser($userId),
        ]);
    }

    /**
     * @param array<string, string> $params
     */
    public function show(Request $request, array $params): Response
    {
        $user = $this->auth->userFromToken($request->bearerToken());
        $record = $this->predictions->findForUser($this->id($params), (int) $user['id']);
        if ($record === null) {
            throw new HttpException(404, 'Prediction record not found.');
        }
        return Response::json($record);
    }

    /**
     * @param array<string, string> $params
     */
    public function delete(Request $request, array $params): Response
    {
        $user = $this->auth->userFromToken($request->bearerToken());
        if (!$this->predictions->deleteForUser($this->id($params), (int) $user['id'])) {
            throw new HttpException(404, 'Prediction record not found.');
        }
        return Response::noContent();
    }

    /** POST /api/whatif : compare the prediction before/after rating changes. */
    public function whatIf(Request $request): Response
    {
        $this->auth->userFromToken($request->bearerToken());
        $body = $request->json();
        $passenger = PassengerSchema::validate($body['passenger'] ?? null);
        $changes = $body['changes'] ?? null;
        if (!is_array($changes) || $changes === [] || array_is_list($changes)) {
            throw new HttpException(422, 'Validation failed.', ['changes' => 'Provide at least one rating change.']);
        }
        foreach ($changes as $feature => $value) {
            if (!in_array($feature, PassengerSchema::SERVICE_RATINGS, true)) {
                throw new HttpException(422, 'Validation failed.', ['changes' => "'$feature' is not an adjustable service rating."]);
            }
            if (!is_int($value) || $value < 1 || $value > 5) {
                throw new HttpException(422, 'Validation failed.', ['changes' => "'$feature' must be a whole rating from 1 to 5."]);
            }
        }
        return Response::json($this->ml->call('POST', '/whatif', ['passenger' => $passenger, 'changes' => $changes]));
    }

    /** POST /api/recommendations : rank feasible service improvements. */
    public function recommend(Request $request): Response
    {
        $this->auth->userFromToken($request->bearerToken());
        $body = $request->json();
        $passenger = PassengerSchema::validate($body['passenger'] ?? null);
        return Response::json($this->ml->call('POST', '/recommend', [
            'passenger' => $passenger,
            'max_step' => $this->intInRange($body['max_step'] ?? 2, 1, 4, 'max_step'),
            'max_changes' => $this->intInRange($body['max_changes'] ?? 2, 1, 4, 'max_changes'),
            'top_n' => $this->intInRange($body['top_n'] ?? 5, 1, 14, 'top_n'),
        ]));
    }

    /**
     * @param array<string, string> $params
     */
    private function id(array $params): int
    {
        $id = $params['id'] ?? '';
        if (!ctype_digit($id)) {
            throw new HttpException(404, 'Prediction record not found.');
        }
        return (int) $id;
    }

    private function intInRange(mixed $value, int $min, int $max, string $name): int
    {
        if (!is_int($value) || $value < $min || $value > $max) {
            throw new HttpException(422, 'Validation failed.', [$name => "Must be an integer from $min to $max."]);
        }
        return $value;
    }
}
