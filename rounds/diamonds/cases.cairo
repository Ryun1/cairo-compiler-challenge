// Different consumers of state that remains live through a variant match.
#[inline(never)]
fn read(ref input: Span<u32>) -> u32 {
    match input.pop_front() { Some(v) => *v, None => 17 }
}
#[inline(never)]
fn parse3(mut s: Span<u32>) -> (u32, u32, u32, usize) {
    let a = match s.pop_front() { Some(v) => *v, None => 11 };
    let b = match s.pop_front() { Some(v) => *v, None => 12 };
    let c = match s.pop_front() { Some(v) => *v, None => 13 };
    (a, b, c, s.len())
}
#[inline(never)]
fn scan(mut s: Span<u32>) -> Array<u32> {
    let mut out = array![];
    while !s.is_empty() {
        let v = match s.pop_front() { Some(v) => *v, None => 0 };
        out.append(v);
        out.append(s.len());
    };
    out
}
#[test]
fn loop_order() {
    assert!(scan(array![9,5,0,1].span()) == array![9,3,5,2,0,1,1,0]);
    assert!(scan(array![].span()).len() == 0);
}
#[test]
fn ref_consumer() {
    let mut s = array![6,7].span();
    assert!(read(ref s) == 6);
    assert!(read(ref s) == 7);
    assert!(read(ref s) == 17);
    assert!(s.is_empty());
}
#[inline(never)]
fn consume(mut a: Array<u32>) -> (u32, Array<u32>) {
    let v = match a.pop_front() { Some(v) => v, None => 25 };
    a.append(v);
    (v, a)
}
#[test]
fn owned_array() {
    let (v, a) = consume(array![10,20,30]);
    assert!(a == array![20,30,10] && v == 10);
    let (v, b) = consume(array![]);
    assert!(b == array![25] && v == 25);
}
#[inline(never)]
fn result_path(flag: bool, x: u32) -> (u32,u32) {
    let (state, r): (u32, Result<u32,u32>) =
        if flag { (x, Ok(42)) } else { (9, Err(x)) };
    let out = match r { Ok(v) => v, Err(e) => e };
    (state, out)
}
#[test]
fn both_results() {
    assert!(result_path(true, 11) == (11,42));
    assert!(result_path(false, 11) == (9,11));
}
#[derive(Drop)]
enum Choice { A: u32, B: u32, C: u32 }
#[inline(never)]
fn choose(i: u32, x: u32) -> (usize,u32) {
    let (count, choice) = match i {
        0 => (1_u32, Choice::A(x)),
        1 => (2_u32, Choice::B(42)),
        _ => (3_u32, Choice::C(x)),
    };
    let val = match choice { Choice::A(v) => v, Choice::B(v) => v, Choice::C(_) => 13 };
    (count, val)
}
#[test]
fn three_arms() {
    assert!(choose(0,77) == (1,77));
    assert!(choose(1,77) == (2,42));
    assert!(choose(2,77) == (3,13));
}
#[inline(never)]
fn early(mut s: Span<u32>) -> (usize,usize) {
    let v = match s.pop_front() { Some(_) => s.len(), None => 35 };
    (v, s.len())
}
#[test]
fn arm_reads_state() {
    assert!(early(array![4,3,2].span()) == (2,2));
    assert!(early(array![].span()) == (35,0));
}
#[inline(never)]
fn consume_required(mut s: Span<u32>) -> (u32, usize) {
    let v = match s.pop_front() { Some(v) => *v, None => panic_with_felt252('missing') };
    (v, s.len())
}
#[test]
#[should_panic(expected: ('missing',))]
fn panic_arm() { consume_required(array![].span()); }
#[test]
fn normal_arm() { assert!(consume_required(array![8,3].span()) == (8,1)); }
