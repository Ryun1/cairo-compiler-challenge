pub fn copied(input: Span<felt252>) -> Span<felt252> {
    let tmp: Array<felt252> = input.into();
    tmp.span()
}

pub fn cloned(input: @Array<u256>) -> Span<u256> {
    input.clone().span()
}

pub fn duplicate(input: Span<u32>) -> Span<u32> {
    let mut tmp = array![];
    tmp.append_span(input);
    tmp.span()
}

pub fn observe(input: Span<u32>) -> Option<u32> {
    let mut tmp = array![];
    tmp.append_span(input);
    let mut span = tmp.span();
    Some(*span.pop_front()?)
}

pub fn mutable(input: Span<u32>, n: u32) -> Span<u32> {
    let mut tmp = array![];
    tmp.append_span(input);
    let before = tmp.span();
    tmp.append(n);
    if n == 0 { before } else { tmp.span() }
}

pub fn escaped(input: Span<u32>) -> Array<u32> {
    input.into()
}

pub fn pushed(input: Span<u32>) -> Span<u32> {
    let mut tmp = array![];
    for x in input {
        tmp.append(*x);
    }
    tmp.span()
}
