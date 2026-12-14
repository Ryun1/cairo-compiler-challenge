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

pub fn pushed(input: Span<u32>) -> Span<u32> {
    let mut tmp = array![];
    for x in input {
        tmp.append(*x);
    }
    tmp.span()
}
