pub fn move_balances(sender:u256,recipient:u256,amount:u256)->(u256,u256) {
    (sender-amount,recipient+amount)
}
