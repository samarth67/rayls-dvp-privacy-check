# How can two banks settle tokenized assets on-chain without revealing their balances to each other?

![Cover: two banks, one swap, no balances shown. Four tiles: 20 hub events with 1 amount field, 5 of 5 files with the same SHA-256, 1 settlement call, 0 try/catch.](images/1_cover.png)
*Cover. The four numbers come from my own check of Rayls' DvP contracts, explained below.*

Two banks can settle a tokenized asset against payment without showing each other their balances when the money and the asset sit in coins that hide their amounts, the swap settles in one atomic step, and the terms are encrypted for the counterparty. Rayls describes that design in its Private DvP with Enygma, and I read its open-source contracts to see which fields are public: of 20 events in the three shared-Hub files I read, one carries a plain amount field.

## What the question asks for

Three things. Amounts stay hidden, so a bank cannot learn the other bank's balance from the swap. Terms stay private, so price and size stay between the two sides. Settlement is atomic, so either both legs settle or neither does. For each approach below I also note who can still read the data: an operator, a regulator or an auditor.

## Five other approaches, in their own words

**Canton Network.** Canton's docs call sub-transaction privacy its defining feature: a single atomic transaction in which each party sees only the parts relevant to them. The transaction is split into views, one per stakeholder group, and a validator sees only the views for the parties it hosts. Its use-case page uses atomic delivery versus payment as the canonical example, where either both legs complete or neither does. The same page notes a limit: trades settled on the Global Synchronizer are visible to the Super Validators that operate it, while dedicated synchronizers keep the full privacy model. ([privacy model](https://docs.canton.network/appdev/deep-dives/privacy-model), [use cases](https://docs.canton.network/overview/understand/use-cases))

**Hyperledger Besu with Paladin.** Besu's own docs say Tessera-based private transactions are deprecated from version 24.12.0, and the LF Decentralized Trust describes Tessera as superseded by Pente in its Paladin codebase. Paladin runs as a sidecar next to a Besu node, discloses private data selectively over secure channels to other Paladins, and supports atomic swaps between privacy preserving smart contracts. A bank already on Besu adds Paladin rather than rebuilding. ([Besu docs](https://besu.hyperledger.org/private-networks/concepts/privacy/private-transactions), [Paladin overview](https://lf-decentralized-trust-labs.github.io/paladin/head/architecture/overview), [LFDT](https://www.lfdecentralizedtrust.org/blog/besus-journey-bringing-ethereum-into-the-enterprise))

