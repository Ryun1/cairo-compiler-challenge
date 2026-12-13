// Appended to the pinned ERC20 source in a temporary project.
#[cfg(test)]
mod payments {
    use super::{erc_20, IERC20Dispatcher, IERC20DispatcherTrait};
    use starknet::{ContractAddress, testing};

    fn owner() -> ContractAddress { 2.try_into().unwrap() }
    fn merchant() -> ContractAddress { 3.try_into().unwrap() }

    fn deploy() -> IERC20Dispatcher {
        testing::set_contract_address(owner());
        let (contract_address, _) = erc_20::deploy_for_test(
            erc_20::TEST_CLASS_HASH, Default::default(), 'Coin', 'CO', 18, 1000000, owner(),
        ).unwrap();
        let _ = testing::pop_log_raw(contract_address).unwrap();
        IERC20Dispatcher { contract_address }
    }

    #[test]
    fn transfer_and_read() {
        let token = deploy();
        token.transfer(merchant(), 123);
        assert!(token.balance_of(owner()) == 999877);
        assert!(token.balance_of(merchant()) == 123);
        let (keys, data) = testing::pop_log_raw(token.contract_address).unwrap();
        assert!(keys == array![selector!("Transfer")].span());
        assert!(data == array![2, 3, 123, 0].span());
        assert!(testing::pop_log_raw(token.contract_address).is_none());
    }

    #[test]
    fn transfer_self() {
        let token = deploy();
        token.transfer(owner(), 450);
        assert!(token.balance_of(owner()) == 1000000);
        let (_, data) = testing::pop_log_raw(token.contract_address).unwrap();
        assert!(data == array![2, 2, 450, 0].span());
    }

    #[test]
    fn transfer_and_fee() {
        let token = deploy();
        let treasury = 4.try_into().unwrap();
        for _ in 0..32_u32 {
            token.transfer(merchant(), 97);
            token.transfer(treasury, 3);
        };
        assert!(token.balance_of(owner()) == 996800);
        assert!(token.balance_of(merchant()) == 3104);
        assert!(token.balance_of(treasury) == 96);
        assert!(token.get_total_supply() == 1000000);
    }

    #[test]
    fn allowance() {
        let token = deploy();
        token.approve(merchant(), 250);
        testing::set_contract_address(merchant());
        token.transfer_from(owner(), merchant(), 127);
        assert!(token.allowance(owner(), merchant()) == 123);
        assert!(token.balance_of(owner()) == 999873);
        assert!(token.balance_of(merchant()) == 127);
    }

    #[inline(never)]
    fn keys(a: felt252, b: felt252, enabled: bool) -> (felt252, felt252, felt252) {
        let first = if enabled { core::pedersen::pedersen(a, b) } else { 0 };
        (first, core::pedersen::pedersen(a, b), core::pedersen::pedersen(b, a))
    }

    #[test]
    fn key_order_and_join() {
        let ab = core::pedersen::pedersen(7, 13);
        let ba = core::pedersen::pedersen(13, 7);
        assert!(ab != ba);
        assert!(keys(7, 13, true) == (ab, ab, ba));
        assert!(keys(7, 13, false) == (0, ab, ba));
    }
}
