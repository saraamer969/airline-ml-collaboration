<?php

declare(strict_types=1);

namespace App\Tests\Unit;

use App\Http\HttpException;
use App\Tests\Fixtures;
use App\Validation\PassengerSchema;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\TestCase;

final class PassengerSchemaTest extends TestCase
{
    public function testValidPassengerPasses(): void
    {
        $clean = PassengerSchema::validate(Fixtures::passenger());
        self::assertSame('Business', $clean['Class']);
        self::assertSame(2, $clean['Online boarding']);
    }

    public function testArrivalDelayIsOptional(): void
    {
        $p = Fixtures::passenger();
        unset($p['Arrival Delay in Minutes']);
        self::assertArrayNotHasKey('Arrival Delay in Minutes', PassengerSchema::validate($p));
    }

    /**
     * @return iterable<string, array{string, mixed}>
     */
    public static function invalidValues(): iterable
    {
        yield 'unknown class' => ['Class', 'First'];
        yield 'rating too high' => ['Seat comfort', 6];
        yield 'fractional rating' => ['Seat comfort', 2.5];
        yield 'negative distance' => ['Flight Distance', -5];
        yield 'text age' => ['Age', 'old'];
    }

    #[DataProvider('invalidValues')]
    public function testInvalidValuesAreRejected(string $field, mixed $value): void
    {
        $p = Fixtures::passenger();
        $p[$field] = $value;
        try {
            PassengerSchema::validate($p);
            self::fail('Expected validation error');
        } catch (HttpException $e) {
            self::assertSame(422, $e->status);
            self::assertArrayHasKey($field, $e->details);
        }
    }

    public function testCatalogListsEveryModelInput(): void
    {
        self::assertCount(22, PassengerSchema::catalog());
    }
}
