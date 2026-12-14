# Avoid global revalidation on the first user edit

Before measurement. The default bulkrefresh candidate improves the
warm median but makes the first real edit much more expensive and
retains more memory. Test the hypothesis that publishing every new
file at medium durability forces the first write to invalidate the
stable portion of the graph. Use the existing registered core library
root as a hint only. Put fresh user buffers at low durability, keep
membership tracking separate and leave explicit caller durability
alone. All files including corelib must remain editable. No source
identity, content, order, diagnostics, caller-visible completion,
disk fallback or closure behavior may change.

Compare 077c9d25b and 08172dc4a with this change plus the upstream
parent on the same aligned workload. Require the balanced experiment
and diagnostic comparisons of bulkrefresh. Prioritize the first edit,
complete sessions and peak memory. Preserve any repeated-edit losses.
The result may be retained separately even if these gates pass.
