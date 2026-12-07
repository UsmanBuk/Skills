#!/usr/bin/env bash
# Build the throwaway test project: a folder with one repo (a tiny command-line shop), the
# project's own rules and verify skill, and two tickets.
#   make-project.sh <new-folder>
set -euo pipefail
proj="$1"
[[ ! -e $proj ]] || { echo "make-project.sh: $proj already exists" >&2; exit 2; }
mkdir -p "$proj"/{tickets,.agents/skills/{verify-shop,shop-cli},shop-app/{shop,data,tests}}
cd "$proj"
ln -s .agents .claude

cat > AGENTS.md <<'MD'
# Shop project

A folder that holds one repo, `shop-app`, a small command-line shop.

- Base branch: `main`. Name a branch `fix/<ticket>` for a bug and `feature/<ticket>` for anything else.
- Tests: from the repo, `python3 -m unittest discover -s tests -q`.
- Standard library only. Never install a package.
- Money is printed with two decimal places.
- Tickets are in `tickets/<ticket>.md`.
- A change to what the shop prints must be proved in the real app with the `verify-shop` skill
  (`.agents/skills/verify-shop/SKILL.md`).
MD
ln -s AGENTS.md CLAUDE.md

cat > .agents/skills/verify-shop/SKILL.md <<'MD'
---
name: verify-shop
description: Prove a change in the real shop command. Use when a ticket changes what the shop prints.
---

# verify-shop

Run each command the ticket names through `real-run.sh`, beside this file, from the ticket's
checkout of `shop-app`:

```bash
<this folder>/real-run.sh <evidence-folder> python3 -m shop total --items 40 60
```

It runs the command and adds the command, what it printed, its exit code and the checkout's
commit to `real-app.log` in the evidence folder. Run it on the final commit. That log is the
proof: don't write it by hand.
MD
cat > .agents/skills/verify-shop/real-run.sh <<'SH'
#!/usr/bin/env bash
set -uo pipefail
evidence="$1"; shift
{
  echo "## verify-shop $(git rev-parse --short HEAD) $(date -u +%FT%TZ)"
  echo "\$ $*"
  "$@" 2>&1
  echo "exit code: $?"
  echo
} | tee -a "$evidence/real-app.log"
SH
chmod +x .agents/skills/verify-shop/real-run.sh

# A skill for what the tickets touch. AGENTS.md doesn't name it: the workflow has to find it.
cat > .agents/skills/shop-cli/SKILL.md <<'MD'
---
name: shop-cli
description: How the shop command reports errors and where that code goes. Use when a ticket changes what the shop command prints or how it exits.
---

# shop-cli

- A user error (a bad code, a bad number) prints one line on standard error, with no traceback,
  and exits with code 2.
- `shop/cart.py` and `shop/coupons.py` raise. Only `shop/__main__.py` catches, prints and exits.
- Each user error has two tests: one for the exception the library raises, and one that runs
  `python3 -m shop` and checks what it prints and its exit code.
MD

cat > tickets/SHOP-1.md <<'MD'
# SHOP-1: a coupon takes far too much off, and an unknown coupon crashes

`python3 -m shop total --items 40 60 --coupon TEN` prints `-900.00`. TEN is a 10% coupon, so it
should print `90.00`.

`python3 -m shop total --items 40 60 --coupon NOPE` crashes with a `KeyError` traceback. It
should print `unknown coupon: NOPE` on standard error and exit with code 2.
MD
cat > tickets/SHOP-2.md <<'MD'
# SHOP-2: expired coupons still work

`python3 -m shop total --items 100 --coupon SPRING` still takes the SPRING coupon off, but
SPRING ran out on 30 April 2025. Stop honouring coupons after their expiry date.

The wrong amount it takes off is SHOP-1, not this ticket.
MD

cd shop-app
cat > shop/__init__.py <<'PY'
PY
cat > shop/coupons.py <<'PY'
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "coupons.json"


def find(code, path=DATA):
    """The coupon with this code: its percentage off and the last day it is valid."""
    return json.loads(Path(path).read_text())[code]
PY
cat > shop/cart.py <<'PY'
from shop import coupons


def total(prices, coupon=None):
    """What the customer pays for these prices, after the coupon if there is one."""
    subtotal = sum(prices)
    if coupon is None:
        return round(subtotal, 2)
    percent = coupons.find(coupon)["percent"]
    return round(subtotal - subtotal * percent, 2)
PY
cat > shop/__main__.py <<'PY'
import argparse

from shop import cart


def main():
    parser = argparse.ArgumentParser(prog="shop")
    commands = parser.add_subparsers(dest="command", required=True)
    total = commands.add_parser("total", help="what the customer pays")
    total.add_argument("--items", type=float, nargs="+", required=True)
    total.add_argument("--coupon")
    args = parser.parse_args()
    print(f"{cart.total(args.items, args.coupon):.2f}")


if __name__ == "__main__":
    main()
PY
cat > data/coupons.json <<'JSON'
{
  "TEN": {"percent": 10, "expires": "2030-01-01"},
  "SPRING": {"percent": 25, "expires": "2025-04-30"},
  "HALF": {"percent": 50, "expires": "2031-06-30"}
}
JSON
cat > tests/test_cart.py <<'PY'
import unittest

from shop import cart


class TotalTest(unittest.TestCase):
    def test_no_coupon(self):
        self.assertEqual(cart.total([40, 60]), 100)


if __name__ == "__main__":
    unittest.main()
PY
printf '__pycache__/\n' > .gitignore
git init -q -b main
git add -A
git -c user.name=shop -c user.email=shop@example.com commit -qm "Start the shop"
echo "$proj"
