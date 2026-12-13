pub fn decimal(value: u64) -> ByteArray {
    format!("{}", value)
}

pub fn hexadecimal(value: u64) -> ByteArray {
    format!("{:x}", value)
}
