<?php

declare(strict_types=1);

namespace App\Tests;

final class Fixtures
{
    /**
     * @return array<string, mixed>
     */
    public static function passenger(): array
    {
        return [
            'Gender' => 'Female', 'Customer Type' => 'Loyal Customer', 'Age' => 35,
            'Type of Travel' => 'Business travel', 'Class' => 'Business', 'Flight Distance' => 1200,
            'Inflight wifi service' => 2, 'Departure/Arrival time convenient' => 3,
            'Ease of Online booking' => 2, 'Gate location' => 3, 'Food and drink' => 3,
            'Online boarding' => 2, 'Seat comfort' => 3, 'Inflight entertainment' => 3,
            'On-board service' => 3, 'Leg room service' => 3, 'Baggage handling' => 4,
            'Checkin service' => 3, 'Inflight service' => 4, 'Cleanliness' => 3,
            'Departure Delay in Minutes' => 10, 'Arrival Delay in Minutes' => 15,
        ];
    }
}
