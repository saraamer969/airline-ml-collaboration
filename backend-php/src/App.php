<?php

declare(strict_types=1);

namespace App;

use App\Auth\AuthService;
use App\Controllers\AuthController;
use App\Controllers\PredictionController;
use App\Http\Cors;
use App\Http\HttpException;
use App\Http\Request;
use App\Http\Response;
use App\Http\Router;
use App\Ml\MlClient;
use App\Predictions\PredictionRepository;
use App\Validation\PassengerSchema;
use PDO;

/**
 * Application kernel: wires routes, CORS and error handling.
 */
final class App
{
    private Router $router;
    private Cors $cors;

    public function __construct(
        private readonly Config $config,
        PDO $pdo,
        private readonly MlClient $ml,
    ) {
        $this->cors = new Cors($config->corsAllowedOrigins);
        $auth = new AuthService($pdo, $config->tokenTtlSeconds);
        $authController = new AuthController($auth);
        $predictionController = new PredictionController($auth, new PredictionRepository($pdo), $ml);

        $r = new Router();
        $r->add('GET', '/api/health', fn (): Response => $this->health());
        $r->add('GET', '/api/catalog/features', fn (): Response => Response::json(['fields' => PassengerSchema::catalog()]));
        $r->add('GET', '/api/model', fn (): Response => Response::json($this->ml->call('GET', '/model-info')));
        $r->add('POST', '/api/auth/register', fn (Request $q): Response => $authController->register($q));
        $r->add('POST', '/api/auth/login', fn (Request $q): Response => $authController->login($q));
        $r->add('GET', '/api/auth/me', fn (Request $q): Response => $authController->me($q));
        $r->add('POST', '/api/auth/logout', fn (Request $q): Response => $authController->logout($q));
        $r->add('GET', '/api/predictions', fn (Request $q): Response => $predictionController->index($q));
        $r->add('POST', '/api/predictions', fn (Request $q): Response => $predictionController->create($q));
        $r->add('GET', '/api/predictions/{id}', fn (Request $q, array $p): Response => $predictionController->show($q, $p));
        $r->add('DELETE', '/api/predictions/{id}', fn (Request $q, array $p): Response => $predictionController->delete($q, $p));
        $r->add('POST', '/api/whatif', fn (Request $q): Response => $predictionController->whatIf($q));
        $r->add('POST', '/api/recommendations', fn (Request $q): Response => $predictionController->recommend($q));
        $this->router = $r;
    }

    public function handle(Request $request): Response
    {
        if ($this->cors->isPreflight($request)) {
            return $this->cors->apply($request, Response::noContent());
        }
        try {
            $response = $this->router->dispatch($request);
        } catch (HttpException $e) {
            $payload = ['error' => $e->getMessage()];
            if ($e->details !== []) {
                $payload['details'] = $e->details;
            }
            $response = Response::json($payload, $e->status);
        } catch (\Throwable $e) {
            error_log((string) $e);
            $response = Response::json(['error' => 'Internal server error.'], 500);
        }
        return $this->cors->apply($request, $response);
    }

    private function health(): Response
    {
        try {
            $ml = $this->ml->call('GET', '/health');
            $mlStatus = ($ml['status'] ?? '') === 'ok' ? 'ok' : 'degraded';
        } catch (HttpException) {
            $mlStatus = 'down';
        }
        return Response::json([
            'status' => 'ok',
            'service' => 'backend-php',
            'version' => $this->config->appVersion,
            'php' => PHP_VERSION,
            'ml_service' => $mlStatus,
        ]);
    }
}
