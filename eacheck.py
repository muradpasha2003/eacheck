#!/usr/bin/env python3
"""eacheck - measure a rule-based text filter before you ship it.

Rule-based filters for dialectal Arabic fail in ways that look fine in code
review and terrible in a real feed. This scores a ruleset against a labelled
sample and prints the cases you got wrong, which is the only way to know
whether a rule is doing work or just blocking harmless words.

Usage:
    python3 eacheck.py --rules rules.txt --data sample.tsv [--show 10]

rules.txt: one rule per line, "#" starts a comment, each line is
           <action> <regex>   where action is hide, review or allow.
           Rules are evaluated top to bottom; the first match wins.
sample.tsv: text<TAB>label  where label is hide, review or allow.

Both files are UTF-8. Text may contain tabs? No - split on the first tab only.
"""
import argparse
import re
import sys
from collections import Counter

ACTIONS = ("hide", "review", "allow")


def load_rules(path):
    rules = []
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            if len(parts) != 2 or parts[0] not in ACTIONS:
                raise SystemExit(f"{path}:{lineno}: expected '<hide|review|allow> <regex>'")
            action, pattern = parts
            try:
                rules.append((action, re.compile(pattern), pattern))
            except re.error as exc:
                raise SystemExit(f"{path}:{lineno}: bad regex: {exc}")
    return rules


def load_data(path):
    rows = []
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.rstrip("\n")
            if not line or line.startswith("#"):
                continue
            if "\t" not in line:
                raise SystemExit(f"{path}:{lineno}: expected 'text<TAB>label'")
            text, label = line.split("\t", 1)
            label = label.strip()
            if label not in ACTIONS:
                raise SystemExit(f"{path}:{lineno}: label must be one of {ACTIONS}")
            rows.append((text, label))
    return rows


def classify(rules, text, default="allow"):
    for action, rx, _ in rules:
        if rx.search(text):
            return action
    return default


def main(argv=None):
    ap = argparse.ArgumentParser(description="Score a rule-based filter against a labelled sample.")
    ap.add_argument("--rules", required=True)
    ap.add_argument("--data", required=True)
    ap.add_argument("--default", default="allow", choices=ACTIONS)
    ap.add_argument("--show", type=int, default=10, help="how many errors to print per kind")
    args = ap.parse_args(argv)

    rules = load_rules(args.rules)
    rows = load_data(args.data)
    if not rows:
        raise SystemExit("no rows in the sample")

    # A filter is a two-class decision here: does it act on the text or not.
    # "review" counts as acting, since a human still has to look at it.
    def acts(label):
        return label != "allow"

    tp = fp = tn = fn = 0
    errors = []
    for text, label in rows:
        got = classify(rules, text, args.default)
        if acts(label) and acts(got):
            tp += 1
            if got != label:
                errors.append(("wrong action", text, label, got))
        elif acts(label) and not acts(got):
            fn += 1
            errors.append(("missed", text, label, got))
        elif not acts(label) and acts(got):
            fp += 1
            errors.append(("false positive", text, label, got))
        else:
            tn += 1

    total = tp + fp + tn + fn
    precision = tp / (tp + fp) if tp + fp else float("nan")
    recall = tp / (tp + fn) if tp + fn else float("nan")
    print(f"rows          {total}")
    wrong = sum(1 for e in errors if e[0] == "wrong action")
    if wrong:
        # tp counts every row where the filter acted on abusive text, including the ones where it
        # acted with the wrong action. Calling all of them correct was not true.
        print(f"caught        {tp}   ({tp - wrong} correct action, {wrong} wrong action)")
    else:
        print(f"caught        {tp}   (correct action)")
    print(f"false pos.    {fp}")
    print(f"missed        {fn}")
    print(f"clean passed  {tn}")
    print(f"precision     {precision:.3f}" if precision == precision else "precision     n/a")
    print(f"recall        {recall:.3f}" if recall == recall else "recall        n/a")

    by_kind = Counter(kind for kind, *_ in errors)
    if by_kind:
        print("\nerrors by kind: " + ", ".join(f"{k}={v}" for k, v in sorted(by_kind.items())))
    for kind in ("false positive", "missed", "wrong action"):
        shown = [e for e in errors if e[0] == kind][: args.show]
        if not shown:
            continue
        print(f"\n{kind}:")
        for _, text, label, got in shown:
            print(f"  expected {label:<6} got {got:<6} {text}")

    # Which single rule is responsible for the most false positives is the
    # question worth answering next, so say it rather than making them grep.
    fp_rules = Counter()
    for text, label in rows:
        if label != "allow":
            continue
        for action, rx, pattern in rules:
            if action == "allow":
                continue      # an allow rule blocks nothing, so it cannot be the reason text was blocked
            if rx.search(text):
                fp_rules[pattern] += 1
                break
    if fp_rules:
        worst = fp_rules.most_common(3)
        print("\nclean text blocked by: " + ", ".join(f"/{p}/ ({n})" for p, n in worst))

    return 0 if fp == 0 and fn == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
