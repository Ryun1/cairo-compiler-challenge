#[inline(never)]
fn dynamic(a: u32, b: u32, i: u32) -> Option<u32> {
    Some(*array![a, b].get(i)?.unbox())
}

#[test]
fn runtime_position() {
    assert!(dynamic(2, 5, 0) == Some(2));
    assert!(dynamic(2, 5, 1) == Some(5));
    assert!(dynamic(2, 5, 2) == None);
    assert!(dynamic(2, 5, 4294967295) == None);
}

#[inline(never)]
fn selected(x: u32, y: u32, flag: bool) -> Option<u32> {
    let values = if flag { array![x] } else { array![x, y] };
    Some(*values.get(1)?.unbox())
}

#[test]
fn merged_lengths() {
    assert!(selected(7, 2, false) == Some(2));
    assert!(selected(7, 2, true) == None);
}

#[inline(never)]
fn changed(x: u32, y: u32) -> (Span<u32>, Span<u32>, u32) {
    let mut values = array![x];
    let old = values.span();
    values.append(y);
    (old, values.span(), *values.at(1))
}

#[test]
fn preserve_aliases() {
    let (old, current, last) = changed(4, 71);
    assert!(old == array![4].span());
    assert!(current == array![4, 71].span());
    assert!(last == 71);
}

#[inline(never)]
fn partial(x: u32, y: u32) -> Option<(u32, Span<u32>)> {
    let mut values = array![x, y].span();
    let head = *values.pop_front()?;
    Some((head, values))
}

#[test]
fn escaping_cursor() {
    let (head, residual) = partial(10, 12).unwrap();
    assert!(head == 10);
    assert!(residual == array![12].span());
}

#[inline(never)]
fn decode(a: felt252, b: felt252, c: felt252) -> (Option<(u32, i64)>, Span<felt252>) {
    let mut wire = array![a, b, c].span();
    let result = Serde::deserialize(ref wire);
    (result, wire)
}

#[test]
fn partial_failure() {
    let (ok, tail) = decode(5, -24, 9);
    assert!(ok == Some((5, -24)));
    assert!(tail == array![9].span());
    let (bad, tail) = decode(-1, 5, 9);
    assert!(bad.is_none());
    assert!(tail == array![5, 9].span());
    let (bad, tail) = decode(9, 9223372036854775808, 3);
    assert!(bad.is_none());
    assert!(tail == array![3].span());
}

#[inline(never)]
fn custom(ref data: Span<felt252>) -> Option<felt252> {
    let top = *data.pop_back()?;
    if top == 77 { return None; }
    Some(top + *data.pop_front()?)
}

#[inline(never)]
fn invoke(a: felt252, b: felt252) -> (Option<felt252>, Span<felt252>) {
    let mut data = array![a, b].span();
    let value = custom(ref data);
    (value, data)
}

#[test]
fn custom_cursor() {
    let (ok, tail) = invoke(1, 9);
    assert!(ok == Some(10));
    assert!(tail.is_empty());
    let (bad, tail) = invoke(9, 77);
    assert!(bad == None);
    assert!(tail == array![9].span());
}

#[inline(never)]
fn panic_input(x: u32) -> u32 {
    assert(x != 0, 'input is zero');
    x
}

#[inline(never)]
fn project(x: u32, y: u32) -> u32 {
    *array![x, panic_input(y)].at(0)
}

#[test]
#[should_panic(expected: ('input is zero',))]
fn unused_effect() {
    project(1, 0);
}

#[test]
fn ordered() {
    assert!(project(3, 2) == 3);
}

#[inline(never)]
fn missing(x: u32) -> u32 {
    *array![x].at(1)
}

#[test]
#[should_panic(expected: ('Index out of bounds',))]
fn rejected() {
    missing(7);
}
