<?php

declare(strict_types=1);

namespace App\Validation;

use App\Http\HttpException;

/**
 * Catalogue of model input fields and request validation.
 * Mirrors ml-service/airline_ml/preprocessing.py so bad input is rejected
 * in PHP before the research model is called.
 */
final class PassengerSchema
{
    /** @var array<string, list<string>> */
    public const CATEGORICAL = [
        'Gender' => ['Female', 'Male'],
        'Customer Type' => ['Loyal Customer', 'disloyal Customer'],
        'Type of Travel' => ['Business travel', 'Personal Travel'],
        'Class' => ['Business', 'Eco', 'Eco Plus'],
    ];

    /** @var list<string> */
    public const SERVICE_RATINGS = [
        'Inflight wifi service',
        'Departure/Arrival time convenient',
        'Ease of Online booking',
        'Gate location',
        'Food and drink',
        'Online boarding',
        'Seat comfort',
        'Inflight entertainment',
        'On-board service',
        'Leg room service',
        'Baggage handling',
        'Checkin service',
        'Inflight service',
        'Cleanliness',
    ];

    /** @var array<string, array{min: int, max: int, unit: string}> */
    public const NUMERIC = [
        'Age' => ['min' => 1, 'max' => 120, 'unit' => 'years'],
        'Flight Distance' => ['min' => 0, 'max' => 20000, 'unit' => 'miles'],
        'Departure Delay in Minutes' => ['min' => 0, 'max' => 2000, 'unit' => 'minutes'],
        'Arrival Delay in Minutes' => ['min' => 0, 'max' => 2000, 'unit' => 'minutes'],
    ];

    /**
     * @return list<array<string, mixed>>
     */
    public static function catalog(): array
    {
        $fields = [];
        foreach (self::CATEGORICAL as $name => $options) {
            $fields[] = ['name' => $name, 'type' => 'category', 'options' => $options, 'group' => 'passenger'];
        }
        foreach (self::NUMERIC as $name => $range) {
            $fields[] = ['name' => $name, 'type' => 'number', 'group' => str_contains($name, 'Delay') ? 'delay' : 'passenger'] + $range;
        }
        foreach (self::SERVICE_RATINGS as $name) {
            $fields[] = [
                'name' => $name, 'type' => 'rating', 'min' => 0, 'max' => 5,
                'group' => 'service', 'adjustable_in_what_if' => true,
                'note' => '0 = not applicable',
            ];
        }
        return $fields;
    }

    /**
     * @param mixed $passenger
     * @return array<string, mixed>
     */
    public static function validate(mixed $passenger): array
    {
        if (!is_array($passenger) || array_is_list($passenger)) {
            throw new HttpException(422, 'Validation failed.', ['passenger' => 'Passenger must be an object.']);
        }
        $errors = [];
        $clean = [];
        foreach (self::CATEGORICAL as $name => $options) {
            $value = $passenger[$name] ?? null;
            if (!is_string($value) || !in_array($value, $options, true)) {
                $errors[$name] = 'Must be one of: ' . implode(', ', $options) . '.';
            } else {
                $clean[$name] = $value;
            }
        }
        foreach (self::NUMERIC as $name => $range) {
            $value = $passenger[$name] ?? null;
            if ($name === 'Arrival Delay in Minutes' && ($value === null || $value === '')) {
                continue; // imputed by the model service
            }
            if (!is_numeric($value) || $value < $range['min'] || $value > $range['max']) {
                $errors[$name] = sprintf('Must be a number from %d to %d.', $range['min'], $range['max']);
            } else {
                $clean[$name] = $value + 0;
            }
        }
        foreach (self::SERVICE_RATINGS as $name) {
            $value = $passenger[$name] ?? null;
            if (!is_numeric($value) || (float) $value != (int) $value || $value < 0 || $value > 5) {
                $errors[$name] = 'Must be a whole rating from 0 to 5.';
            } else {
                $clean[$name] = (int) $value;
            }
        }
        if ($errors !== []) {
            throw new HttpException(422, 'Validation failed.', $errors);
        }
        return $clean;
    }
}
