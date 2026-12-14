#[inline(never)]
fn foo(x: @u32) {
    *x + 1;
    if true {
        *x + 2;
    }
}

#[test]
fn zero() {
    foo(@0);
}

#[test]
fn ordinary() {
    foo(@100);
}

#[test]
fn high() {
    foo(@4294967293);
}

#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn second() {
    foo(@4294967294);
}

#[test]
#[should_panic(expected: ('u32_add Overflow',))]
fn first() {
    foo(@4294967295);
}
