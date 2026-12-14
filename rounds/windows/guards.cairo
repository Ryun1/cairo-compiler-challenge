#[inline(never)]
fn frame(data: Span<felt252>) -> Option<(felt252, felt252, felt252, felt252)> {
    Some(
        (
            *data.get(0)?.unbox(),
            *data.get(1)?.unbox(),
            *data.get(2)?.unbox(),
            *data.get(3)?.unbox(),
        ),
    )
}

#[test]
fn hidden_words() {
    let data = array![19, 87, 1, 2, -1, 4, 55];
    for width in 0_u32..4 {
        let short = data.span().slice(2, width);
        assert!(frame(short).is_none());
    }
    assert!(frame(data.span().slice(2, 4)) == Some((1, 2, -1, 4)));
    assert!(frame(data.span().slice(2, 5)) == Some((1, 2, -1, 4)));
}

#[test]
fn appended_words() {
    let mut data = array![8, 7, 6];
    let short = data.span();
    data.append(5);
    assert!(frame(short).is_none());
    assert!(frame(data.span()) == Some((8, 7, 6, 5)));
}

#[inline(never)]
fn separate(a: Span<u32>, b: Span<u32>) -> (u32, u32, u32, u32) {
    (*a.at(0), *a.at(1), *b.at(2), *a.at(3))
}

#[test]
fn two_sources() {
    let a = array![11, 12, 13, 14];
    let b = array![21, 22, 23, 24];
    assert!(separate(a.span(), b.span()) == (11, 12, 23, 14));
}

#[inline(never)]
fn repeated(a: Span<u32>) -> (u32, u32, u32, u32) {
    (*a.at(0), *a.at(1), *a.at(1), *a.at(0))
}

#[test]
fn short_repeated() {
    assert!(repeated(array![11, 12].span()) == (11, 12, 12, 11));
}

#[inline(never)]
fn gap(a: Span<u32>) -> (u32, u32, u32, u32) {
    (*a.at(0), *a.at(1), *a.at(3), *a.at(4))
}

#[test]
fn discontinuous() {
    assert!(gap(array![11, 12, 13, 14, 15].span()) == (11, 12, 14, 15));
}

#[inline(never)]
fn fail(a: Span<u32>) -> (u32, u32, u32) {
    let first = *a.at(0);
    let second = *a.get(1).expect('missing second').unbox();
    let third = *a.at(2);
    (first, second, third)
}

#[test]
#[should_panic(expected: ('missing second',))]
fn second_error() {
    let _ = fail(array![10].span());
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn third_error() {
    let _ = fail(array![10, 20].span());
}

#[inline(never)]
fn observed(x: u32) -> u32 {
    assert(x != 0, 'bad first');
    x
}

#[inline(never)]
fn checked(a: Span<u32>) -> (u32, u32, u32) {
    (observed(*a.at(0)), *a.at(1), *a.at(2))
}

#[test]
#[should_panic(expected: ('bad first',))]
fn first_error() {
    let _ = checked(array![0].span());
}

#[inline(never)]
fn consume(ref data: Span<u32>) -> Option<(u32, u32, u32)> {
    Some((*data.pop_front()?, *data.pop_front()?, *data.pop_front()?))
}

#[test]
fn partial_consumption() {
    let mut input = array![22, 33].span();
    assert!(consume(ref input).is_none());
    assert!(input.is_empty());
    let mut input = array![11, 22, 33, 44].span();
    assert!(consume(ref input) == Some((11, 22, 33)));
    assert!(input == array![44].span());
}

#[inline(never)]
fn nested(input: Span<Array<u32>>) -> (@Array<u32>, @Array<u32>, @Array<u32>) {
    (input.at(0), input.at(1), input.at(2))
}

#[test]
fn immutable_nested() {
    let mut data = array![array![1], array![2, 3], array![4, 5, 6]];
    let (a, b, c) = nested(data.span());
    data.append(array![7]);
    assert!(a == @array![1] && b == @array![2, 3] && c == @array![4, 5, 6]);
}

#[inline(never)]
fn words(input: Span<u256>) -> Option<(u256, u256, u256, u256)> {
    Some(
        (
            *input.get(0)?.unbox(),
            *input.get(1)?.unbox(),
            *input.get(2)?.unbox(),
            *input.get(3)?.unbox(),
        ),
    )
}

#[test]
fn two_cells() {
    let v = u256 { low: 1, high: 1 };
    let w = u256 { low: 2, high: 3 };
    let x = u256 { low: 4, high: 5 };
    let y = u256 { low: 6, high: 7 };
    let data = array![100, v, w, x, y, 200];
    for n in 0_u32..4 {
        assert!(words(data.span().slice(1, n)).is_none());
    }
    assert!(words(data.span().slice(1, 4)) == Some((v, w, x, y)));
}

#[inline(never)]
fn tuple(input: Span<(felt252, u64)>) -> ((felt252, u64), (felt252, u64), (felt252, u64)) {
    (*input.at(0), *input.at(1), *input.at(2))
}

#[test]
fn three_pairs() {
    let data = array![(-1, 1), (7, 2), (9, 5), (8, 10)];
    assert!(tuple(data.span()) == ((-1, 1), (7, 2), (9, 5)));
}
