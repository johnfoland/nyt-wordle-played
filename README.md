# New York Times Wordle Historical Solutions

This repository maintains a comprehensive, version-controlled historical archive of solutions for the New York Times Wordle game and its variants. The repository is designed with extensibility in mind to support future game variants (e.g., different word lengths, specialized dictionaries) while maintaining backward compatibility and consistent data structures.

## Repository Structure

The repository employs a variant-aware naming convention to support multiple Wordle game types:

- **`played_<N>.json`**: Machine-readable JSON data for N-letter variants
- **`SOLUTIONS_<N>.md`**: Human-readable markdown for N-letter variants
- **`repeats_<N>.json`**: Machine-readable JSON list of repeated solutions for N-letter variants

Currently tracking:

- **5-letter variant**: `played_5.json`, `SOLUTIONS_5.md` and `repeats_5.json` (standard NYT Wordle)

This architecture allows seamless addition of future variants (e.g., `played_6.json` for 6-letter games) without breaking existing integrations or requiring schema migrations.

## Data Formats

### JSON Format: [`played_5.json`](./played_5.json)

Structured JSON schema optimized for programmatic access and API integration:

**Schema:**

```typescript
{
  info: string;           // Dataset description
  last_update: string;    // ISO 8601 date (YYYY-MM-DD)
  played_count: number;   // Total games recorded
  played: {               // Game number → solution mapping
    [gameNumber: string]: string;
  };
}
```

**Example:**

```json
{
    "info": "Played NYT Wordle solutions",
    "last_update": "2025-11-22",
    "played_count": 1618,
    "played": {
        "1617": "THICK",
        "1616": "VOWEL",
        "1615": "GRAVE"
    }
}
```

**Design Rationale:**

- Game numbers stored as strings to maintain lexicographic ordering in JSON
- Flat key-value structure for O(1) lookup performance
- Metadata fields enable validation and cache invalidation strategies

### Markdown Format: [`SOLUTIONS_5.md`](./SOLUTIONS_5.md)

Human-readable format for documentation, archival, and non-programmatic use cases. Features:

- **Reverse chronological ordering**: Most recent solutions first for quick reference
- **Metadata header**: Last update timestamp and total game count
- **Auto-generated**: Derived from canonical JSON source via CI/CD pipeline
- **Variant-specific**: Filename suffix indicates word length (e.g., `_5` for 5-letter)

The markdown files are automatically synchronized with their JSON counterparts during the automated merge workflow, ensuring data consistency across formats.

### Repeats Format: [`repeats_5.json`](./repeats_5.json)

Every game whose solution had already been used, generated from `played_5.json` by [`scripts/build_repeats.py`](./scripts/build_repeats.py):

**Schema:**

```typescript
{
  info: string;                  // Dataset description
  last_update: string;           // Copied from played_5.json (YYYY-MM-DD)
  repeat_count: number;          // Total repeats listed
  repeats: {                     // Newest first
    game: number;                // Game that repeated a solution
    date: string;                // Puzzle date of that game (YYYY-MM-DD)
    word: string;                // The repeated solution
    previous_game: number;       // Most recent earlier game with the same solution
    days_since_previous: number; // Days between the two games
    occurrence: number;          // 2 for the first repeat, 3 for a third appearance, ...
  }[];
}
```

**Example:**

```json
{
    "info": "Repeated NYT Wordle solutions",
    "last_update": "2026-12-22",
    "repeat_count": 34,
    "repeats": [
        {
            "game": 2012,
            "date": "2026-12-22",
            "word": "DOZEN",
            "previous_game": 129,
            "days_since_previous": 1883,
            "occurrence": 2
        }
    ]
}
```

**Usage:**

- `python3 scripts/build_repeats.py` rebuilds the whole file; do not edit it by hand
- `python3 scripts/build_repeats.py --check` compares `repeats` and `repeat_count` with `played_5.json`, ignoring `last_update`. The game number check runs it: a mismatch fails on `master` and is only a warning on other branches

## CI/CD Pipeline & Anti-Spoiler Mechanism

The repository implements a time-delayed merge strategy to balance data freshness with spoiler prevention:

### Workflow Architecture

```text
┌─────────────────┐
│  Solution Push  │ Push to branch: game-<N>_<timestamp>
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│   Auto-PR Job   │ Triggered by: push to game-* branches
│  (.github/      │ Actions:
│   workflows/    │  1. Checkout branch
│   auto-pr.yaml) │  2. Generate SOLUTIONS_<N>.md from played_<N>.json
│                 │  3. Generate repeats_<N>.json from played_<N>.json
│                 │     (on failure: warn and carry on without it)
└────────┬────────┘  4. Commit the generated files
         │           5. Create PR with 'auto-merge-delayed' label
         │
         ▼
┌─────────────────┐
│ Cloudflare cron │ Worker in worker/, cron: 2 11 * * * (11:02 UTC daily)
│                 │ Dispatches auto-merge.yaml
└────────┬────────┘
         │
         ▼
┌─────────────────┐
│ Auto-Merge Job  │ Triggered by: workflow_dispatch (Worker or by hand)
│  (.github/      │ Logic:
│   workflows/    │  1. Query open PRs with 'auto-merge-delayed' label
│   auto-merge.   │  2. Filter game-* branches
│   yaml)         │  3. Work out the puzzle date from the game number
└────────┬────────┘  4. If the puzzle day has ended everywhere: merge PR
         │           5. Request the release workflow
         │
         ▼
┌─────────────────┐
│  Master Branch  │ Contains: played_5.json + SOLUTIONS_5.md + repeats_5.json
│   + Release     │ Tagged: <game_number>
└─────────────────┘
```

### Key Technical Details

**Branch Naming Convention:**

- Pattern: `game-<game_number>_<identifier>`
- Example: `game-1649_20251224`
- Regex: `^game-(\d+)_`

**Merge Time:**

- **Puzzle date**: game #0 was the puzzle for 19 June 2021, so game N is for 19 June 2021 + N days
- **Merge time**: 11:00 UTC the day after the puzzle date, which is midnight in UTC−11 (American Samoa, Niue), the last inhabited time zone; it has no daylight saving
- **Trigger**: GitHub starts scheduled workflows hours late, so a Cloudflare Worker cron dispatches `auto-merge.yaml` at 11:02 UTC instead of a GitHub schedule. Because the workflow checks the date itself, a day the Worker fails loses nothing: the next day's run merges both PRs. A game PR still open after 11:02 UTC means the Worker needs attention; run the workflow by hand to merge sooner

**Worker setup** (in `worker/`):

1. Create a fine-grained GitHub token limited to this repository with **Actions: read and write**
2. `npm install`, then `npx wrangler secret put GITHUB_TOKEN` and paste the token
3. `npm run deploy`

**Merge Strategy:**

- Method: `merge` (creates merge commit, preserves branch history)
- Target: `master` branch
- Atomic: JSON, markdown and repeats files merged simultaneously

**Release Automation:**

- Tag name: Game number (e.g., `1649`)
- Target: Merge commit SHA
- Idempotent: 422 errors (duplicate releases) are logged and ignored

### Spoiler Prevention

Merging only after the puzzle day has ended in every inhabited time zone keeps solutions off the `master` branch while anyone can still be playing that puzzle. Solutions exist in feature branches immediately but are not indexed or easily discoverable until merge.

## License

This repository is licensed under Creative Commons' **CC0 1.0 Universal License**.
