// Deliberately written as consumer code. No compiler intrinsics.
#[feature("byte-span")]
use core::byte_array::ToByteSpanTrait;

#[inline(never)]
pub fn checksum(input: @ByteArray) -> u64 {
    let mut sum = 0_u64;
    for byte in input.span() {
        sum += byte.into();
    };
    sum
}
#[test]
fn sum_0() { let b: ByteArray = ""; assert!(checksum(@b)==0); }
#[test]
fn sum_1() { let b: ByteArray = "A"; assert!(checksum(@b)==65); }
#[test]
fn sum_2() { let b: ByteArray = "AB"; assert!(checksum(@b)==131); }
#[test]
fn sum_3() { let b: ByteArray = "ABC"; assert!(checksum(@b)==198); }
#[test]
fn sum_4() { let b: ByteArray = "ABCD"; assert!(checksum(@b)==266); }
#[test]
fn sum_8() { let b: ByteArray = "ABCDEFGH"; assert!(checksum(@b)==548); }
#[test]
fn sum_15() { let b: ByteArray = "ABCDEFGHIJKLMNO"; assert!(checksum(@b)==1080); }
#[test]
fn sum_16() { let b: ByteArray = "ABCDEFGHIJKLMNOP"; assert!(checksum(@b)==1160); }
#[test]
fn sum_17() { let b: ByteArray = "ABCDEFGHIJKLMNOPQ"; assert!(checksum(@b)==1241); }
#[test]
fn sum_30() { let b: ByteArray = "ABCDEFGHIJKLMNOPQRSTUVWXYZABCD"; assert!(checksum(@b)==2281); }
#[test]
fn sum_31() { let b: ByteArray = "ABCDEFGHIJKLMNOPQRSTUVWXYZABCDE"; assert!(checksum(@b)==2350); }
#[test]
fn sum_32() { let b: ByteArray = "ABCDEFGHIJKLMNOPQRSTUVWXYZABCDEF"; assert!(checksum(@b)==2420); }
#[test]
fn sum_35() { let b: ByteArray = "ABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHI"; assert!(checksum(@b)==2636); }
#[test]
fn sum_62() { let b: ByteArray = "ABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJ"; assert!(checksum(@b)==4725); }
#[test]
fn sum_63() { let b: ByteArray = "ABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJK"; assert!(checksum(@b)==4800); }
#[test]
fn sum_96() { let b: ByteArray = "ABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQR"; assert!(checksum(@b)==7368); }
#[test]
fn sum_310() { let b: ByteArray = "ABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWXYZABCDEFGHIJKLMNOPQRSTUVWX"; assert!(checksum(@b)==24001); }
