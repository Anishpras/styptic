# styptic

**Your AI coding agent has been saving your API keys. Find them in seconds.**

Claude Code, Codex, Cursor and the rest write every session to disk as plain text. If a key was ever pasted into a chat, or an agent ran `cat .env`, that key is still sitting in a log file. styptic finds it.

![styptic listing four leaked keys from fake demo history](assets/term.png)

One 700 KB program, written in [Blood](https://github.com/anomalyco/blood). It only reads, and it has no network access.

## Install

```sh
curl -fsSL https://raw.githubusercontent.com/Anishpras/styptic/main/install.sh | sh
styptic
```

macOS (Apple silicon) and Linux (x86-64, arm64). You don't need Blood installed.

## Use

```sh
styptic              # scan every agent's history
styptic ~/project    # scan any file or folder
styptic --all        # list every file that holds each key
styptic --json       # for scripts
```

It exits with 0 if nothing was found, 1 if something was, and 2 if a path could not be read.

It looks at Claude Code (including `~/.claude-*` profiles), Codex, Cursor, OpenCode and Gemini / Antigravity. It knows about 40 kinds of secret: Anthropic, OpenAI, OpenRouter, AWS, GitHub, GitLab, Stripe, Slack, Google, npm, PyPI, Hugging Face, database URLs with passwords, private keys, unexpired login tokens and more. The list is in [`rules.blood`](rules.blood).

### Stop keys before they get in

This Claude Code hook blocks a prompt that contains a key. Add it to `~/.claude/settings.json`:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      { "hooks": [{ "type": "command", "command": "styptic - >&2; [ $? -eq 1 ] && exit 2 || exit 0" }] }
    ]
  }
}
```

## Why not use an existing scanner?

They are built for source code, and agent logs trip them up. Logs are JSON, so a line break is stored as the two characters `\n`:

```
"cat key.txt\nsk-ant-api03-..."
```

Most scanners only accept a key at a word boundary. Here the character before `sk-ant-` is the letter `n`, so there is no boundary and the key is skipped. styptic understands these escapes, including JSON inside JSON and terminal colours.

![Bar charts of scan time and keys found for four scanners](assets/chart.png)

| | Time | Keys in `.jsonl` | Keys in `.zst` | False alarms |
|---|---:|---:|---:|---:|
| **styptic** 0.1.0 (Blood) | **0.08 s** | **240 / 240** | **60 / 60** | **0 / 100** |
| Nosey Parker 0.24.0 (Rust) | 0.42 s | 72 / 240 | 0 / 60 | 16 / 100 |
| TruffleHog 3.101.0 (Go) | 1.27 s | 126 / 240 | 36 / 60 | 0 / 100 |
| gitleaks 8.30.1 (Go) | 5.40 s | 135 / 240 | 0 / 60 | 10 / 100 |
| gitleaks, archives on | 6.72 s | 135 / 240 | 39 / 60 | 10 / 100 |

Codex compresses old sessions to `.zst`, which is why that column exists.

**Read this table with care.** I wrote both the tool and the test. The test is made-up agent history with ten common key types, chosen because styptic supports them, and three of its five layouts put the key right after an escape. On ordinary source code the gap would be much smaller, and the other tools know hundreds more key types. For a git repository, use gitleaks or TruffleHog. Betterleaks and agentscrub are not in the table because I did not get a clean run of either.

Median of 2 to 7 runs on an Apple M4 Pro, 480 MB of text, TruffleHog with verification off. To reproduce:

```sh
python3 bench/make_corpus.py /tmp/corpus 1.2
python3 bench/run.py /tmp/corpus styptic=$(which styptic) gitleaks=$(which gitleaks)
```

## Can I trust it with my keys?

- **It can't send them anywhere.** A Blood package declares what it may touch, and the compiler refuses the rest. [`package.blood`](package.blood) lists files, environment, terminal, clock and threads. There is no network and no way to start another program. Add a network call and the build fails.
- **It never prints a full key.** You see the first and last four characters. For database URLs you see everything except the password.
- **It never changes a file.** You decide what to delete.

Blood itself is a very young, pre-alpha language and its safety checks have [known gaps](https://github.com/anomalyco/blood/blob/dev/.github/SECURITY.md). That guarantee is only as good as its compiler.

## What it misses

- Keys with no fixed prefix, such as a bare password or an AWS secret access key.
- Keys split in two by the internal layout of a SQLite file, which Cursor and OpenCode use.
- Text inside images.

Found a key? Revoke it where it was issued. Deleting the log is not enough, because the key was also sent to the model provider.

## Build from source

With Blood 0.0.25: `blood test && blood build --release styptic.main -o styptic`

## License

MIT
