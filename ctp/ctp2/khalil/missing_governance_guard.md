# Which governance guard was missing at ShopFast?

ShopFast had no **data contract** fixing the unit of `payments.amount` (euros with 2 decimals) between the payments team and its consumers, and no **owner-approved value-range test** on that field, so a change that passed every naive check (not null, unique, allowed values) but was 100× wrong reached the dashboards silently.
