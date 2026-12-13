<p align="center">
  <img src="assets/banner.svg" alt="GH-4NDR0REPO — Zero-Dependency GitHub CLI Extension (3LG-UI-001)" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/4ndr0666/gh-4ndr0repo/actions/workflows/ci.yml"><img src="https://github.com/4ndr0666/gh-4ndr0repo/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="https://github.com/4ndr0666/gh-4ndr0repo/actions/workflows/codeql.yml"><img src="https://github.com/4ndr0666/gh-4ndr0repo/actions/workflows/codeql.yml/badge.svg" alt="CodeQL" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/github/license/4ndr0666/gh-4ndr0repo?color=15FFFF&labelColor=0D1419" alt="License: MIT" /></a>
  <a href="https://github.com/4ndr0666/gh-4ndr0repo/releases"><img src="https://img.shields.io/github/v/release/4ndr0666/gh-4ndr0repo?color=15FFFF&labelColor=0D1419" alt="Release" /></a>
</p>

<p align="center">
  <code>3LG-UI-001</code> · <code>Zero-Dep Python 3</code> · <code>GitHub CLI Extension</code> · <code>4ndr0neering-suckless</code>
</p>

Single-file, zero-dependency `gh` CLI extension that scaffolds repository hygiene files, hardens GitHub repository settings/security/branch rulesets via the REST API, and audits live repo health in one command—no more clicking through 15 GitHub Settings tabs for every new repo.

## Requirements

- [GitHub CLI (`gh`)](https://cli.github.com/) authenticated (`gh auth status`)
- `git`
- `python3` (`>=3.9`, standard library only — zero `pip` packages, zero `jq`)

## Installation

### From GitHub

```sh
gh extension install 4ndr0666/gh-4ndr0repo
```

### Local Install (from a local clone)

```sh
git clone https://github.com/4ndr0666/gh-4ndr0repo.git
cd gh-4ndr0repo
gh extension install .
```

Verify installation:

```sh
gh 4ndr0repo --version
```

## Quick Start

```sh
# 1. Scaffold + harden a repository in one shot
gh 4ndr0repo init 4ndr0666/my-repo \
  --desc "Short crisp description" \
  --homepage "https://github.com/4ndr0666/my-repo#quick-start" \
  --topics "archlinux,suckless,cli"

# 2. Preview API payloads without mutating GitHub
gh 4ndr0repo harden 4ndr0666/my-repo --dry-run

# 3. Audit live GitHub state (license SPDX, checks, CodeQL, rulesets, community %)
gh 4ndr0repo audit 4ndr0666/my-repo
```

## Commands

| Command | Purpose |
| --- | --- |
| `gh 4ndr0repo scaffold [owner/repo]` | Writes standard repo files locally (skips existing files unless `--force`). |
| `gh 4ndr0repo harden [owner/repo]` | Applies GitHub settings, topics, security flags, and branch ruleset via `gh api`. |
| `gh 4ndr0repo audit [owner/repo]` | Prints live license SPDX, metadata, secret scanning, rulesets, HEAD checks, CodeQL alerts, community %, and latest release. |
| `gh 4ndr0repo init [owner/repo]` | Runs `scaffold` followed by `harden`. |

If `owner/repo` is omitted, `gh-4ndr0repo` auto-detects it from `git remote get-url origin` (or `gh repo view`).

### Flags

| Flag | Applies to | Description |
| --- | --- | --- |
| `--dir PATH` | `scaffold`, `init` | Target local directory (default: `.`). |
| `--lang auto\|js\|py\|rust\|sh` | `scaffold`, `harden`, `init` | Stack profile for CI, Dependabot, and CodeQL matrix (default: `auto`). |
| `--force` | `scaffold`, `init` | Overwrite existing scaffolded files. |
| `--desc TEXT` | `harden`, `init` | Repository About description. |
| `--homepage URL` | `harden`, `init` | Repository homepage URL. |
| `--topics a,b,c` | `harden`, `init` | Comma-separated repository topics. |
| `--checks "CI,CodeQL (actions)"` | `harden`, `init` | Comma-separated required status check contexts (auto-derived from `--lang` if omitted). |
| `--ruleset-name NAME` | `harden`, `init` | Branch ruleset name for idempotent upsert (default: `main-protection`). |
| `--no-signed-commits` | `harden`, `init` | Omit the `required_signatures` rule from the branch ruleset. |
| `--dry-run` | `scaffold`, `harden`, `init` | Print planned writes or REST API payloads without modifying disk or GitHub. |

## What `scaffold` Generates (11 Files)

- `LICENSE` — Pure standard MIT license (guarantees GitHub detects `MIT` instead of `NOASSERTION`).
- `THIRD_PARTY_LICENSES.md` — Separate attribution file for vendored upstream assets.
- `SECURITY.md` — Security policy pointing to GitHub Private Vulnerability Reporting.
- `CONTRIBUTING.md` — Minimal contributor workflow and verification checklist.
- `.github/ISSUE_TEMPLATE/bug_report.yml` — Structured YAML bug report form.
- `.github/pull_request_template.md` — 3-item PR verification checklist.
- `.github/dependabot.yml` — Grouped weekly `github-actions` updates + stack ecosystem (`npm`, `pip`, or `cargo`).
- `.github/codeql/codeql-config.yml` — Scopes CodeQL to first-party source (`paths-ignore: [dist, vendor, kernel, build, target]`).
- `.github/workflows/codeql.yml` — Runs `actions` + detected language with `queries: security-extended` (no false-positive Note lint spam).
- `.github/workflows/ci.yml` — Stack-aware CI verification workflow.
- `.github/workflows/release.yml` — Triggered on `v*.*.*` tags; archives release tarball, writes `SHA256SUMS.txt`, and publishes a GitHub Release.

## What `harden` Configures via GitHub API

1. **Repository Settings (`PATCH /repos/{owner}/{repo}`):** Sets description/homepage, enables Issues, disables Wiki/Projects, enables squash/rebase merge (disables merge commits), enables auto-delete branch on merge, and enables Secret Scanning + Push Protection.
2. **Topics (`PUT /repos/{owner}/{repo}/topics`):** Applies the comma-separated `--topics` list.
3. **Security & Analysis:** Enables Dependabot alerts, Dependabot security updates, and Private Vulnerability Reporting.
4. **Branch Ruleset (`POST`/`PUT /repos/{owner}/{repo}/rulesets`):** Idempotently creates or updates `main-protection` targeting `~DEFAULT_BRANCH` with:
   - Restrict deletions & block force pushes
   - Require linear history
   - Require signed commits (unless `--no-signed-commits`)
   - Require status checks to pass (`strict_required_status_checks_policy: true`)
   - Repository Admin bypass (`actor_id: 5`, `bypass_mode: always`) so repo owners are never locked out.

### Token Scopes

If `gh api` reports a missing scope on rulesets or security endpoints, refresh once:

```sh
gh auth refresh -h github.com -s repo,admin:repo_hook
```

## License

MIT License — see [`LICENSE`](LICENSE).
