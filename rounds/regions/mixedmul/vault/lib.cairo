mod math;

#[starknet::interface]
pub trait IVault<T> {
    fn deposit(ref self: T, assets: u256);
    fn allocate(ref self: T, positions: Span<u256>, supply: u256, reserves: u256, up: bool) -> u256;
    fn balance(self: @T) -> u256;
}

#[starknet::contract]
mod vault {
    use super::math::{Rounding, u256_mul_div};
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};

    #[storage]
    struct Storage {
        shares: u256,
    }

    #[abi(embed_v0)]
    impl Vault of super::IVault<ContractState> {
        fn deposit(ref self: ContractState, assets: u256) {
            self.shares.write(self.shares.read() + assets);
        }

        fn allocate(
            ref self: ContractState, positions: Span<u256>, supply: u256, reserves: u256, up: bool,
        ) -> u256 {
            let rounding = if up { Rounding::Ceil } else { Rounding::Floor };
            let mut shares = self.shares.read();
            for assets in positions {
                shares += u256_mul_div(*assets, supply, reserves, rounding);
            }
            self.shares.write(shares);
            shares
        }

        fn balance(self: @ContractState) -> u256 { self.shares.read() }
    }
}

#[cfg(test)]
mod tests {
    use super::{IVaultLibraryDispatcher, IVaultDispatcherTrait, vault};

    fn run(count: u32, seed: u256, supply: u256, reserves: u256, up: bool, expected: u256) {
        let contract = IVaultLibraryDispatcher { class_hash: vault::TEST_CLASS_HASH };
        contract.deposit(7);
        let mut positions = array![];
        for i in 0..count {
            positions.append(seed + i.into());
        }
        let total = contract.allocate(positions.span(), supply, reserves, up);
        assert!(total == expected);
        assert!(contract.balance() == expected);
    }

    #[test]
    fn empty() {
        run(0, 0, 0, 0, false, 7);
    }

    #[test]
    fn single() {
        run(1, 1000000000000000000, 1000000000000000001, 900000000000000000, false, 1111111111111111119);
    }

    #[test]
    fn dust() {
        run(64, 1, 1000000000000000000, 7000000000000000000, true, 332);
    }

    #[test]
    fn ordinary() {
        run(64, 100000000000000000003, 10000000000000000000000005, 9000000000000000000000003, false, 7111111111111111113543);
    }

    #[test]
    fn batch() {
        run(256, 100000000000000000000001, 1100000000000000000000000000, 1000000000000000000000000000, false, 28160000000000000000036078);
    }

    #[test]
    fn large() {
        run(64, 113078212145816597093331040047546785012958969400039613319782796882727665664, 340282366920938463463374607431768211461, 340282366920938463463374607431768211458, true, 7237005577332262213973186563042994240893176985400211214365481739388027144167);
    }

    #[test]
    fn cross() {
        run(64, 100000000000000000000, 115792089237316195423570985008687907853269984665640564039457584007913129639933, 115792089237316195423570985008687907853269984665640564039457584007913129639932, false, 6400000000000000002023);
    }

    #[test]
    fn maximum() {
        run(1, 115792089237316195423570985008687907853269984665640564039457584007913129639928, 115792089237316195423570985008687907853269984665640564039457584007913129639935, 115792089237316195423570985008687907853269984665640564039457584007913129639935, false, 115792089237316195423570985008687907853269984665640564039457584007913129639935);
    }
}
