"""The declarations Mathlib names for well-known theorems: one display name on each line.

Mathlib keeps two lists, `docs/100.yaml` for Freek Wiedijk's hundred theorems
and `docs/1000.yaml` for a longer one. Each entry may name the declaration that
proves it (`decl: NAME`, or a `decls:` list). This prints those names, in the
files' order and once each, for `quoderat mirror claims --names-from`.

    python3 tools/mathlib_lists.py MATHLIB/docs/100.yaml MATHLIB/docs/1000.yaml > names.txt

Take the files from the Mathlib revision the publication was built from: names
move between revisions (D16). The files are read as text, with no YAML loader.
"""

import re
import sys


def declarations(path: str) -> list:
    names, in_entry, in_decls = [], False, False
    for raw in open(path, encoding="utf-8"):
        line = raw.rstrip("\n")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if re.match(r"^(Q?\d+):\s*$", line):               # 100.yaml numbers its entries, 1000.yaml uses Wikidata ids
            in_entry, in_decls = True, False
        elif not in_entry:
            continue
        elif m := re.match(r"^\s+decl\s*:\s*(\S+)\s*$", line):
            names.append(m.group(1))
            in_decls = False
        elif re.match(r"^\s+decls\s*:\s*$", line):
            in_decls = True
        elif (m := re.match(r"^\s+-\s+(\S+)\s*$", line)) and in_decls:
            names.append(m.group(1))
        elif re.match(r"^\s+\w+\s*:", line):
            in_decls = False
    return names


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    seen = {}
    for path in sys.argv[1:]:
        for name in declarations(path):
            seen.setdefault(name)
    print("\n".join(seen))


if __name__ == "__main__":
    main()
