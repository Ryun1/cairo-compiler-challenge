
#[cfg(test)]
mod tests {
    use super::{IERC20DispatcherTrait, IERC20LibraryDispatcher, erc_20};
    use starknet::testing::set_caller_address;

    fn token() -> IERC20LibraryDispatcher {
        IERC20LibraryDispatcher { class_hash: erc_20::TEST_CLASS_HASH }
    }

    #[test]
    fn scalar() {
        assert!(token().get_name() == 0);
    }

    #[test]
    fn balance() {
        assert!(token().balance_of(1.try_into().unwrap()) == 0);
    }

    #[test]
    fn allowance() {
        assert!(token().allowance(1.try_into().unwrap(), 2.try_into().unwrap()) == 0);
    }

    #[test]
    fn zero_transfer() {
        set_caller_address(2.try_into().unwrap());
        token().transfer(1.try_into().unwrap(), 0_u256);
    }
}
