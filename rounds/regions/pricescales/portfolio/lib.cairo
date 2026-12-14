#[derive(Copy, Drop, Serde)]
pub struct Position {
    quantity: u128,
    price_wad: u128,
    index_ray: u128,
    haircut_wad: u64,
}

#[starknet::interface]
pub trait IPortfolio<T> {
    fn deposit(ref self: T, amount: u256);
    fn book(ref self: T, positions: Span<Position>) -> u256;
    fn available(self: @T) -> u256;
}

#[starknet::contract]
mod portfolio {
    use core::num::traits::WideMul;
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Position;

    #[storage]
    struct Storage {
        balance: u256,
    }

    #[abi(embed_v0)]
    impl Portfolio of super::IPortfolio<ContractState> {
        fn deposit(ref self: ContractState, amount: u256) {
            self.balance.write(self.balance.read() + amount);
        }

        fn book(ref self: ContractState, positions: Span<Position>) -> u256 {
            let mut balance = self.balance.read();
            for position in positions {
                let Position { quantity, price_wad, index_ray, haircut_wad } = *position;
                let gross: u128 = (quantity.wide_mul(price_wad) / 1000000000000000000)
                    .try_into().expect('gross');
                let adjusted: u128 = (gross.wide_mul(index_ray) / 1000000000000000000000000000)
                    .try_into().expect('adjusted');
                let reserve: u128 = (adjusted.wide_mul(haircut_wad.into()) / 1000000000000000000)
                    .try_into().expect('reserve');
                balance = balance + (adjusted - reserve).into();
            }
            self.balance.write(balance);
            balance
        }

        fn available(self: @ContractState) -> u256 { self.balance.read() }
    }
}

#[cfg(test)]
mod tests {
    use super::{Position, IPortfolioDispatcherTrait, IPortfolioLibraryDispatcher, portfolio};

    fn run(
        count: u32, seed: u128, price_wad: u128, index_ray: u128, haircut_wad: u64, expected: u256,
    ) {
        let contract = IPortfolioLibraryDispatcher { class_hash: portfolio::TEST_CLASS_HASH };
        contract.deposit(u256 { low: 0, high: 5 });
        let mut positions = array![];
        for i in 0..count {
            let quantity = seed + i.into();
            positions.append(Position { quantity, price_wad, index_ray, haircut_wad });
        }
        assert!(contract.book(positions.span()) == expected);
        assert!(contract.available() == expected);
    }

    #[test]
    fn empty() {
        run(0, 0, 0, 0, 0, u256 { low: 0, high: 5 });
    }

    #[test]
    fn one() {
        run(1, 1000000000000000000, 1500000000000000000, 1000000000000000000000000000, 20000000000000000, u256 { low: 1470000000000000000, high: 5 });
    }

    #[test]
    fn tiny() {
        run(64, 1, 333333333333333333, 1000000000000000000000000002, 1, u256 { low: 651, high: 5 });
    }

    #[test]
    fn regular() {
        run(64, 1000000000000000000000, 101000000000000000001, 1200000000000000000000000000, 50000000000000000, u256 { low: 7368960000000000000305087, high: 5 });
    }

    #[test]
    fn large() {
        run(256, 1000000000000000000000000000, 93000000000000000003, 1125000000000000000000000000, 100000000000000000, u256 { low: 24105600000000000000777603073478, high: 5 });
    }

    #[test]
    fn high_limb() {
        run(64, 340282366920938463463374607431768211391, 1000000000000000000, 1000000000000000000000000000, 250000000000000000, u256 { low: 340282366920938463463374607431768209872, high: 52 });
    }

    #[test]
    fn reserves() {
        run(64, 664613997892457936451903530140172288, 3000000000000000000, 2000000000000000000000000000, 1000000000000000000, u256 { low: 0, high: 5 });
    }
}
