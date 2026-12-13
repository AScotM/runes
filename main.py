#!/usr/bin/env python3

import argparse
import os
import select
import termios
import tty
from collections import Counter
import math
import random
import shutil
import sys
import time
from dataclasses import dataclass
from typing import Dict, List, Tuple

RUNES = [
    "ᚠ", "ᚢ", "ᚦ", "ᚨ", "ᚱ", "ᚲ", "ᚷ", "ᚹ",
    "ᚺ", "ᚾ", "ᛁ", "ᛃ", "ᛇ", "ᛈ", "ᛉ", "ᛋ",
    "ᛏ", "ᛒ", "ᛖ", "ᛗ", "ᛚ", "ᛜ", "ᛟ", "ᛞ",
]

ORNAMENTS = [" ", " ", " ", "·", "•", "⋄", "◦", "˖", "˙", " "]

RUNE_EFFECTS = {
    "ᚠ": {"heat": 1.02, "flow": 0.42, "memory": 1.16, "phase": 0.18},
    "ᚢ": {"heat": 0.98, "flow": 0.48, "memory": 1.12, "phase": 0.30},
    "ᚦ": {"heat": 0.94, "flow": 0.36, "memory": 1.22, "phase": 0.54},
    "ᚨ": {"heat": 1.00, "flow": 0.40, "memory": 1.15, "phase": 0.22},
    "ᚱ": {"heat": 1.01, "flow": 0.50, "memory": 1.05, "phase": 0.38},
    "ᚲ": {"heat": 1.04, "flow": 0.39, "memory": 1.18, "phase": 0.60},
    "ᚷ": {"heat": 1.06, "flow": 0.44, "memory": 1.04, "phase": 0.48},
    "ᚹ": {"heat": 0.97, "flow": 0.54, "memory": 1.08, "phase": 0.28},
    "ᚺ": {"heat": 0.92, "flow": 0.34, "memory": 1.26, "phase": 0.68},
    "ᚾ": {"heat": 0.99, "flow": 0.46, "memory": 1.10, "phase": 0.26},
    "ᛁ": {"heat": 1.00, "flow": 0.38, "memory": 1.20, "phase": 0.12},
    "ᛃ": {"heat": 1.03, "flow": 0.47, "memory": 1.02, "phase": 0.42},
    "ᛇ": {"heat": 0.90, "flow": 0.35, "memory": 1.30, "phase": 0.78},
    "ᛈ": {"heat": 1.05, "flow": 0.43, "memory": 1.08, "phase": 0.34},
    "ᛉ": {"heat": 0.88, "flow": 0.33, "memory": 1.34, "phase": 0.86},
    "ᛋ": {"heat": 1.08, "flow": 0.52, "memory": 0.98, "phase": 0.20},
    "ᛏ": {"heat": 1.04, "flow": 0.37, "memory": 1.12, "phase": 0.50},
    "ᛒ": {"heat": 1.01, "flow": 0.40, "memory": 1.18, "phase": 0.58},
    "ᛖ": {"heat": 0.96, "flow": 0.37, "memory": 1.24, "phase": 0.72},
    "ᛗ": {"heat": 1.06, "flow": 0.41, "memory": 1.06, "phase": 0.24},
    "ᛚ": {"heat": 0.95, "flow": 0.45, "memory": 1.20, "phase": 0.64},
    "ᛜ": {"heat": 0.86, "flow": 0.31, "memory": 1.38, "phase": 0.94},
    "ᛟ": {"heat": 1.07, "flow": 0.36, "memory": 1.04, "phase": 0.56},
    "ᛞ": {"heat": 1.03, "flow": 0.46, "memory": 1.00, "phase": 0.32},
}


@dataclass
class Cell:
    energy: float = 0.0
    memory: float = 0.0
    flow_x: float = 0.0
    flow_y: float = 0.0
    phase: float = 0.0
    rune: str = " "
    age: int = 0


