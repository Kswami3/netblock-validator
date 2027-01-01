# Review a correction when the baseline fails validation

A previous list may contain a rule that should never have been accepted. A
corrected candidate can pass on its own while comparison still fails. Use only
invented `.test` names in this example; no network access is needed.

## Reproduce the blocked comparison

Start from the root of a trusted checkout with Python 3.11 or later in a
dedicated POSIX shell. Run the commands individually: several nonzero exit
codes are expected. Use a temporary directory so no existing files are
overwritten. If your shell provides only `python3`, use it in place of
`python` in the commands below.

```sh
checkout=$PWD
work=$(mktemp -d) || exit 1
cd "$work" || exit 1
export PYTHONPATH="$checkout"
printf '%s\n' a.example.test b.example.test login.example.test > before.txt
printf '%s\n' a.example.test b.example.test > fixed.txt
```

The protected domain `login.example.test` is mistakenly listed as a block in
`before.txt`. The candidate `fixed.txt` removes it.

```sh
python -m netblock_validator fixed.txt --baseline before.txt --protect login.example.test --max-removed 0 --strict
python -m netblock_validator before.txt --protect login.example.test --strict
python -m netblock_validator fixed.txt --protect login.example.test --strict
```

| Command | Exit | Why |
| --- | ---: | --- |
| Compare with `before.txt` | 1 | The original baseline contains a protected-domain error; comparison is skipped. |
| Check `before.txt` alone | 1 | The protected domain is blocked. |
| Check `fixed.txt` alone | 0 | The corrected candidate has no findings. No comparison was performed. |

The successful standalone validation does **not** test the removal limit.
Keep the normal CI checks and strict removal limit in place.

## Compare against a reviewed reference

A maintainer should inspect the original diff and independently confirm that
removing the protected entry is the intended correction. In a real review,
obtain `before.txt` from the trusted base revision, not from the pull request.
Follow the repository's approval process before preparing a temporary reviewed
reference. Preserve the original baseline for the review, then remove only the
confirmed invalid entry from a copy:

```sh
sed '/^login\.example\.test$/d' before.txt > reviewed.txt
# The differences below should show only the confirmed bad entry (diff exits 1).
diff -u before.txt reviewed.txt
python -m netblock_validator fixed.txt --baseline reviewed.txt --protect login.example.test --max-removed 0 --strict
```

Exit 0: both inputs validate, with zero distinct blocks removed from the
reviewed reference. Do not build the reference from the proposed candidate:
that would let the proposed change decide which removals are allowed.

## Check that the removal limit still works

Replace `b.example.test` with `c.example.test` in a separate candidate, keeping
the same list size:

```sh
printf '%s\n' a.example.test c.example.test > replacement.txt
python -m netblock_validator replacement.txt --baseline reviewed.txt --protect login.example.test --max-removed 0 --strict
```

Exit 1 with `removed-limit`: two distinct blocks remain, so the net drop is
zero, but one of the two reviewed blocks was removed (50%). This demonstrates
that the reference correction did not disable the removal check.

Keep the trusted original, reviewed reference and candidate diff available to
the maintainer until the review is complete. Never relax the configured
threshold, replace the baseline with the candidate, or publish a reference
change without approval merely to obtain a passing check. When finished with
these disposable example files, return to the checkout and remove the temporary
directory:

```sh
cd "$checkout"
rm -r "$work"
unset PYTHONPATH
```
