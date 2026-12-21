"""The neutral base copy, design/tokens/tokens.css: make it, and check that nobody edited it.

    python3 tokens_base.py sync  <design folder> <base file>    write the copy, with its header
    python3 tokens_base.py check <design folder> [base file]    0: the copy is as it was made. 1: it was edited

The base file is base/tokens.css of the design-builder skill. The copy is that file byte for byte, below a header with the
source's SHA-256. With the base file given, the check also says when the base has changed since. Standard library only.
"""
import hashlib, pathlib, re, sys

END = b"*/\n\n"


def sync(design, base):
    raw = pathlib.Path(base).read_bytes()
    out = pathlib.Path(design) / "tokens" / "tokens.css"
    out.parent.mkdir(parents=True, exist_ok=True)
    sha = hashlib.sha256(raw).hexdigest()
    head = f"/* Copied from the design-builder skill, base/tokens.css\n   source SHA-256: {sha}\n   Never edit this copy. */\n\n"
    out.write_bytes(head.encode() + raw)
    print(f"base copied to {out} (SHA-256 {sha[:12]})")
    return 0


def check(design, base=None):
    copy = pathlib.Path(design) / "tokens" / "tokens.css"
    if not copy.is_file():
        print(f"no base copy at {copy}")
        return 1
    head, _, body = copy.read_bytes().partition(END)
    pin = re.search(rb"source SHA-256: ([0-9a-f]{64})", head)
    if not pin:
        print("the base copy has no SHA-256 in its header")
        return 1
    if hashlib.sha256(body).hexdigest() != pin[1].decode():
        print("the base copy was edited: it no longer matches the SHA-256 in its header")
        return 1
    if base and hashlib.sha256(pathlib.Path(base).read_bytes()).hexdigest() != pin[1].decode():
        print("NOTE: the base has changed since. Taking it over is its own step, with a comparison of every screen")
    print(f"base copy OK (SHA-256 {pin[1].decode()[:12]})")
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("sync", "check") or (sys.argv[1] == "sync" and len(sys.argv) != 4) or len(sys.argv) > 4:
        sys.exit(__doc__)
    sys.exit((sync if sys.argv[1] == "sync" else check)(*sys.argv[2:]))
