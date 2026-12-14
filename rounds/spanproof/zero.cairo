pub fn zero() -> usize {
    array![(), ()].span().slice(1,1).len()
}
