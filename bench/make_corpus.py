"""Writes fake agent history with planted keys and decoys, one per file, so any scanner can be
scored by which files it flags. Every key is random. Usage: make_corpus.py OUT_DIR [FILE_MB]
With `layouts` in place of FILE_MB it writes small files covering 20 ways a key can be stored."""
import base64, json, pathlib, random, shutil, string, subprocess, sys

rnd = random.Random(20261227)
out = pathlib.Path(sys.argv[1])
layouts = sys.argv[2:] == ["layouts"]
size = 0 if layouts else int(float(sys.argv[2] if len(sys.argv) > 2 else 1) * 1_000_000)
AN = string.ascii_letters + string.digits
TOK = AN + "_-"
HEX = "0123456789abcdef"
B32 = string.ascii_uppercase + "234567"
pick = lambda chars, n: "".join(rnd.choice(chars) for _ in range(n))

KEYS = {
    "github": lambda: "ghp_" + pick(AN, 36),
    "aws": lambda: "AKIA" + pick(B32, 16),
    "anthropic": lambda: "sk-ant-" + "api03-" + pick(AN, 93) + "AA",
    "openai": lambda: "sk-proj-" + pick(AN, 74) + "T3BlbkFJ" + pick(AN, 74),
    "stripe": lambda: "sk_" + "live_" + pick(AN, 24),
    "slack": lambda: "xoxb-" + pick("123456789", 12) + "-" + pick("123456789", 12) + "-" + pick(AN, 24),
    "google": lambda: "AIza" + "Sy" + pick(AN, 33),
    "gitlab": lambda: "glpat-" + pick(AN, 20),
    "npm": lambda: "npm_" + pick(AN, 36),
    "huggingface": lambda: "hf_" + pick(string.ascii_letters, 34),
}
# How a key ends up in a transcript. The text is JSON-encoded afterwards, once or twice.
CONTEXTS = {
    "assignment": (lambda k: f"export API_TOKEN={k}\nnext", 1),
    "sentence": (lambda k: f"here is the key {k} please use it", 1),
    "own line": (lambda k: f"cat key.txt\n{k}\ndone", 1),
    "own line, nested": (lambda k: f"cat key.txt\n{k}\ndone", 2),
    "coloured output": (lambda k: f"token: \x1b[32m{k}\x1b[0m", 1),
}
line = lambda s: json.dumps({"content": s}) + "\n"
LAYOUTS = {
    "env file": lambda k: line(f"A=1\nTOKEN={k}\nB=2"),
    "env file, quoted": lambda k: line(f'TOKEN="{k}"\n'),
    "yaml": lambda k: line(f"token: {k}\n"),
    "after a tab": lambda k: line(f"name\t{k}\tx"),
    "own line, Windows": lambda k: line(f"a\r\n{k}\r\nb"),
    "numbered line": lambda k: line(f"     3\t{k}\n"),
    "markdown code": lambda k: line(f"use `{k}` now"),
    "bearer header": lambda k: line(f'curl -H "Authorization: Bearer {k}" x'),
    "url query": lambda k: line(f"https://x.io/a?key={k}&b=1"),
    "url-encoded newline": lambda k: line(f"q=a%0A{k}%0Ab"),
    "diff line": lambda k: line(f"@@\n+{k}\n-old"),
    "json three deep": lambda k: line(json.dumps({"a": json.dumps({"b": f"x\n{k}\ny"})})),
    "unicode-escaped quote": lambda k: f'{{"content": "\\u0022{k}\\u0022"}}\n',
    "html entity": lambda k: line(f"&quot;{k}&quot;"),
    "bold colour": lambda k: line(f"\x1b[1;31m{k}\x1b[0m"),
    "end of text": lambda k: line(f"x\n{k}"),
    "plain text file": lambda k: f"x\n{k}\ny\n",
    "comma list": lambda k: line(f"a,{k},b"),
    "python repr": lambda k: line(repr({"k": f"a\n{k}\n"})),
    "base64": lambda k: line(base64.b64encode(f"TOKEN={k}\n".encode()).decode()),
}
DECOYS = [
    lambda: "AKIA" + "IOSFODNN7EXAMPLE", lambda: "ghp_" + "x" * 36, lambda: "sk-ant-" + "api03-...",
    lambda: pick(HEX, 40), lambda: pick(HEX, 64), lambda: "sk_" + "test_" + pick(AN, 24), lambda: "ghp_" + pick(AN, 8) + "...",
    lambda: "-".join(pick(HEX, n) for n in (8, 4, 4, 4, 12)), lambda: "postgres://app:password@localhost:5432/app",
    lambda: "AKIA" + "*" * 12 + pick(B32, 4),
]
WORDS = "the file return const error build test value async function import from server client type string number run check list update user path line code change with this that when then".split()

def entry(text, depth=1):
    if depth == 2:
        text = json.dumps({"stdout": text, "stderr": ""})
    return json.dumps({"type": "user", "uuid": pick(HEX, 32), "message": {"role": "user", "content": text}}) + "\n"

FILLER = [entry(" ".join(rnd.choices(WORDS, k=rnd.randint(20, 400)))) for _ in range(3000)]

def write(name, line):
    rows, n = [], 0
    while n < size:
        rows.append(rnd.choice(FILLER)); n += len(rows[-1])
    if line: rows.insert(rnd.randrange(len(rows)), line)
    (out / name).write_text("".join(rows))

if out.exists(): sys.exit(f"{out} already exists")
out.mkdir(parents=True)
truth = {}
if layouts:
    for n, (ctx, wrap) in enumerate(LAYOUTS.items()):
        for kind, make in KEYS.items():
            for c in range(3):
                name = f"l{n:02}-{kind}-{c}.jsonl"
                (out / name).write_text(wrap(make()))
                truth[name] = {"kind": kind, "context": ctx}
    out.with_suffix(".truth.json").write_text(json.dumps(truth, indent=1))
    print(f"{len(truth)} files")
    sys.exit()
i = 0
for kind, make in KEYS.items():
    for ctx, (wrap, depth) in CONTEXTS.items():
        for _ in range(6):
            name = f"s{i:04}.jsonl"; i += 1
            write(name, entry(wrap(make()), depth))
            truth[name] = {"kind": kind, "context": ctx}
for d in range(100):
    name = f"d{d:04}.jsonl"
    write(name, entry(f"value: {DECOYS[d % len(DECOYS)]()} end"))
    truth[name] = {"kind": "decoy", "context": "decoy"}
# A fifth of the real keys go into .zst files, the format Codex uses for old sessions.
for n, name in enumerate(sorted(truth)):
    if truth[name]["kind"] != "decoy" and n % 5 == 0:
        subprocess.run(["zstd", "-q", "--rm", str(out / name)], check=True)
        truth[name + ".zst"] = {**truth.pop(name), "zst": True}
out.with_suffix(".truth.json").write_text(json.dumps(truth, indent=1))
print(f"{len(truth)} files, {sum(f.stat().st_size for f in out.iterdir()) / 1e6:.0f} MB on disk")
