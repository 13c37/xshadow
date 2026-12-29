# decisions

## principles

the shared principles are in [xtweaks' decisions](https://github.com/13c37/xtweaks/blob/main/docs/decisions.md#principles).

1. **missing data is never a clean result.** a field x does not expose means "no data", so the script shows nothing rather than call it fine or broken. (proof: 1e838e5 dropped the clean notice for posts without account data; 74a486e waits for full data before the profile notice)
