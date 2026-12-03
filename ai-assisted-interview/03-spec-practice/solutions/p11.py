"""Reference solution for prompt 11: robot grid simulation."""

MOVES = {"U": (-1, 0), "D": (1, 0), "L": (0, -1), "R": (0, 1)}


def simulate_robots(grid, robots):
    """Run every robot's commands on the grid and return where each one ends up.

    grid:   list of equal-length strings, "." open and "#" wall. Row 0 is the top.
    robots: {robot_id: {"start": (row, col), "commands": "UDLR..."}}
    Each step, robots move one at a time in robot-id order (sorted). A move into a wall, off the grid,
    or into a cell another robot occupies at that moment is skipped: the robot stays put, no error.
    Robots whose commands have run out stay where they are (and still block others).
    Returns {robot_id: (row, col)}.
    Raises ValueError for an unknown command letter, a start on a wall or off the grid, or two robots
    starting on the same cell.
    """
    rows, cols = len(grid), len(grid[0]) if grid else 0

    def open_cell(r, c):
        return 0 <= r < rows and 0 <= c < cols and grid[r][c] != "#"

    order = sorted(robots)
    position = {}
    for rid in order:
        r, c = robots[rid]["start"]
        bad = set(robots[rid]["commands"]) - MOVES.keys()
        if bad:
            raise ValueError(f"robot {rid} has unknown commands {sorted(bad)}")
        if not open_cell(r, c):
            raise ValueError(f"robot {rid} starts on a wall or off the grid")
        if (r, c) in position.values():
            raise ValueError(f"robot {rid} starts on an occupied cell")
        position[rid] = (r, c)

    occupied = set(position.values())
    steps = max((len(robots[rid]["commands"]) for rid in order), default=0)
    for step in range(steps):
        for rid in order:
            commands = robots[rid]["commands"]
            if step >= len(commands):
                continue
            dr, dc = MOVES[commands[step]]
            r, c = position[rid]
            target = (r + dr, c + dc)
            if open_cell(*target) and target not in occupied:
                occupied.remove((r, c))
                occupied.add(target)
                position[rid] = target
    return position
