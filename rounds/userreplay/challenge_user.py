"""Check that plausible transcript and input defects are refused at the intended layer."""

from copy import deepcopy

from compare_user import HERE, batch, digest, load, verify
from inputs_user import suite
from layouts import Module
from vectors_user import vectors


def main():
    images = suite().read()
    jobs = vectors()
    receipts = load(HERE / "observations.json.gz")
    rows = list(verify(images, jobs, receipts))
    if len(rows) != len(jobs):
        raise AssertionError("bad baseline")
    tests = 0

    def reject(reason, trial):
        nonlocal tests
        try:
            list(trial)
        except ValueError as error:
            if not str(error).startswith(reason):
                raise
            tests += 1
            return
        raise AssertionError(f"accepted {reason}")

    def damage(reason, module, index, word, replacement, arms="B", rehash=True):
        # Recompute checksums first, exercising the decoder and comparison
        # separately from any failure due to stale checksums.
        r = deepcopy(receipts)
        for arm in arms:
            sample = r["runs"][arm]
            lines = sample[module].splitlines()
            fields = lines[index].split()
            if fields[word] == replacement:
                raise AssertionError("no-op mutation")
            fields[word] = replacement
            lines[index] = " ".join(fields)
            sample[module] = "\n".join(lines) + "\n"
        if rehash:
            r["samples"] = [[k, digest(r["runs"][k])] for k in "ABBA"]
        reject(reason, verify(images, jobs, r))

    damage("transcript drift", "invoice", 4, -2, "[2]", rehash=False)
    damage("differential mismatch", "invoice", 4, -2, "[2]")
    damage("differential mismatch", "invoice", 0, -1, "108256335193461")
    damage("oracle mismatch", "division", 5, -1, "10952", arms="AB")
    damage("invalid None padding", "consumer", 1, -1, "1")
    damage("option tag", "consumer", 1, -3, "2")
    damage("invalid i64 result", "invoice", 6, -1, f"[{2**63},0]")
    damage("invalid array layout", "consumer", 221, -1, "[0]")
    damage("misrouted call", "invoice", 6, 1, "0")
    damage("gas outside budget", "invoice", 6, 4, "1000000001")
    damage("duplicate token", "division", 0, 5, "[range_check=2,range_check=1]")
    damage("noncanonical field element", "invoice", 0, -1, "-1")

    wrong = deepcopy(images)
    wrong["programs"]["A"]["invoice"]["sierra"] += "\n"
    reject("corpus binding", verify(wrong, jobs, receipts))
    reject("corpus binding", verify(images, jobs[::-1], receipts))
    broken = deepcopy(receipts)
    broken["runner"]["base"]["commit"] = "0" * 40
    reject("VM source binding", verify(images, jobs, broken))
    reject("invalid case id", batch(images, jobs + [jobs[0]]))
    invalid = deepcopy(jobs)
    invalid[0]["args"][0][-1] = 1 << 128
    reject("outside u128", batch(images, invalid))
    nested = Module(
        {
            "sierra": """type [0] = u8 [storable: true];
type [1] = Struct<ut@Tuple> [storable: true];
type [2] = Enum<ut@core::option::Option::<u8>, [0], [1]> [storable: true];
type [3] = Enum<ut@core::option::Option::<Option<u8>>, [2], [1]> [storable: true];""",
            "named": "",
            "function_ids": [],
        }
    )
    reject("ambiguous nested Option", (nested.expand(i) for i in ["3"]))
    print(f"{len(rows)} original calls accepted and {tests} mutations refused")


if __name__ == "__main__":
    main()
