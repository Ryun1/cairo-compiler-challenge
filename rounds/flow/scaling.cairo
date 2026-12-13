// Appended to the pinned ERC20 application in a temporary project.
#[cfg(test)]
mod scaling {
    use super::{erc_20, IERC20Dispatcher, IERC20DispatcherTrait};
    use starknet::{ContractAddress, testing};

    fn owner() -> ContractAddress { 2.try_into().unwrap() }
    fn merchant() -> ContractAddress { 3.try_into().unwrap() }

    fn deploy() -> IERC20Dispatcher {
        testing::set_contract_address(owner());
        let (contract_address, _) = erc_20::deploy_for_test(
            erc_20::TEST_CLASS_HASH, Default::default(), 'Coin', 'CO', 18, 1000000, owner(),
        ).unwrap();
        IERC20Dispatcher { contract_address }
    }

    #[inline(never)]
    fn transfer(count: u32, expected: u256) {
        let token = deploy();
        for _ in 0..count {
            token.transfer(merchant(), 97);
        };
        assert!(token.balance_of(merchant()) == expected);
        assert!(token.balance_of(owner()) == 1000000 - expected);
        assert!(token.get_total_supply() == 1000000);
    }

    #[inline(never)]
    fn read(count: u32, expected: u256) {
        let token = deploy();
        let mut total: u256 = 0;
        for _ in 0..count {
            total += token.balance_of(owner());
        };
        assert!(total == expected);
        assert!(token.get_total_supply() == 1000000);
    }
