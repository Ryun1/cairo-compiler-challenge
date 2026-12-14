#[derive(Drop)]
struct Field {
    x: u32,
}

impl FieldClone of Clone<Field> {
    fn clone(self: @Field) -> Field {
        assert(*self.x != 99, 'observed clone');
        Field { x: *self.x + 1 }
    }
}

#[inline(never)]
fn custom(input: Span<Field>) -> Span<Field> {
    let mut tmp = array![];
    tmp.append_span(input);
    tmp.span()
}

#[inline(never)]
fn reordered(mut input: Span<felt252>) -> Span<felt252> {
    let mut dst = array![];
    while let Some(x) = input.pop_back() {
        dst.append(*x);
    }
    dst.span()
}

#[inline(never)]
fn prefix(input: Span<u32>) -> Span<u32> {
    let mut data = array![0];
    data.append_span(input);
    data.span()
}

#[inline(never)]
fn escape(input: Span<u32>) -> Array<u32> {
    input.into()
}

#[inline(never)]
fn append_after(input: Span<u32>, tail: u32) -> (Span<u32>, Span<u32>) {
    let mut data: Array<u32> = input.into();
    let old = data.span();
    data.append(tail);
    (old, data.span())
}

#[inline(never)]
fn changed(input: Span<u32>) -> Span<u32> {
    let mut data = array![];
    for x in input {
        data.append(*x + 1);
    }
    data.span()
}

#[inline(never)]
fn observed(input: Span<u32>, ref n: u32) -> Span<u32> {
    let mut data = array![];
    for x in input {
        n += 1;
        data.append(*x);
    }
    data.span()
}

#[inline(never)]
fn both(input: Span<u32>) -> (Span<u32>, Span<u32>) {
    let a: Array<u32> = input.into();
    let b: Array<u32> = a.span().into();
    (a.span(), b.span())
}

#[test]
fn order() {
    let values = array![2, 7, 8, 9];
    assert!(reordered(values.span()) == array![9, 8, 7, 2].span());
}

#[test]
fn nonempty() {
    assert!(prefix(array![1, 2].span()) == array![0, 1, 2].span());
}

#[test]
fn multiple() {
    let mut source = array![7, 8, 9];
    let mut input = source.span();
    let _ = input.pop_front();
    let (a, b) = both(input);
    source.append(99);
    assert!(a == array![8, 9].span());
    assert!(b == a);
}

#[test]
fn escaping() {
    let mut source = array![7, 8, 9];
    let input = source.span().slice(0, 2);
    let mut out = escape(input);
    source.append(77);
    out.append(42);
    assert!(source == array![7, 8, 9, 77]);
    assert!(out == array![7, 8, 42]);
    assert!(append_after(input, 43) == (input, array![7, 8, 43].span()));
}

#[test]
fn effects() {
    let mut count = 0;
    let input = array![7, 9, 3].span();
    assert!(observed(input, ref count) == input);
    assert!(count == 3);
    assert!(changed(input) == array![8, 10, 4].span());
}

#[test]
fn custom_clone() {
    let output = custom(array![Field { x: 2 }].span());
    assert!(*output.at(0).x == 3);
}

#[test]
#[should_panic(expected: ('observed clone',))]
fn custom_panic() {
    let _ = custom(array![Field { x: 3 }, Field { x: 99 }].span());
}

#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn changed_overflow() {
    let _ = changed(array![0xffffffff].span());
}
