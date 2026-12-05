<?php

declare(strict_types=1);

/** An elapsed-time watchdog. Wall time is diagnostic only. */
final class GuiHeartbeat
{
    private Closure $clock;
    private Closure $wall;
    private float $lastContact;
    private float $lastWall;
    private int $received = 0;

    public function __construct(?Closure $clock = null, ?Closure $wall = null)
    {
        $this->clock = $clock ?? static fn(): float => hrtime(true) / 1_000_000_000;
        $this->wall = $wall ?? static fn(): float => microtime(true);
        $this->contactTime();
    }

    private function contactTime(): void
    {
        $this->lastContact = ($this->clock)();
        $this->lastWall = ($this->wall)();
    }

    public function contact(): void
    {
        ++$this->received;
        $this->contactTime();
    }

    public function age(): float
    {
        return max(0.0, ($this->clock)() - $this->lastContact);
    }

    public function expired(): bool
    {
        return $this->age() > 15.0;
    }

    public function diagnostics(): array
    {
        $age = $this->age();
        return ['age_seconds' => round($age, 3),
            'wall_delta_seconds' => round(($this->wall)() - $this->lastWall - $age, 3),
            'received_commands' => $this->received, 'pid' => getmypid()];
    }
}
