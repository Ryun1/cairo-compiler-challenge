use core::blake::blake2s_finalize;

pub fn hash_chain(mut words: [u32; 8], rounds: u32) -> [u32; 8] {
    let iv = BoxTrait::new([
        0x6b08e647, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
    ]);
    for _ in 0..rounds {
        let [a, b, c, d, e, f, g, h] = words;
        let block = BoxTrait::new([a, b, c, d, e, f, g, h, 0, 0, 0, 0, 0, 0, 0, 0]);
        words = blake2s_finalize(iv, 32, block).unbox();
    };
    words
}

#[cfg(test)]
mod tests {
    #[test]
    fn blake_chain() {
        let digest = super::hash_chain([0; 8], 64);
        assert!(digest == [0xeec4f0e2, 0x3528b47a, 0x21e0896, 0xeb05721e, 0xf6c79abe, 0x8f031ae7, 0x451c09a3, 0xc8511fc5]);
    }
}
