<?php

declare(strict_types=1);

namespace App\Tests\Integration;

use App\App;
use App\Config;
use App\Database;
use App\Http\Request;
use App\Http\Response;
use App\Tests\FakeMlClient;
use App\Tests\Fixtures;
use PHPUnit\Framework\TestCase;

/**
 * Exercises the full HTTP kernel (routing, auth, validation, persistence,
 * CORS) with a fake research engine.
 */
final class ApiTest extends TestCase
{
    private App $app;
    private FakeMlClient $ml;

    protected function setUp(): void
    {
        $this->ml = new FakeMlClient();
        $config = new Config(':memory:', 'http://ml', 'http://localhost:4200', 3600, 5, 'test');
        $this->app = new App($config, Database::connect(':memory:'), $this->ml);
    }

    /**
     * @param array<string, mixed>|null $body
     */
    private function call(string $method, string $path, ?array $body = null, ?string $token = null): Response
    {
        $headers = ['origin' => 'http://localhost:4200'];
        if ($token !== null) {
            $headers['authorization'] = 'Bearer ' . $token;
        }
        return $this->app->handle(new Request($method, $path, $headers, $body === null ? '' : (string) json_encode($body)));
    }

    private function token(): string
    {
        $res = $this->call('POST', '/api/auth/register', ['name' => 'Test', 'email' => 't@example.com', 'password' => 'password1']);
        self::assertSame(201, $res->status);
        return (string) $res->data()['token'];
    }

    public function testHealthReportsMlStatus(): void
    {
        $res = $this->call('GET', '/api/health');
        self::assertSame(200, $res->status);
        self::assertSame('ok', $res->data()['ml_service']);
        $this->ml->down = true;
        self::assertSame('down', $this->call('GET', '/api/health')->data()['ml_service']);
    }

    public function testCorsPreflight(): void
    {
        $res = $this->call('OPTIONS', '/api/predictions');
        self::assertSame(204, $res->status);
        self::assertSame('http://localhost:4200', $res->headers['Access-Control-Allow-Origin']);
    }

    public function testPredictionsRequireLogin(): void
    {
        self::assertSame(401, $this->call('GET', '/api/predictions')->status);
        self::assertSame(401, $this->call('POST', '/api/predictions', ['passenger' => Fixtures::passenger()])->status);
    }

    public function testFullPredictionRecordFlow(): void
    {
        $token = $this->token();
        $created = $this->call('POST', '/api/predictions', ['passenger' => Fixtures::passenger(), 'label' => 'Case A'], $token);
        self::assertSame(201, $created->status);
        $id = $created->data()['id'];
        self::assertSame('/analyze', $this->ml->calls[0]['path']);

        $list = $this->call('GET', '/api/predictions', null, $token)->data();
        self::assertCount(1, $list['items']);
        self::assertTrue($list['items'][0]['needs_review']);
        self::assertSame(1, $list['stats']['needs_review']);

        $detail = $this->call('GET', "/api/predictions/$id", null, $token);
        self::assertSame(200, $detail->status);
        self::assertSame('Case A', $detail->data()['label']);
        self::assertSame(0.3, $detail->data()['result']['probabilities']['satisfied']);

        self::assertSame(204, $this->call('DELETE', "/api/predictions/$id", null, $token)->status);
        self::assertSame(404, $this->call('GET', "/api/predictions/$id", null, $token)->status);
    }

    public function testUsersCannotReadOtherUsersRecords(): void
    {
        $owner = $this->token();
        $id = $this->call('POST', '/api/predictions', ['passenger' => Fixtures::passenger()], $owner)->data()['id'];
        $other = $this->call('POST', '/api/auth/register', ['name' => 'B', 'email' => 'b@example.com', 'password' => 'password1'])->data()['token'];
        self::assertSame(404, $this->call('GET', "/api/predictions/$id", null, (string) $other)->status);
    }

    public function testInvalidPassengerNeverReachesModel(): void
    {
        $p = Fixtures::passenger();
        $p['Seat comfort'] = 9;
        $res = $this->call('POST', '/api/predictions', ['passenger' => $p], $this->token());
        self::assertSame(422, $res->status);
        self::assertArrayHasKey('Seat comfort', $res->data()['details']);
        self::assertSame([], $this->ml->calls);
    }

    public function testWhatIfValidatesChanges(): void
    {
        $token = $this->token();
        $ok = $this->call('POST', '/api/whatif', ['passenger' => Fixtures::passenger(), 'changes' => ['Online boarding' => 5]], $token);
        self::assertSame(200, $ok->status);
        $bad = $this->call('POST', '/api/whatif', ['passenger' => Fixtures::passenger(), 'changes' => ['Age' => 20]], $token);
        self::assertSame(422, $bad->status);
    }

    public function testRecommendationsProxy(): void
    {
        $res = $this->call('POST', '/api/recommendations', ['passenger' => Fixtures::passenger(), 'max_step' => 2], $this->token());
        self::assertSame(200, $res->status);
        self::assertSame(2, $this->ml->calls[0]['payload']['max_step'] ?? null);
    }

    public function testMlOutageIsReportedAsServiceUnavailable(): void
    {
        $token = $this->token();
        $this->ml->down = true;
        self::assertSame(503, $this->call('POST', '/api/predictions', ['passenger' => Fixtures::passenger()], $token)->status);
    }

    public function testInvalidJsonAndUnknownRoute(): void
    {
        $res = $this->app->handle(new Request('POST', '/api/auth/login', [], '{bad'));
        self::assertSame(400, $res->status);
        self::assertSame(404, $this->call('GET', '/api/unknown')->status);
    }
}