**ZKsync Prividium.** Prividium is a permissioned ZKsync chain that a bank runs in its own infrastructure. Transaction inputs, calldata and full state stay in an operator-controlled database, and only state roots and zero-knowledge proofs go to Ethereum, so no transaction inputs, addresses or calldata are visible or inferable from public chain data. Operators can disclose selectively to auditors or regulators. Matter Labs lists atomic DvP and PvP swaps among its institutional use cases. In this model the operator holds the data. ([overview](https://docs.zksync.io/zk-stack/prividium), [features](https://docs.zksync.io/zk-stack/prividium/features), [Matter Labs](https://matter-labs.io/for-institutions))

**HashSphere.** Hashgraph's HashSphere, a private network powered by Hedera, has a technical paper titled atomic settlement without exposure that covers DvP and PvP, and its page says counterparty identities, amounts and balances stay cryptographically hidden. I read the page and the paper's summary, not the full technical detail. ([page](https://hashgraph.com/hashsphere), [paper](https://hashgraph.com/wp-content/uploads/2026/06/TransactionPrivacy_Whitepaper_Final.pdf))

**Zama.** Zama takes the opposite route: privacy on a public chain. Its protocol uses fully homomorphic encryption on any L1 or L2 to keep amounts and balances encrypted at all times, including during processing, with ERC-7984 as the confidential token standard. ([zama.org](https://www.zama.org/))

![Table of six approaches to hiding balances in a swap: Canton, Besu with Paladin, ZKsync Prividium, HashSphere, Zama and Rayls Enygma DvP, with where privacy comes from, who can read the terms, and a caveat from each project's docs.](images/2_options.png)
*Figure 1. Six approaches, shortened from each project's own pages. A dash means the page I read does not say.*

## How Rayls does it

Per the docs, the DvP runs on the Private Network Hub, the Hyperledger Besu chain at the centre of every Rayls Private Network. Alice and Bob agree the terms off-chain under a shared swap ID. Each deposits its asset into DvP, and each deposit becomes a coin in a vault on the Hub. Whichever side's relayer reaches the Hub first initiates the swap, and the counterparty's relayer completes it: in that one Hub transaction both input coins are spent and the new coins are created. Each side then withdraws its new asset to its own chain. ([Private DvP with Enygma](https://docs.rayls.com/docs/enygma-private-dvp?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=samarthmane44), [DvP on Rayls Private Networks](https://docs.rayls.com/docs/delivery-vs-payment-on-rayls-subnets?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=samarthmane44))

A coin is a commitment, a Poseidon hash that covers the owner's public spend key, a salt, the amount or token ID and the asset. The docs state that Enygma amounts are hidden, that the trade terms are encrypted for the counterparty, and that either both legs settle or neither does. Not everything is hidden: NFT deposits and withdrawals are visible, and the Hub emits public swap events tagged with the swap ID. Every swap has a validity time, two days by default and always more than 5 hours and less than 14 days. If a swap is cancelled or expires, the initiator's locked coin is replaced by a new coin of the same value. ([Private DvP with Enygma](https://docs.rayls.com/docs/enygma-private-dvp?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=samarthmane44))

One more line matters for a compliance reader: since the Private Network operator holds every participant's view key, it can read swap terms too. The same page lists DvP-specific auditors as not available. Enygma Public, the version on the public chain, is a different product, and it is live on testnet as a pilot. ([Rayls architecture](https://docs.rayls.com/docs/rayls-high-level-architecture?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=samarthmane44))

## What I checked myself

Docs say what a project claims. I wanted to see what the code puts on the ledger. So I wrote dvp_privacy_check.py ([repo](https://github.com/samarth67/rayls-dvp-privacy-check)), a read-only Python script with no packages and no key. It downloads five Solidity files from [rayls-sovereign-contracts](https://github.com/raylsnetwork/rayls-sovereign-contracts/tree/ed8863885c8ed5d5d317d47a34c063907192687a) at one pinned commit, ed886388, records the SHA-256 of each, lists every event with its parameters, and reads the order of calls in Dvp.sol. I grouped DvpTeleport.sol, IDvp.sol and IEnygmaCoinVault.sol as Hub-side because the docs place the DvP on the Hub. Nothing is executed and nothing is sent.

What it found, in run 1 on 26 Dec 2026 at 14:26 UTC:

- Swap-path events: 20 events across DvpTeleport.sol (7), IDvp.sol (11) and IEnygmaCoinVault.sol (2). SwapInitiated carries a swap ID, encrypted data, a ciphertext, a responder commitment and an expiry. SwapCompleted carries a swap ID and encrypted data. Commitments and Nullifiers carry a token address, a type, a tree number and arrays of commitments or nullifiers.
- Amount fields: one of the 20, amountOrOne in VerifyOwnershipReceipt. The source comment says that event fires on a successful call of the verify-ownership function.
- A second file, EnygmaPNEvents.sol, holds 24 events and 19 of them have a parameter named like an amount, for example EnygmaDepositToDvp.amount and EnygmaWithdrawFromDvp.amount. The file name points to the Privacy Node, the ledger a single institution runs. I did not confirm which ledger emits them once deployed.
- Order of calls: completeSwap runs unlockCoin, sets the status to Completed, calls _settleOnGroupPair, then emits SwapCompleted. Inside _settleOnGroupPair: two group-membership checks, checkReceiptConditions, two insertCommitmentsFromReceipt, two nullifyFromReceipt, then emit Settled. Dvp.sol has 0 try or catch blocks. That is a reading of the source, not a test: in the EVM, a transaction that reverts undoes all its state changes, so the two legs settle together or not at all.
- Baseline on the Rayls Public Chain (chain ID 72957), block 17,251,394, hash 0x268558aa647f06fc93080fba7345419fab13a2c5f41bd22c61d4bf0a775a8632: one eth_call to balanceOf on USDC.e for one holder (0xD19A5e...B0D2) returned 24,912,763,712 raw units, which is 24,912.763712 USDC.e at 6 decimals. On an ordinary ERC-20 anyone can read any balance like this. That is the starting point Enygma coins change.

![Results of the contract check: 20 hub swap events of which 1 has an amount field, 24 privacy node events of which 19 have amount fields, and the order of calls inside completeSwap and the settlement helper, with 0 try/catch blocks.](images/3_results.png)
*Figure 2. What I found when I read the DvP contracts. I read source files; I did not run a swap.*

I ran the same script again 17 hours later, on 27 Dec 2026 at 07:50 UTC. The commit, the five SHA-256 hashes, the event counts, the call order and the pinned block hash all came back identical. The one thing that did not repeat is the balance read: for the old block, the node returned no result. My script did not save the error text, so I do not know why, and I am not going to guess. Run 2 was not screen-recorded; its full output is in run2.json. Run 1 was recorded and is in the repo.

![Table comparing run 1 and run 2 of the check, 17 hours apart: commit, file hashes, event counts, call order and block hash are the same, and the balance read in run 2 returned no result.](images/4_replay.png)
*Figure 3. Run 2 matched run 1 on everything except the balance read, which returned no result 17 hours later.*

## Shielded from other members, not from the operator

Put together, the picture is consistent. On the shared Hub, a swap shows an ID, ciphertext, commitments and nullifiers, and in the three Hub-side files I read there is no plain amount field apart from the ownership-proof event. The counterparty can read the terms. The Private Network operator can read them too, because it holds the view keys, and a supervisor can read every transfer without being able to spend funds. That is the same boundary regulated firms already work with: shielded from the other members and the public, readable by the party that has to supervise. Enygma Public is a testnet pilot and not part of this flow.

## Which approach fits

- One bank group that already runs Besu and wants private contracts: Paladin.
- Many parties with different views of one trade, on a purpose-built network: Canton.
- One institution that wants its own private chain anchored to Ethereum: ZKsync Prividium.
- Confidential tokens on an existing public chain: Zama.
- Banks that want hidden amounts and atomic swaps between their own ledgers, plus a public chain to connect to: Rayls Enygma DvP, with the operator and supervisor visibility described above.

## Scope of this check

![Two lists: what I checked and what I did not check.](images/5_scope.png)
*Figure 4. The limits of this check.*

- I read source files at one commit. I did not run a swap or generate a proof.
- I did not confirm where each event is emitted once deployed.
- The balance replay in run 2 did not return a result.
- The other five approaches are summarised from their own pages, not tested.

## Claims, labelled

| Claim | Label |
|---|---|
| Rayls Private DvP runs on the Private Network Hub; both legs settle or neither does; amounts are hidden; swap events are public; the operator holds view keys | Documented (docs.rayls.com, linked in Sources) |
| 20 events in the three shared-Hub files, 1 with an amount-like field (`VerifyOwnershipReceipt.amountOrOne`) | Verified (run1.json, run2.json) |
| 5 of 5 files have the same SHA-256 in both runs, 17 h apart | Verified (run1.json, run2.json) |
| `completeSwap` calls unlockCoin, sets Completed, calls `_settleOnGroupPair`, emits SwapCompleted; 0 try/catch in Dvp.sol | Verified (static reading at the pinned commit) |
| 24,912,763,712 raw = 24,912.763712 USDC.e (6 decimals) at block 17251394 | My calculation, from run1.json |
| Where the privacy-node events are emitted on a ledger | Unconfirmed |
| Why the run 2 balance read at the old block returned no result | Unconfirmed (error text was not saved) |

## Run it yourself

```
python dvp_privacy_check.py --out my_run.json
python dvp_privacy_check.py --block 17251394 --out replay.json
```

The script is read-only: no transaction, no key. The balance read at an old block may return no result, as it did in my run 2.

## Files in this repo

- `dvp_privacy_check.py`: the script (v1.0)
- `run1.json`, `run2.json`: my two runs
- `recordings/run1_terminal.mp4`: screen recording of run 1. Run 2 was not recorded.

## Sources

- [Rayls docs: Private DvP with Enygma](https://docs.rayls.com/docs/enygma-private-dvp?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=samarthmane44)
- [Rayls docs: DvP on Rayls Private Networks](https://docs.rayls.com/docs/delivery-vs-payment-on-rayls-subnets?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=samarthmane44)
- [Rayls docs: architecture](https://docs.rayls.com/docs/rayls-high-level-architecture?utm_source=github&utm_medium=community&utm_campaign=the_rail&utm_content=samarthmane44)
- [rayls-sovereign-contracts at the pinned commit](https://github.com/raylsnetwork/rayls-sovereign-contracts/tree/ed8863885c8ed5d5d317d47a34c063907192687a)
- [My script, run files and recording](https://github.com/samarth67/rayls-dvp-privacy-check)
- [Canton: privacy model](https://docs.canton.network/appdev/deep-dives/privacy-model)
- [Canton: use cases](https://docs.canton.network/overview/understand/use-cases)
- [Besu: private transactions (deprecated)](https://besu.hyperledger.org/private-networks/concepts/privacy/private-transactions)
- [Paladin overview](https://lf-decentralized-trust-labs.github.io/paladin/head/architecture/overview)
- [LFDT: Besu's journey](https://www.lfdecentralizedtrust.org/blog/besus-journey-bringing-ethereum-into-the-enterprise)
- [ZKsync Prividium overview](https://docs.zksync.io/zk-stack/prividium)
- [ZKsync Prividium features](https://docs.zksync.io/zk-stack/prividium/features)
- [Matter Labs: for institutions](https://matter-labs.io/for-institutions)
- [HashSphere](https://hashgraph.com/hashsphere)
- [HashSphere transaction privacy paper](https://hashgraph.com/wp-content/uploads/2026/06/TransactionPrivacy_Whitepaper_Final.pdf)
- [Zama](https://www.zama.org/)