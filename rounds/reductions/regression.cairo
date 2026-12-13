#[inline(never)]
fn sum(items:Span<u32>, mut total:u64)->u64{
    for item in items { total+=(*item).into(); };
    total
}
#[test]
#[should_panic(expected: ('u64_add Overflow',))]
fn early(){sum(array![1,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31].span(),0xfffffffffffffffe);}
#[test]
fn risky(){assert!(sum(array![1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25,26,27,28,29,30,31,32].span(),0xffffffffffffff00-273)==0xffffffffffffffff);}
