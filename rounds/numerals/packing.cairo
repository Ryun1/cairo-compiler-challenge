#[feature("byte-span")]
use core::byte_array::ToByteSpanTrait;

pub fn pack() -> ByteArray {
    let message: ByteArray = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@";
    format!("{:?}", message.span())
}
