# Reproduce the integrated compiler from its upstream parent

Before evaluation. Consolidate the changes between 5972a12ed and
c8dca1b63 into ordered patches at fixed development milestones.
Use exactly the compiler, tests and library trees. Preserve the
ancestor's other files, omit the fork's two early research commits
and avoid challenge dependencies. Recompute each resulting tree
in an isolated Git index with no checkout edits. Verify the exact
object IDs of source, library and tests at each milestone, and the
full projected tree. Require detection of altered patch bytes,
wrong sequence and wrong input. The compressed patches must replay
with only the upstream parent Git objects available, without access
to candidate objects, network, user changes or developer branches.
This is a reproducibility check. The intermediate milestones have
dependencies on prior patches and are not individually approved
or necessarily buildable in isolation.

The intended review sequence is the shared representation and
capability infrastructure, the effect and range guards, the
arithmetic checks and finally integration and regression fixtures.
Keep the reference available when resource consumption is an
observable part of a program. Exact gas preservation is outside
the claim. Retain the integrated measurements separately.

## Offline replay

From the challenge root use Python 3.11 or newer and Git. The local
Cairo repository must already contain the upstream revision identified
above. No candidate branch is required.

```
python3 rounds/adoption/series.py workspace/base --export /tmp/cairo-integration.patch
git -C workspace/base apply --check --whitespace=nowarn /tmp/cairo-integration.patch
```

The optional export writes only to a new file. To build in a separate
clean worktree at that parent, apply the exported diff there using
`git apply --whitespace=nowarn`. The diff includes generated fixtures
where whitespace is significant. Check `git write-tree` after staging
in that worktree against the projected tree below. Only the maintainer
needs the fork and the --generate option.

## Verification

Each of the 13 replay stages matched the recorded component and
projected tree IDs. 52 negative controls were rejected covering order,
starting tree, archive integrity and decompressed diff integrity. The
single exported patch passed a second replay and git apply --check in
the upstream checkout. The projected final tree is
`b41a906d0bd7f48d8951bccd9db59bc8af4e6ee9`. Its three component IDs
are recorded in series.json alongside the actual compiler commit.
Upstream sources and modifications retain Cairo's original licensing
and notices. No research notes, benchmarks or toolchains are needed
to apply the compiler changes.
