"""Separate sections of the pinned core test to identify the cause of the regression."""
from examples import bench

FILE = "corelib/src/test/fmt_test.cairo"


def source():
    lines = (bench.WORK/"selection"/FILE).read_text().replace("crate::","core::").splitlines()
    result = ["\n".join(lines[:2]+lines[41:69])]
    for name,start,end in (("short",73,76),("long",77,85),("numeric",87,91),("mixed",92,95),
                           ("enums",96,103),("structure",104,115),("tuple",116,119),
                           ("fixed_array",120,124),("others",125,129),("based",131,132),
                           ("all_in_one",73,132)):
        result.append(f"#[test]\nfn {name}() {{")
        if name == "mixed":
            result.append(lines[72])
        result.extend(lines[start-1:end])
        result.append("}")
    return "\n".join(result)+"\n"


if __name__ == "__main__":
    bench.source=source
    bench.main()
