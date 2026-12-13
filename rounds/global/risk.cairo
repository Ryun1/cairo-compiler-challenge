use core::num::traits::CheckedAdd;
pub fn risk(flag: bool, a: u8, b: u64) -> Option<u64> {
    let x: u64 = if flag { a.into() } else { b };
    x.checked_add(513)
}
