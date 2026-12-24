# eacheck

A tiny scorer for rule-based text filters, written after watching a dialectal Arabic filter ship rules that looked correct in review and blocked harmless words in a real feed.

## Why

Rules for Egyptian Arabic are cheap to write and hard to trust. Word boundaries do not line up with how people type. Negation flips the meaning two words away from the pattern. Quoting someone else's insult is not an insult. And one common word can flood a feed with false positives the day it ships.

None of that shows up in code review, and none of it shows up in a unit test written from the same assumptions as the rule. The only thing that tells you whether a rule earns its place is a labelled sample and a score.

## What it does

Given a rules file and a TSV of labelled text, it prints precision and recall, splits the errors into false positives, misses and wrong actions, shows examples of each, and names the rules responsible for blocking clean text.

Rules are first-match-wins regexes, one per line:

```
hide \bغبي\b
review \bكلب\b
```

The sample is `text<TAB>label`, where label is `hide`, `review` or `allow`. `review` counts as acting on the text, because a human still has to look at it.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests check the report rather than the ruleset: that the counts and the precision and recall
arithmetic match a hand-computed sample, that the rule named under "clean text blocked by" is one
that actually blocks, and that a rule file with a bad regex says which line. CI runs them on every
push and pull request.

## Use

```
python3 eacheck.py --rules rules.txt --data sample.tsv
python3 eacheck.py --rules rules.txt --data sample.tsv --show 20
```

Exit code is 0 when the sample is clean and 1 when there are any errors, so it drops into a pre-commit hook or CI step without extra glue.

## Example run

On the illustrative sample in this repo:

```
rows          11
caught        6   (correct action)
false pos.    2
missed        0
clean passed  3
precision     0.750
recall        1.000

errors by kind: false positive=2, wrong action=1

false positive:
  expected allow  got hide   مش غبي يا عم، الراجل مش فاهم الموضوع
  expected allow  got hide   أنا مش شايف إنه غبي، بالعكس

wrong action:
  expected review got hide   هو قال له "انت غبي" على سبيل المزاح

clean text blocked by: /\bغبي\b/ (2)
```

Two of those three errors come from one rule, which is the point: the output tells you which rule to fix, not just that the score is bad.

## What this is not

- Not a filter. It scores one.
- The sample here is illustrative. It was written to exercise the tool, not collected from real feeds, and should not be treated as a benchmark.
- First-match-wins regexes are a deliberate limitation. It keeps the scoring honest about what a rule set can actually do, and it makes the moment to move to a model obvious: when the false positives that remain are the ones no new pattern can fix.

## Failure modes this was written to surface

1. **Negation.** `مش غبي` contains the pattern and means the opposite.
2. **Quoted speech.** Reporting an insult is not the same act as making one.
3. **Common words.** A word like `حرام` blocks sympathy and moral objection far more often than abuse.
4. **Word boundaries.** Arabic prefixes and suffixes attach to the stem, so `\b` helps less than it does in English, and stripping them creates its own false positives.

## Licence

MIT.
