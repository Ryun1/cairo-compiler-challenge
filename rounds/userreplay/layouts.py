"""Resolve public ABI types and validate every observed scalar, array and optional tag."""

import re
from dataclasses import dataclass

P = 2**251 + 17 * 2**192 + 1
BUILTINS = {
    "RangeCheck",
    "RangeCheck96",
    "GasBuiltin",
    "Bitwise",
    "Pedersen",
    "Poseidon",
    "SegmentArena",
    "EcOp",
    "AddMod",
    "MulMod",
}


def ensure(test, message):
    if not test:
        raise ValueError(message)


def bounds(name):
    if name == "felt252":
        return 0, P - 1
    if name == "bool":
        return 0, 1
    if not re.fullmatch("[iu](8|16|32|64|128)", name):
        raise ValueError("unsupported type " + name)
    width = 1 << int(name[1:])
    low = -width // 2 if name[0] == "i" else 0
    return low, low + width - 1


def field(x):
    ensure(type(x) is int and 0 <= x < P, "noncanonical field element")
    return x


def take(cells):
    try:
        return next(cells)
    except StopIteration as exc:
        raise ValueError("incomplete value") from exc


@dataclass(frozen=True)
class Layout:
    name: str
    fields: tuple = ()

    def shape(self):
        if self.name == "array":
            return "a"
        if self.name == "option":
            return "v" + self.fields[0].shape()
        if self.name.startswith("struct:"):
            return "".join(f.shape() for f in self.fields)
        return "v"

    def write(self, x):
        if self.name == "option":
            item = self.fields[0]
            if x is None:
                return [1] + [0] * len(item.shape())
            return [0] + item.write(x)
        if self.name == "array":
            ensure(isinstance(x, list), "array expected")
            return [[word for item in x for word in self.fields[0].write(item)]]
        if self.name.startswith("struct:"):
            ensure(
                isinstance(x, list) and len(x) == len(self.fields),
                "wrong struct fields",
            )
            return [
                word
                for f, row in zip(self.fields, x, strict=True)
                for word in f.write(row)
            ]
        lo, hi = bounds(self.name)
        ensure(type(x) is int and lo <= x <= hi, "outside " + self.name)
        return [x % P]

    def read(self, cells):
        if self.name == "option":
            tag = field(take(cells))
            ensure(tag <= 1, "option tag")
            item = self.fields[0]
            if tag == 0:
                return item.read(cells)
            for _ in item.shape():
                ensure(field(take(cells)) == 0, "invalid None padding")
            return None
        if self.name == "array":
            words = take(cells)
            width = len(self.fields[0].shape())
            ensure(
                isinstance(words, list) and len(words) % width == 0,
                "invalid array layout",
            )
            fields = iter(words)
            return [self.fields[0].read(fields) for _ in range(len(words) // width)]
        if self.name.startswith("struct:"):
            return [f.read(cells) for f in self.fields]
        lo, hi = bounds(self.name)
        n = field(take(cells))
        n = n - P if lo < 0 and n >= P + lo else n
        ensure(lo <= n <= hi, "invalid " + self.name + " result")
        return n


@dataclass(frozen=True)
class Interface:
    ordinal: int
    inputs: tuple
    result: Layout
    metered: bool
    tagged: bool

    def request(self, values, budget):
        ensure(type(budget) is int and 0 < budget < 2**63, "invalid gas budget")
        ensure(
            isinstance(values, list) and len(values) == len(self.inputs),
            "argument count",
        )
        args = [str(self.ordinal), str(budget), self.result.shape()]
        for ty, value in zip(self.inputs, values, strict=True):
            for encoded in ty.write(value):
                if isinstance(encoded, list):
                    args.append("[" + ",".join(map(str, encoded)) + "]")
                else:
                    args.append(str(encoded))
        return " ".join(args)

    def decode(self, words):
        cells = iter(words)
        out = self.result.read(cells)
        marker = object()
        ensure(next(cells, marker) is marker, "unused return data")
        return out


def ids(s):
    return tuple(re.findall(r"\[(\d+)\]", s))


class Module:
    def __init__(self, raw):
        self.types = dict(
            re.findall(
                r"^type \[(\d+)\] = (.+?) \[storable: .*\];$",
                raw["sierra"],
                re.MULTILINE,
            )
        )
        self.names = re.findall(r"^([^\n]+)@F(\d+)\(", raw["named"], re.MULTILINE)
        self.decls = re.findall(
            r"^\[(\d+)\]@F(\d+)\((.*?)\) -> \((.*?)\);$", raw["sierra"], re.MULTILINE
        )
        self.entries = (
            [entry[0] for entry in raw["entries"]]
            if "entries" in raw
            else raw["function_ids"]
        )
        ensure(
            len(self.names) == len(self.decls) == len(self.entries),
            "incomplete entry table",
        )

    def expand(self, ident, depth=0):
        ensure(depth < 32, "recursive type")
        text = self.types[ident]
        fields = tuple(self.expand(k, depth + 1) for k in ids(text))
        if text.startswith("Snapshot<"):
            (inner,) = fields
            return inner
        if text.startswith("Struct<ut@core::array::Span::<"):
            (inner,) = fields
            ensure(inner.name == "array", "invalid span")
            return inner
        if text.startswith("Struct<ut@"):
            label = text.split(", [", 1)[0].removeprefix("Struct<ut@")
            return Layout("struct:" + label, fields)
        if text.startswith("Array<"):
            (elem,) = fields
            ensure(
                elem.shape() and "a" not in elem.shape(), "unsupported array element"
            )
            return Layout("array", fields)
        if text.startswith("Enum<ut@core::option::Option::<"):
            payload, unit = fields
            ensure(payload.name != "option", "ambiguous nested Option")
            ensure(
                not unit.shape() and "a" not in payload.shape(), "unsupported Option"
            )
            return Layout("option", (payload,))
        if text.startswith("Enum<ut@core::bool,"):
            ensure(
                len(fields) == 2 and all(not f.shape() for f in fields), "bool layout"
            )
            return Layout("bool")
        bounds(text)
        return Layout(text)

    def function(self, qualified):
        [ordinal] = [int(n) for label, n in self.names if label == qualified]
        fn, pos, args, results = self.decls[ordinal]
        ensure(int(fn) == self.entries[ordinal], "entry identifier mismatch")
        ensure(
            self.names[ordinal] == (qualified, pos) and int(pos) == ordinal,
            "name mismatch",
        )
        params = tuple(re.findall(r"\[\d+\]: \[(\d+)\]", args))
        ensure(len(params) * 2 == len(ids(args)), "unsupported argument syntax")
        builtins = tuple(x for x in params if self.types[x] in BUILTINS)
        ensure(params[: len(builtins)] == builtins, "builtin order")
        inputs = tuple(self.expand(x) for x in params[len(builtins) :])
        returns = ids(results)
        ensure(returns[:-1] == builtins, "builtin layout")
        result = returns[-1]
        tagged = self.types[result].startswith("Enum<ut@core::panics::PanicResult::<")
        if tagged:
            result, panic = ids(self.types[result])
            error, span = ids(self.types[panic])
            ensure(
                self.types[error] == "Struct<ut@core::panics::Panic>"
                and self.expand(span) == Layout("array", (Layout("felt252"),)),
                "unknown panic ABI",
            )
            ensure(
                self.types[result].startswith("Struct<ut@Tuple, "), "success wrapper"
            )
            (result,) = ids(self.types[result])
        shape = self.expand(result)
        ensure(shape.shape(), "empty return value")
        return Interface(
            ordinal,
            inputs,
            shape,
            any(self.types[x] == "GasBuiltin" for x in builtins),
            tagged,
        )