class RuneField:
    def __init__(
        self,
        width: int,
        height: int,
        seed_count: int,
        seed: int,
        cooling: float,
        diffusion: float,
        turbulence: float,
        birth_threshold: float,
        memory_decay: float,
        rune_decay: float,
        symmetry: float,
        ornament_bias: float,
        repeat: bool = False,
        repeat_cycles: int = 0,
    ) -> None:
        self.width = width
        self.height = height
        self.seed_count = seed_count
        self.seed = seed
        self.cooling = cooling
        self.diffusion = diffusion
        self.turbulence = turbulence
        self.birth_threshold = birth_threshold
        self.memory_decay = memory_decay
        self.rune_decay = rune_decay
        self.symmetry = max(0.0, min(1.0, symmetry))
        self.ornament_bias = max(0.0, min(1.0, ornament_bias))
        self.repeat = repeat
        self.repeat_cycles = repeat_cycles
        self.rng = random.Random(seed)
        self.grid: List[List[Cell]] = [[Cell() for _ in range(width)] for _ in range(height)]
        self.frame = 0
        self.cycle = 0
        self.neighbor_cache = [[self.neighbors(x, y) for x in range(width)] for y in range(height)]
        self.palette = "obsidian"
        self.color = False
        self.cycle_length = 500
        self.seed_field()
        self.save_initial_state()

    def save_initial_state(self) -> None:
        self.initial_rng = self.rng.getstate()
        self.initial_energy = [[cell.energy for cell in row] for row in self.grid]
        self.initial_memory = [[cell.memory for cell in row] for row in self.grid]
        self.initial_flow_x = [[cell.flow_x for cell in row] for row in self.grid]
        self.initial_flow_y = [[cell.flow_y for cell in row] for row in self.grid]
        self.initial_phase = [[cell.phase for cell in row] for row in self.grid]
        self.initial_rune = [[cell.rune for cell in row] for row in self.grid]
        self.initial_age = [[cell.age for cell in row] for row in self.grid]

    def reset_to_initial(self) -> None:
        for y in range(self.height):
            for x in range(self.width):
                self.grid[y][x].energy = self.initial_energy[y][x]
                self.grid[y][x].memory = self.initial_memory[y][x]
                self.grid[y][x].flow_x = self.initial_flow_x[y][x]
                self.grid[y][x].flow_y = self.initial_flow_y[y][x]
                self.grid[y][x].phase = self.initial_phase[y][x]
                self.grid[y][x].rune = self.initial_rune[y][x]
                self.grid[y][x].age = self.initial_age[y][x]
        self.rng.setstate(self.initial_rng)
        self.frame = 0
        self.cycle += 1

    def mirrored_points(self, x: int, y: int) -> List[Tuple[int, int]]:
        pts = {
            (x, y),
            (self.width - 1 - x, y),
            (x, self.height - 1 - y),
            (self.width - 1 - x, self.height - 1 - y),
        }
        return sorted(pts)

    def seed_field(self) -> None:
        cx = (self.width - 1) / 2.0
        cy = (self.height - 1) / 2.0
        radius_x = self.width / 3.3
        radius_y = self.height / 3.6

        for _ in range(self.seed_count):
            angle = self.rng.uniform(0.0, math.tau)
            dist = math.sqrt(self.rng.random()) * 0.95
            x = int(cx + math.cos(angle) * radius_x * dist)
            y = int(cy + math.sin(angle) * radius_y * dist)
            x = max(0, min(self.width - 1, x))
            y = max(0, min(self.height - 1, y))

            rune = self.rng.choice(RUNES)
            effects = RUNE_EFFECTS[rune]
            points = self.mirrored_points(x, y) if self.rng.random() < self.symmetry else [(x, y)]

            for px, py in points:
                cell = self.grid[py][px]
                drift_angle = math.atan2(py - cy, px - cx + 1e-9)
                cell.energy = self.rng.uniform(0.36, 0.72) * effects["heat"]
                cell.memory = self.rng.uniform(0.42, 0.86) * effects["memory"]
                cell.flow_x = math.cos(drift_angle) * effects["flow"] * 0.35
                cell.flow_y = math.sin(drift_angle) * effects["flow"] * 0.35
                cell.phase = effects["phase"] + self.rng.random() * 0.12
                cell.rune = rune
                cell.age = self.rng.randint(0, 5)

    def neighbors(self, x: int, y: int) -> List[Tuple[int, int]]:
        out: List[Tuple[int, int]] = []
        for dy in (-1, 0, 1):
            ny = y + dy
            if ny < 0 or ny >= self.height:
                continue
            for dx in (-1, 0, 1):
                nx = x + dx
                if nx < 0 or nx >= self.width:
                    continue
                if dx == 0 and dy == 0:
                    continue
                out.append((nx, ny))
        return out

    def dominant_rune(self, x: int, y: int) -> str:
        scores: Dict[str, float] = {}
        for nx, ny in self.neighbor_cache[y][x]:
            rune = self.grid[ny][nx].rune
            if rune == " ":
                continue
            score = self.grid[ny][nx].memory * 0.8 + self.grid[ny][nx].energy * 0.4
            scores[rune] = scores.get(rune, 0.0) + score
        if not scores:
            return self.rng.choice(RUNES)
        return max(scores.items(), key=lambda item: item[1])[0]

    def weighted_rune_shift(self, base_rune: str, energy: float, memory: float, phase: float) -> str:
        idx = RUNES.index(base_rune)
        shift = int(abs(math.sin(phase + energy * 0.35 + memory * 0.45)) * 2.2)
        direction = -1 if math.cos(phase + memory) < 0 else 1
        return RUNES[(idx + direction * shift) % len(RUNES)]

    def symmetry_blend(self, x: int, y: int, energy: float, memory: float, phase: float) -> Tuple[float, float, float]:
        mx = self.width - 1 - x
        my = self.height - 1 - y
        mirror = self.grid[my][mx]
        energy = energy * (1.0 - self.symmetry * 0.18) + mirror.energy * (self.symmetry * 0.18)
        memory = memory * (1.0 - self.symmetry * 0.22) + mirror.memory * (self.symmetry * 0.22)
        phase = (phase + ((mirror.phase - phase + math.pi) % math.tau - math.pi) * self.symmetry * 0.12) % math.tau
        return energy, memory, phase

    def step(self) -> None:
        new_grid: List[List[Cell]] = [[Cell() for _ in range(self.width)] for _ in range(self.height)]
        pulse = 0.5 + 0.5 * math.sin(self.frame * 0.032)

        for y in range(self.height):
            for x in range(self.width):
                cell = self.grid[y][x]
                nbs = self.neighbor_cache[y][x]

                if nbs:
                    avg_energy = sum(self.grid[ny][nx].energy for nx, ny in nbs) / len(nbs)
                    avg_memory = sum(self.grid[ny][nx].memory for nx, ny in nbs) / len(nbs)
                    avg_flow_x = sum(self.grid[ny][nx].flow_x for nx, ny in nbs) / len(nbs)
                    avg_flow_y = sum(self.grid[ny][nx].flow_y for nx, ny in nbs) / len(nbs)
                    avg_phase = math.atan2(
                        sum(math.sin(self.grid[ny][nx].phase) for nx, ny in nbs),
                        sum(math.cos(self.grid[ny][nx].phase) for nx, ny in nbs),
                    )
                else:
                    avg_energy = cell.energy
                    avg_memory = cell.memory
                    avg_flow_x = cell.flow_x
                    avg_flow_y = cell.flow_y
                    avg_phase = cell.phase

                cx = (self.width - 1) / 2.0
                cy = (self.height - 1) / 2.0
                dx = x - cx
                dy = y - cy
                radial = math.hypot(dx, dy)
                radial_norm = radial / max(1.0, min(self.width, self.height) / 2.0)
                angle = math.atan2(dy, dx + 1e-9)

                curl_x = -math.sin(angle) * 0.08
                curl_y = math.cos(angle) * 0.08
                turbulence_x = self.rng.uniform(-self.turbulence, self.turbulence) * 0.35
                turbulence_y = self.rng.uniform(-self.turbulence, self.turbulence) * 0.35

                flow_x = cell.flow_x * 0.78 + avg_flow_x * 0.18 + curl_x + turbulence_x
                flow_y = cell.flow_y * 0.78 + avg_flow_y * 0.18 + curl_y + turbulence_y

                # Semi-Lagrangian transport: sample the upstream field.
                upstream_x = max(0, min(self.width - 1, x - flow_x * 2))
                upstream_y = max(0, min(self.height - 1, y - flow_y * 2))
                x0, y0 = int(upstream_x), int(upstream_y)
                x1, y1 = min(x0 + 1, self.width - 1), min(y0 + 1, self.height - 1)
                fx, fy = upstream_x - x0, upstream_y - y0
                def transport(attribute):
                    return sum(getattr(self.grid[yy][xx], attribute) * weight
                               for xx, yy, weight in (
                                   (x0, y0, (1-fx)*(1-fy)), (x1, y0, fx*(1-fy)),
                                   (x0, y1, (1-fx)*fy), (x1, y1, fx*fy)))

                # Bounded excitation, local inhibition and dissipative diffusion.
                wave = 0.5 + 0.5 * math.sin(radial * 0.48 - self.frame * 0.09 + 2 * math.cos(angle * 4))
                source = 0.065 * wave * math.exp(-radial_norm * 0.65)
                excitation = 0.18 * cell.energy * (1 - min(1.0, cell.energy))
                energy = (cell.energy * (1 - self.cooling)
                          + self.diffusion * (avg_energy - cell.energy)
                          + 0.18 * (transport("energy") - cell.energy)
                          + excitation - 0.18 * cell.memory * cell.energy + source)
                memory = (cell.memory * (1 - self.memory_decay)
                          + 0.12 * (avg_memory - cell.memory)
                          + 0.10 * (transport("memory") - cell.memory)
                          + 0.035 * energy - 0.045 * cell.memory)
                delta = (avg_phase - cell.phase + math.pi) % math.tau - math.pi
                phase = (cell.phase + 0.14 * delta + 0.05 * memory + 0.04 * energy) % math.tau
                if cell.rune != " ":
                    effects = RUNE_EFFECTS[cell.rune]
                    energy *= 1 + (effects["heat"] - 1) * 0.12
                    memory *= 1 + (effects["memory"] - 1) * 0.025
                    flow_x *= 0.8 + effects["flow"] * 0.2
                    flow_y *= 0.8 + effects["flow"] * 0.2
                    phase = (phase + effects["phase"] * 0.014) % math.tau

                energy, memory, phase = self.symmetry_blend(x, y, energy, memory, phase)

                energy = max(0.0, min(1.6, energy))
                memory = max(0.0, min(1.8, memory))
                flow_x = max(-1.2, min(1.2, flow_x))
                flow_y = max(-1.2, min(1.2, flow_y))

                next_cell = new_grid[y][x]
                next_cell.energy = energy
                next_cell.memory = memory
                next_cell.flow_x = flow_x
                next_cell.flow_y = flow_y
                next_cell.phase = phase
                next_cell.age = cell.age + 1 if cell.rune != " " else 0

                pressure = energy * 0.72 + memory * 1.08 + abs(flow_x) * 0.04 + abs(flow_y) * 0.04

                if pressure >= self.birth_threshold:
                    base_rune = cell.rune if cell.rune != " " else self.dominant_rune(x, y)
                    if self.rng.random() < 0.78:
                        next_cell.rune = base_rune
                    else:
                        next_cell.rune = self.weighted_rune_shift(base_rune, energy, memory, phase)
                else:
                    if cell.rune != " " and pressure > self.birth_threshold * self.rune_decay:
                        next_cell.rune = cell.rune
                    else:
                        next_cell.rune = " "

        self.grid = new_grid
        self.inject_spores()
        self.frame += 1

        if self.repeat and (self.repeat_cycles == 0 or self.cycle < self.repeat_cycles - 1):
            if self.frame >= self.cycle_length:
                self.reset_to_initial()

    def inject_spores(self) -> None:
        count = max(1, (self.width * self.height) // 420)
        cx = (self.width - 1) / 2.0
        cy = (self.height - 1) / 2.0

        for _ in range(count):
            if self.rng.random() > 0.20:
                continue

            angle = self.rng.uniform(0.0, math.tau)
            radius_x = self.width / 3.8
            radius_y = self.height / 4.2
            dist = math.sqrt(self.rng.random()) * 0.85
            x = int(cx + math.cos(angle) * radius_x * dist)
            y = int(cy + math.sin(angle) * radius_y * dist)
            x = max(0, min(self.width - 1, x))
            y = max(0, min(self.height - 1, y))

            rune = self.dominant_rune(x, y)
            effects = RUNE_EFFECTS[rune]
            points = self.mirrored_points(x, y) if self.rng.random() < self.symmetry else [(x, y)]

            for px, py in points:
                cell = self.grid[py][px]
                if cell.energy < 0.45:
                    cell.energy = min(1.6, cell.energy + self.rng.uniform(0.12, 0.32) * effects["heat"])
                    cell.memory = min(1.8, cell.memory + self.rng.uniform(0.08, 0.18) * effects["memory"])
                    cell.phase = (cell.phase + effects["phase"] * 0.4) % math.tau
                    if cell.energy + cell.memory > self.birth_threshold * 0.82:
                        cell.rune = rune

    def ornament_char(self, cell: Cell, rng: random.Random) -> str:
        residue = cell.energy * 0.40 + cell.memory * 0.72
        if residue < 0.10:
            return " "
        if residue < 0.20:
            return rng.choice([" ", " ", "·"])
        if residue < 0.30:
            return rng.choice(["·", "˙", "◦"])
        if residue < 0.42:
            return rng.choice(["•", "⋄", "·"])
        return rng.choice(ORNAMENTS)

    def render(self) -> str:
        rng = random.Random(self.seed ^ (self.frame * 0x9E3779B9))
        lines = []
        colors = PALETTES[self.palette]
        for row in self.grid:
            chars = []
            previous = None
            for cell in row:
                intensity = cell.energy * 0.65 + cell.memory * 0.85
                if cell.rune != " " and (intensity > 0.60 or rng.random() > self.ornament_bias):
                    glyph = cell.rune
                else:
                    glyph = self.ornament_char(cell, rng)
                level = min(4, int(intensity * 5))
                if self.color and level != previous:
                    r, g, b = colors[level]
                    chars.append(f"\x1b[38;2;{r};{g};{b}m")
                    previous = level
                chars.append(glyph)
            lines.append("".join(chars) + ("\x1b[0m" if self.color else ""))
        return "\n".join(lines)

    def stats(self) -> str:
        energies = []
        memories = []
        rune_count = 0
        unique = set()

        for row in self.grid:
            for cell in row:
                energies.append(cell.energy)
                memories.append(cell.memory)
                if cell.rune != " ":
                    rune_count += 1
                    unique.add(cell.rune)

        mean_energy = sum(energies) / len(energies) if energies else 0.0
        mean_memory = sum(memories) / len(memories) if memories else 0.0

        counts = Counter(cell.rune for row in self.grid for cell in row if cell.rune != " ")
        entropy = -sum((n / rune_count) * math.log(n / rune_count) for n in counts.values()) / math.log(len(RUNES)) if rune_count else 0.0
        coherence = abs(sum(complex(math.cos(c.phase), math.sin(c.phase)) for row in self.grid for c in row)) / (self.width * self.height)
        cycle_info = f"cycle={self.cycle+1} " if self.repeat else ""
        return (
            f"{cycle_info}frame={self.frame} "
            f"runes={rune_count} "
            f"unique={len(unique)} "
            f"energy={mean_energy:.3f} "
            f"memory={mean_memory:.3f} entropy={entropy:.3f} coherence={coherence:.3f}"
        )


PALETTES = {
    "obsidian": [(57,48,68),(95,75,120),(145,115,180),(190,165,220),(237,224,255)],
    "frost": [(35,60,85),(65,105,145),(100,150,190),(165,205,235),(228,244,255)],
    "ember": [(70,32,25),(120,55,35),(180,93,54),(233,163,101),(255,225,163)],
    "druid": [(30,60,42),(55,95,65),(81,131,91),(153,189,130),(216,239,181)],
    "lunar": [(56,59,73),(85,90,105),(116,121,135),(181,186,199),(232,234,240)],
}


def detect_size(width: int, height: int) -> Tuple[int, int]:
    if width > 0 and height > 0:
        return width, height
    size = shutil.get_terminal_size((100, 32))
    final_width = width if width > 0 else max(1, size.columns - 1)
    final_height = height if height > 0 else max(1, size.lines - 3)
    return final_width, final_height


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="runefield")
    parser.add_argument("--width", type=int, default=0)
    parser.add_argument("--height", type=int, default=0)
    parser.add_argument("--seed-count", type=int, default=14)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--frames", type=int, default=0)
    parser.add_argument("--delay", type=float, default=0.09)
    parser.add_argument("--cooling", type=float, default=0.075)
    parser.add_argument("--diffusion", type=float, default=0.10)
    parser.add_argument("--turbulence", type=float, default=0.07)
    parser.add_argument("--birth-threshold", type=float, default=0.56)
    parser.add_argument("--memory-decay", type=float, default=0.018)
    parser.add_argument("--rune-decay", type=float, default=0.94)
    parser.add_argument("--symmetry", type=float, default=0.90)
    parser.add_argument("--ornament-bias", type=float, default=0.55)
    parser.add_argument("--stats", action="store_true")
    parser.add_argument("--repeat", action="store_true", help="Repeat the entire sequence in a loop")
    parser.add_argument("--repeat-cycles", type=int, default=0, help="Number of cycles to repeat (0 = infinite)")
    parser.add_argument("--palette", choices=PALETTES, default="obsidian")
    parser.add_argument("--no-color", action="store_true")
    parser.add_argument("--cycle-length", type=int, default=500)
    args = parser.parse_args()
    for name in ("cooling", "diffusion", "turbulence", "memory_decay", "rune_decay", "symmetry", "ornament_bias"):
        if not 0 <= getattr(args, name) <= 1:
            parser.error(f"--{name.replace('_', '-')} must be between 0 and 1")
    if not math.isfinite(args.delay) or args.delay < 0 or not 0 < args.birth_threshold <= 3:
        parser.error("invalid delay or birth threshold")
    if min(args.width, args.height, args.frames, args.seed_count, args.repeat_cycles) < 0 or args.cycle_length < 1:
        parser.error("dimensions and counts must be nonnegative; cycle length must be positive")
    return args


