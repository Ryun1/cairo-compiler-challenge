// Compiled alongside the unmodified compiler ERC20 implementation.
const OWNER: starknet::ContractAddress = 21.try_into().unwrap();
const OTHER: starknet::ContractAddress = 32.try_into().unwrap();
const W:u256 = 340282366920938463463374607431768211456;

fn check_transfer(contract: starknet::ContractAddress, from: felt252, to:felt252, value:u256) {
    let event = starknet::testing::pop_log_raw(contract).unwrap();
    let (keys,data) = event;
    assert!(keys==[selector!("Transfer")].span());
    assert!(data==[from,to,value.low.into(),value.high.into()].span());
}

fn deploy() -> IERC20Dispatcher {
    let (contract_address,_) = starknet::syscalls::deploy_syscall(
        erc_20::TEST_CLASS_HASH,0,['Balance','BLN',18,3,2,OWNER.into()].span(),false,
    ).unwrap();
    starknet::testing::set_contract_address(OWNER);
    check_transfer(contract_address,0,OWNER.into(),W*2+3);
    IERC20Dispatcher {contract_address}
}

#[test]
fn checked_transfers() {
    let token = deploy();
    token.transfer(OTHER,W-1);
    check_transfer(token.contract_address,OWNER.into(),OTHER.into(),W-1);
    assert!(token.balance_of(OWNER)==W+4);
    assert!(token.balance_of(OTHER)==W-1);
    token.transfer(OTHER,6);
    check_transfer(token.contract_address,OWNER.into(),OTHER.into(),6);
    assert!(token.balance_of(OWNER)==W-2);
    assert!(token.balance_of(OTHER)==W+5);
    token.transfer(OWNER,9);
    check_transfer(token.contract_address,OWNER.into(),OWNER.into(),9);
    assert!(token.balance_of(OWNER)==W-2);
    assert!(token.get_total_supply()==W*2+3);
    assert!(starknet::testing::pop_log_raw(token.contract_address).is_none());
}

#[test]
fn allowance_transfer() {
    let token = deploy();
    token.approve(OTHER,W+1);
    assert!(token.allowance(OWNER,OTHER)==W+1);
    starknet::testing::set_contract_address(OTHER);
    token.transfer_from(OWNER,OTHER,W);
    assert!(token.allowance(OWNER,OTHER)==1);
    assert!(token.balance_of(OWNER)==W+3);
    assert!(token.balance_of(OTHER)==W);
}

#[test]
#[feature("safe_dispatcher")]
fn insufficient() {
    let token = deploy();
    let safe = IERC20SafeDispatcher {contract_address:token.contract_address};
    let failure = safe.transfer(OTHER,W*3).unwrap_err();
    assert!(failure==array!['u256_sub Overflow','ENTRYPOINT_FAILED']);
    assert!(token.balance_of(OWNER)==W*2+3);
    assert!(token.balance_of(OTHER)==0);
    assert!(starknet::testing::pop_log_raw(token.contract_address).is_none());
}
