# Changelog

All notable changes to the AI-Native Team Scanner will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed
- **PyGithub 2.5.0 or later is required**, up from 2.1.1 (#110). The v4 preview reads the branch rules GitHub's rulesets set through PyGithub's `requester`, which first appeared in 2.5.0
- **The v4 conversation record's Comprehension layers count only people's understanding** (#78, decisions 34 and 40). Each layer asks `director_or_approver_understands` (yes or no) and `people_who_understand` (none, one or more than one), in place of `understood_by` and `more_than_one_person`. With `--record`, the report now shows the recorded layers in the Comprehension section. Records are now written as `format_version = 3`. Formats 1 and 2 still read as they were written: the report shows who was recorded as understanding each layer, and says that agents and written artifacts don't count
- **The v4 conversation record holds a level outcome for each dimension, not one for the team** (#74, decisions 36 and 40). `[level.delegation]` and `[level.engineering]` each have `reported`, `outcome`, `changed_to` and `explanation`; a changed level needs the new level and an explanation, or the scan stops and names the field. With `--record`, the report now shows each dimension's recorded level, and Comprehension's, which earlier versions checked but never showed. This was `format_version = 2`. Records in format 1 still read as they were written: their one outcome for the whole team is shown, and isn't applied to either dimension
- **The v4 preview reports the whole repository as one team** (#88, decision 38), instead of treating each combination of owners in CODEOWNERS as a team, and says it may include several teams' work. CODEOWNERS still drives the ownership findings and signal 8's areas, now listed under who looks after them. The team is named "Whole repository", so a conversation record written under an earlier name, such as "Whole repository (no owners named)", matches only once its `team` line is changed to `team = "Whole repository"`
- **The v4 preview's opening lines say where the teams came from** (#90, decision 38): a roster, GitHub team membership or the whole repository. The note under the At a glance table now says only how to read that row

### Added
- **The v4 preview recognizes pull requests an agent app opened for a person** (#107, decision 43): GitHub records which app opened a PR on its list of issues and pull requests, which the scan now reads at one extra call per page of closed items updated in the window. A PR that a listed agent app opened is declared AI involvement, and its author still counts as a person. Five agent apps are built in, by their GitHub slug: `copilot-swe-agent`, `chatgpt-codex-connector`, `cursor`, `claude` and `devin-ai-integration`; `agent_apps` in the configuration adds more. Any other app, such as a stacked-PR tool, doesn't count. "Who was counted" lists the agent apps, and says how many PRs people authored couldn't be checked, when the list can't be read or doesn't hold them. More PRs can now be agent-involved, so signal 2 and AI Delegation & Governance can read differently on a rescan, which shows the change like any other
- **v4 signal 1 counts pull requests an agent app opened for a person** (#107, decision 43), together with PRs from agent accounts, toward its minimum of 5 and its share, only where someone else could approve them: with a roster, someone else is listed on the author's team; without one, someone other than the author approved a merged PR in the window, and GitHub marks them as an owner, member or collaborator. Otherwise they don't count, and a person working alone with agents stays unknown, not low; the report says why. The report gives agent-account and app PRs as separate counts, says which basis it used, and says how many PRs couldn't be checked for an agent app, which never makes the signal unknown by itself. These PRs leave the observation about agent work people opened. Conversation records keep their format; signal 1's met and total now include these PRs, so a team's signal 1 can read lower or gain a reading on a rescan
- **v4 signal 5c, changes arrive through pull requests** (#111, decision 42): the share of updates to the default branch in the window that arrived through a merged pull request, read from GitHub's record of changes to the branch with read access. Each update counts once, a merged PR or a push, however many commits it holds; a merge queue's merge, or a push of a merged PR's merge commit, counts as through a PR. 95% or more is Sharing; below that is Practicing, never Exploring. Direct pushes are listed by their last commit, never by who pushed, with a note that a pushed change may still have been reviewed elsewhere; agent accounts' pushes count, even when GitHub marks the account as a bot. Pushes by bots and other machine accounts are listed under their own heading and not counted. Rewrites of the branch's history count neither way and get a neutral question. A record that can't be read, starts after the window began, or is empty though PRs were merged is unknown, with no figures. It's the repository's reading, shared by every team in it. Conversation records gain a `signal-5c` finding with its status, level, met and total, with no format change; records written before still read as they were. The opening line now also names the branch's settings and its record of changes among what Aints looked at
- **v4 signal 5b, checks required before merging** (#110, decision 41): whether GitHub's settings require an automated check to pass before a change is merged into the default branch, read from its rulesets (organization and enterprise ones included) and branch protection with read access. Required is Sharing; not required is Practicing, never Exploring. The report names the checks, says Aints can't tell what each one tests, and says when branch protection exempts administrators; for rulesets it says Aints can't see whether anyone is allowed to merge without them. Settings that can't be read, a list cut short, or a rule this version can't yet read as a check make it unknown, never not required. It's the repository's setting, shared by every team in it, and with more than one team its line under Where to start says so. Conversation records gain a `signal-5b` finding with its status and level, with no format change; records written before still read as they were
- **v4 signal 1, human review of agent work** (#109): the share of merged PRs from agent accounts that a person approved before the merge (Practicing 50%, Sharing 90%). Approvals by agents, bots and deleted accounts don't count, and neither does one the approver withdrew by asking for changes later. The report says how many approved PRs changed after their last approval, and lists them; they still count. With fewer than 5 PRs from agent accounts, or reviews that can't be read, the signal is unknown, not low, and asks "When an agent writes a change, what happens before it's merged?" Approvals by someone other than the author on agent work people opened under their own accounts are reported and never counted. Conversation records gain a `signal-1` finding with no format change; records written before still read as they were
- **The v4 report shows the coach's answers to unknowns** (#101). With `--record`, a yes or no to `meets_sharing` is shown beside its finding as what the team said, even when the outcome is blank, and the line says when the scan can now assess what it couldn't. Records in every format are read the same way. Answers don't change levels
- **The v4 preview attributes each merged PR to a roster's team** (#87, decisions 38 and 39): through its author or, for a PR from an agent account, a human co-author, then an assignee, then the last person to approve it. PRs that reach no team are listed under "Not on the roster", with the logins to add and the agent PRs where no person could be found. Teams with no merged PRs are named in one line. Without a roster, the whole repository is still reported as one team
- **The v4 configuration can hold a team roster** (#86, decision 38): `[[teams]]`, each with a name and its members' GitHub logins, and `[primary_teams]` for anyone on two or more teams. The scan checks it and stops, writing nothing, if it has a mistake ([what it checks](METHODOLOGY.md#the-team-roster)). A configuration without a roster works as before
- **v4 provisional levels** (#29). Within a dimension the lowest signal sets the level; the team's level is the lower of AI Delegation & Governance and Engineering Practices. Unknown signals count neither way. AI Delegation & Governance is unknown below 5 agent-involved PRs, or when neither signal 1 nor 2 can be seen, and the level then rests on Engineering Practices. Every level is shown as provisional and never as confirmed. While any counting signal isn't built, the level is capped at Practicing, and a level above Exploring is marked as an upper limit. Each team shows "assessed on N of 10 counting signals" and names the ones not yet checked
- **v4 signal 6, changes arrive with tests**: the share of code-changing PRs that also add or change tests (Practicing 50%, Sharing 75%). Docs-only, config-only and test-only PRs aren't counted. Test files are found by built-in gitignore-style patterns plus `test_patterns` from the configuration, and the report lists every pattern it used
- **v4 preview command** (`python -m scanner.v4 owner/repo`), alongside v3, which is unchanged (#28). For one repository it fetches the PRs merged in the last 90 days, separates people from agents and other bots (GitHub's bot flag, `[bot]` names, configured `agent_accounts` and `machine_accounts`, and a short built-in list of known agent accounts), groups PRs by CODEOWNERS, and reports "not enough data" below 10 merged PRs and AI Delegation & Governance as "unknown, not low" below 5 agent-involved PRs. Malformed CODEOWNERS lines are reported. Findings are written as observation, hypothesis, what would prove it wrong, and question; the report separates what the scan can't see from what this version doesn't check yet, and says "No level yet"
- All v4 thresholds live in `src/scanner/v4/thresholds.py`, each with its hypothesis text from SIGNALS.md
- `aints.toml`: this repository's v4 configuration, listing its agent account
- v4 reads the GitHub token only from the environment (`GITHUB_TOKEN`, then `GH_TOKEN`), never from `.env`

## [3.2.0] - 2026-03-30

### Added
- **Git Trees API optimization** — `_walk_repository_via_git_trees()` replaces recursive `get_contents()` in `TeamScorer`. Single `repo.get_git_tree(sha, recursive=True)` call returns entire flat file tree. Reduces per-repo API calls for file detection by ~80-90%. Prerequisite for batch scanning at org scale
- **Batch Scanning Mode** — `--batch repos.txt` CLI flag scans multiple repos in a single run. One `owner/repo` per line; blank lines and `#` comments ignored; inline comments stripped. Progress to stderr. `--output` required
- **`BatchScanner` class** (`src/scanner/batch.py`) — error-isolated orchestration. Each repo failure recorded; scan continues. Progress callback supported
- **`BatchScanResult` model** — `repos_attempted`, `repos_succeeded`, `repos_failed`, `failed_repos`, `scores`, `scan_timestamp`
- **Batch Markdown Report Generator** — `BatchReportGenerator` in `reporter.py`. Three-section structure: Cohort Overview (domain leaders), Where to Focus (coaches), Team Summaries (teams with concrete next steps). `--report` and `--label` flags wired into batch CLI path
- **31 new tests** — 9 in `TestGitTreesFileDetection`, 14 in `tests/test_batch.py`, 3 in `TestCLIBatchMode`, 14 in `TestBatchReportGenerator`

### Changed
- **`scoring.py`** — `_walk_repository(repo, path)` replaced by `_walk_repository_via_git_trees(repo) -> Tuple[int, int]`
- **`cli.py`** — `--batch`/`-b`, `--label` flags added; `repo` positional now optional; `BatchReportGenerator` wired into batch path
- **`models.py`** — `BatchScanResult` dataclass added; `Tuple` added to imports
- **`detectors.py`** — `AI_CONFIG_FILES` changed from `set` to ordered `list` for deterministic detection. Priority: `CLAUDE.md` > `.cursorrules` > Copilot > Aider > `AGENTS.md`
- **`.gitignore`** — resolved unresolved merge conflict; added `results/` directory

### Fixed
- `AIConfigDetector` returned different config file on repeated scans of the same repo (non-deterministic set iteration). Discovered via real-world validation against vercel/ai
- Batch Team Summaries next steps now draw from gap analyzer (concrete numbers) rather than generic fallback
- Limiting dimension prose now readable for non-technical audience in both Investment Opportunities and Team Summaries

### Validated
- 210 tests passing, 93% coverage
- Batch scan of 3 real repos (vercel/ai, cline/cline, aints): 3/3 succeeded
- Batch report reviewed end-to-end: readable by domain leader, actionable by teams

---

## [3.0.0] - 2026-03-14

### Added
- **Phase 1 Complete: Composite Scoring** — 0-100 scores on both dimensions for ranking within levels. AI formula: `(commit_rate×60) + (contributor_coverage×30) + (config_file×10)`. Engineering formula: `(test_ratio×30) + (conventional_rate×40) + (ci_cd×20) + (readme×10)`
- **Phase 1 Complete: Gap Analysis Engine** — concrete next steps with raw counts ("Need 14 more AI-assisted commits"). Handles L0→L1 and L1→L2 transitions. Identifies limiting dimension. Targets team's next overall level, not each dimension's individual next level
- **Phase 1 Complete: Report Generator** — full markdown reports, seven sections, no LLM dependency. Executive-ready language with dimension-aware descriptions
- **CLI `--report` flag** — generates markdown report alongside JSON output
- **`CLAUDE.md`** — working agreement with AI tools committed to repo and detected by scanner
- **Conventional commit enforcement** — `conventional-pre-commit` hook at `commit-msg` stage. Run `pre-commit install --hook-type commit-msg` on new clones
- **`composite_score` in JSON output** — both dimensions now include 0-100 composite score
- **Signal-aware strategic roadmap** — L0 and L1 roadmaps suppress guidance for thresholds already met
- **Validated against 4 real repos** — vercel/ai, microsoft/vscode-python, cline/cline, robpurdie/ai-native-team-scanner

### Changed
- **Breaking: `min_contributors: 2` → `min_commits: 10`** — commit volume is the right proxy for sufficient signal; human-AI pairs are legitimate team units
- **Breaking: JSON output format** — `composite_score` added to both `ai_adoption` and `engineering_practices` dimensions
- **AI config file detection** — added `CLAUDE.md` (Claude/Anthropic); reorganised by tool
- **Insufficient data message** — now reports commit count with grammatically correct singular/plural
- **Language throughout** — "test file ratio" not "test coverage"; AI config file described as "working agreement"
- **METHODOLOGY.md** — documents human-AI team model, soft vs enforced constraints, test file ratio distinction
- **GitHub Actions** — bumped to Node.js 24-compatible action versions; removed Codecov upload (coverage enforced via pytest `--cov-fail-under`)

### Fixed
- Executive summary description now reflects actual dimension mismatch, not generic level description
- Limiting dimension statement now explains consequence for becoming AI-Native
- Engineering limiting: warns about technical debt risk from AI speed without engineering discipline
- AI limiting: calls out unrealised productivity gains
- Gap analysis no longer targets L2 for an ahead-of-schedule dimension while team is still at L0
- L0 roadmap no longer suggests fixing signals already above threshold (e.g. high test ratio)
- L1 roadmap no longer suggests deepening signals already at L2 threshold
- Grammatical error: "only 1 contributors" → "only N commits"

### Validation
- 170+ tests passing, 85%+ coverage maintained
- All CI checks passing on both `main` and `dev` branches

## [2.1.0] - 2026-03-12

### Added
- **Modern Platform CI/CD Detection**: Added detection for Vercel, Netlify, Railway, Render, Google Cloud Build, AWS CodeBuild, and Buildkite
- **Behavioral CI/CD Detection**: Added GitHub API fallback detection for workflows and commit status checks when config files aren't present
- Added 12 new tests for enhanced CI/CD detection (all passing)
- Added 5 new tests for corrected AI adoption scoring (all passing)
- Created `CICD_DETECTION_STRATEGY.md` documenting the detection approach

### Fixed
- **Critical Bug**: AI Adoption Level 1 no longer incorrectly requires config file - now correctly evaluates as: config file OR 20%+ AI commits
- **Critical Bug**: AI Adoption Level 2 no longer incorrectly requires config file - now correctly evaluates as: 60%+ AI commits AND 80%+ contributors
- Fixed pre-commit bandit configuration to prevent false failures

### Changed
- CI/CD detection now checks both files/directories (not just files)
- CI/CD pattern matching now handles trailing slashes correctly

### Validation
- First validated **Level 1** repository: `vercel/ai` (AI Adoption L2, Engineering L1, Overall L1)
- Scanned multiple repos to validate maturity model: rails/rails, langgenius/dify, anthropics/anthropic-sdk-python, langchain-ai/langchain
- 103 tests passing (up from 86), 85% coverage maintained
- All CI checks passing on main branch

## [2.0.1] - 2026-03-12

### Fixed
- Fixed black formatting issues in `src/scanner/detectors.py` and `tests/test_detectors_new.py`
- Fixed flake8 line length violations (E501 errors) by splitting long regex patterns
- Added missing type annotations (`-> None`) to all 31 test methods in `test_detectors_new.py`
- Fixed AI detection pattern to match both "assistance" and "assisted" variants
- Fixed trailing whitespace in test files (W293 warning)
- Fixed CI workflow to run on `dev` branch in addition to `main`

### Added
- Enabled pre-commit hooks for automated code quality enforcement
- Created `.secrets.baseline` for detect-secrets configuration
- Added `verify-fixes.sh` script for local verification
- Added comprehensive session documentation (`FIXES_APPLIED.md`, `SESSION_SUMMARY_2026-03-12.md`)

### Changed
- Updated pre-commit bandit hook to version 1.7.9 with proper file filtering
- Pre-commit hooks now automatically fix formatting issues before commit
- CI pipeline now runs on both `main` and `dev` branches

### Internal
- All 86 tests passing with 85% coverage
- CI/CD pipeline fully green on all branches
- Pre-commit hooks prevent committing code that would fail CI
- Fixed test that was failing due to AI pattern not matching "AI assistance"

## [2.0.0] - 2026-03-11

### 🎉 Major Release - Detector Improvements

This release represents a complete overhaul of detection patterns, transforming the scanner from a tool that scored everything as Level 0 to a production-ready system with accurate detection.

### Added

#### Test File Detection
- Added Ruby Minitest detection patterns (`*_test.rb`, `test/` directory)
- Added pytest-bdd style detection for Python (`*_spec.py`)
- Added `.mjs` file support for JavaScript tests
- Added `.tsx` file support for TypeScript tests
- Added `*Tests.java` plural pattern for Java
- Added `src/test/` directory pattern for Maven/Gradle projects
- Added complete C# test detection (`*Test.cs`, `*Tests.cs`, `test/`)
- Added complete PHP test detection (`*Test.php`, `tests/`)

#### Code File Detection
- Added Scala file support (`.scala`)
- Added Clojure file support (`.clj`, `.cljs`)
- Added Dart file support (`.dart`)
- Added Vue file support (`.vue`)
- Added Svelte file support (`.svelte`)

#### AI Commit Pattern Detection
- Added verbose conventional commit detection (40+ character descriptions)
- Added multi-sentence commit detection with connectors
- Added bullet-point list detection in commits
- Added improvement language detection ("improve performance", "enhance readability")
- Added comprehensive documentation addition detection
- Added test coverage improvement detection
- Added type safety enhancement detection
- Added error handling improvement detection

### Changed

- **BREAKING**: AI detection now catches behavioral patterns, not just explicit tool mentions
- Expanded JavaScript/TypeScript test patterns to support modern frameworks
- Improved Java test detection to cover Maven/Gradle project structures

### Fixed

- **CRITICAL**: Rails test coverage detection (was 0%, now correctly detects ~54%)
- **CRITICAL**: AI commit detection accuracy (improved 2-3x across all repositories)
- Test file detection now works across 8+ languages and frameworks

### Performance

Real-world impact on test repositories:

#### rails/rails
- Test Coverage: 0.0% → 54.3% (+54.3 percentage points)
- AI Commits: 0.2% → 14.7% (73x improvement)
- Contributor AI: 0.9% → 39.5% (44x improvement)

#### langgenius/dify
- Test Coverage: 16.9% → 33.4% (2x improvement)
- AI Commits: 8.6% → 30.5% (3.5x improvement)
- Contributor AI: 17.1% → 50.9% (3x improvement)
- **Engineering Practices: Level 1 → Level 2 (AI-Native!)**

#### anthropics/anthropic-sdk-python
- AI Commits: 8.8% → 17.5% (2x improvement)
- Contributor AI: 37.5% → 50.0% (+12.5 percentage points)

### Testing

- Added 30 comprehensive new tests
- Total test coverage: 52 tests (22 original + 30 new)
- All tests passing with 100% success rate
- Strict TDD methodology followed for all changes

### Documentation

- Added comprehensive improvement summary
- Updated test documentation
- Created detailed patch documentation for each change

## [1.0.0] - 2025-XX-XX

### Added

- Initial release of AI-Native Team Scanner
- Three-level maturity model (Not Yet, Integrating, AI-Native)
- AI adoption detection via config files and commit patterns
- Engineering practices detection (tests, conventional commits, CI/CD, docs)
- Command-line interface for repository scanning
- JSON output format for results

### Features

- Detects AI tool configuration files
- Analyzes commit patterns for AI assistance markers
- Measures test coverage and code quality
- Supports multiple programming languages
- 90-day observation window analysis
- Normalizes metrics by active contributor count

---

## Migration Guide: v1.0 → v2.0

### Breaking Changes

**AI Detection Patterns**
- v1.0 only detected explicit tool mentions (Copilot, Claude, etc.)
- v2.0 detects behavioral patterns (verbose commits, documentation improvements, etc.)
- **Impact**: AI commit rates will increase 2-3x on average
- **Action Required**: Review sample of AI-detected commits to verify accuracy

### Upgrade Steps

1. Pull latest code: `git pull origin main`
2. Update dependencies: `pip install -e .`
3. Re-scan repositories to see improved detection
4. Compare v1 vs v2 results to understand detection improvements
5. Adjust thresholds if needed based on your organization's patterns

### What to Expect

- **Test coverage** will be more accurate (especially for Rails/Minitest projects)
- **AI detection rates** will increase 2-3x
- Some repos may jump maturity levels (especially engineering practices)
- No changes to output format or CLI interface

---

[2.0.1]: https://github.com/robpurdie/ai-native-team-scanner/compare/v2.0.0...v2.0.1
[2.0.0]: https://github.com/robpurdie/ai-native-team-scanner/compare/v1.0.0...v2.0.0
[1.0.0]: https://github.com/robpurdie/ai-native-team-scanner/releases/tag/v1.0.0