def clear_and_home() -> None:
    sys.stdout.write("\x1b[2J\x1b[H")
    sys.stdout.flush()


def main() -> int:
    args = parse_args()
    width, height = detect_size(args.width, args.height)
    if width * height > 100000:
        raise SystemExit("Grid exceeds 100000 cells")

    field = RuneField(
        width=width,
        height=height,
        seed_count=args.seed_count,
        seed=args.seed,
        cooling=args.cooling,
        diffusion=args.diffusion,
        turbulence=args.turbulence,
        birth_threshold=args.birth_threshold,
        memory_decay=args.memory_decay,
        rune_decay=args.rune_decay,
        symmetry=args.symmetry,
        ornament_bias=args.ornament_bias,
        repeat=args.repeat,
        repeat_cycles=args.repeat_cycles,
    )

    field.palette = args.palette
    field.color = sys.stdout.isatty() and not args.no_color and "NO_COLOR" not in os.environ
    field.cycle_length = args.cycle_length
    frame_limit = args.frames or None
    if args.repeat and args.repeat_cycles:
        limit = args.repeat_cycles * args.cycle_length
        frame_limit = min(frame_limit, limit) if frame_limit else limit
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    old_terminal = termios.tcgetattr(sys.stdin) if interactive else None
    frame = 0
    paused = False
    try:
        if interactive:
            tty.setcbreak(sys.stdin.fileno())
            sys.stdout.write("\x1b[?1049h\x1b[?25l\x1b[2J")
        while frame_limit is None or frame < frame_limit:
            start = time.monotonic()
            if not paused:
                output = field.render()
                if args.stats:
                    output += "\n" + field.stats()
                if interactive:
                    output = "\x1b[H" + output + "\x1b[J"
                sys.stdout.write(output + ("" if interactive else "\n"))
                sys.stdout.flush()
                field.step()
                frame += 1
            remaining = max(0, args.delay - (time.monotonic() - start))
            if interactive:
                if select.select([sys.stdin], [], [], max(0.03, remaining))[0]:
                    key = sys.stdin.read(1).lower()
                    if key in ("q", "\x1b"):
                        break
                    if key == " ":
                        paused = not paused
                    if key == "p":
                        names = list(PALETTES)
                        field.palette = names[(names.index(field.palette) + 1) % len(names)]
                    if key == "r":
                        field.reset_to_initial()
                        field.cycle = 0
            else:
                time.sleep(remaining)
    except KeyboardInterrupt:
        pass
    finally:
        if interactive:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_terminal)
            sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
