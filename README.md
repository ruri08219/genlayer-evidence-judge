# EvidenceJudge

An Intelligent Contract for GenLayer testnet **Clarke** that escrows GEN
behind a factual claim and settles it by judging live web evidence.

A creator posts a claim, a public evidence URL, and a GEN deposit,
naming a claimant. Anyone can then trigger resolution: every validator
independently fetches the evidence page and asks an LLM whether the
page supports the claim. If it does, the claimant receives the deposit;
if not, the creator is refunded.

## Why this needs GenLayer

The settlement hinges on a subjective judgment over external data —
"does this web page support this claim?" — that no deterministic
contract can make. GenLayer's Equivalence Principle lets validators
agree on the *substance* of the judgment (same boolean verdict, same
key evidence facts) without requiring byte-identical LLM output.

## How judging works

1. `open_case(claim, evidence_url, claimant)` — payable. The attached
   GEN is escrowed; the case is stored as `OPEN`.
2. `resolve(case_id)` — permissionless. Inside one nondeterministic
   block, the leader and each validator:
   - render the evidence URL to text (`gl.nondet.web.render`),
   - run a judging prompt (`gl.nondet.exec_prompt`, JSON mode) that
     treats the page strictly as untrusted data and must cite the
     specific evidence phrases behind its verdict,
   - normalize the reply to `{"supported": bool, "reasoning": str}`.
3. The block runs under `gl.eq_principle.prompt_comparative` with the
   principle: *the `supported` boolean must be identical, and the
   reasoning must rest on the same key facts from the evidence*.
4. The winner is credited (pull payment); `withdraw()` pays out.
   Resolution only records state — value moves in a separate,
   caller-initiated transaction with checks-effects-interactions
   ordering, so no credit can be paid twice.
5. `cancel_case(case_id)` lets the creator reclaim the deposit while
   the case is still `OPEN`.

Failure mode by design: if the evidence page cannot be fetched or
judged, the resolve transaction fails and the case stays `OPEN`. A
transient outage or a malformed model reply can never decide a payout;
anyone can simply retry `resolve`.

Accounting invariant: `total_escrow` always equals OPEN deposits plus
unwithdrawn credits, and never exceeds the contract balance.

## Methods

| Method | Type | Description |
|---|---|---|
| `open_case(claim, evidence_url, claimant)` | write, payable | Escrow `value` GEN (≥ `min_deposit`) behind a claim. Returns the case id. |
| `resolve(case_id)` | write | Judge an OPEN case against its evidence URL. Returns the final status. |
| `cancel_case(case_id)` | write | Creator-only refund while OPEN. |
| `withdraw()` | write | Pay out the caller's full credit. Returns wei paid. |
| `get_case(case_id)` | view | Full case record (creator, claimant, claim, URL, deposit, status, verdict, reasoning, timestamps). |
| `get_case_count()` | view | Number of cases ever opened. |
| `get_min_deposit()` | view | Minimum deposit in wei (constructor arg). |
| `get_total_escrow()` | view | OPEN deposits + unwithdrawn credits, in wei. |
| `get_credit(who)` | view | Wei withdrawable by an address. |
| `contract_balance()` | view | Contract GEN balance in wei. |

Input bounds: claim 10–500 chars; evidence URL must start with
`https://` and be ≤ 300 chars; claimant must be a valid non-zero
address different from the creator. Evidence text fed to the model is
truncated to 6,000 chars; stored reasoning to 1,000 chars.

## Deploy to Clarke

Network: GenLayer testnet Clarke — chain ID **4221**, chain RPC
`https://rpc.testnet-chain.genlayer.com`, explorer
[scan.testnet-chain.genlayer.com](https://scan.testnet-chain.genlayer.com),
AddressManager `0xA79dA7c238905fD0F10298cD579B0733ad1B1d0E`.
Clarke shares chain 4221 with Bradbury; always select the deployment
explicitly (`testnetClarke` in genlayer-js). Test GEN comes from the
[faucet](https://testnet-faucet.genlayer.foundation) (100 GEN/week).

```bash
npm install
DEPLOYER_PRIVATE_KEY=0x... npm run deploy:clarke
```

The script estimates the deploy fee against live network prices
(≈1.5 GEN reserved for the deploy profile, measured 2026-12-19;
unused budget is not consumed), deploys
`contracts/evidence_judge.py` with constructor arg
`min_deposit_wei = 0.001 GEN`, waits for finalization, verifies the
execution result, and writes `deployments/clarke.json` with the
contract address and deploy tx hash. Run with `DRY_RUN=1` to print
the fee estimate without sending anything.

## Use it (genlayer-js)

```js
import { createClient } from 'genlayer-js';
import { testnetClarke } from 'genlayer-js/chains';

const client = createClient({ chain: testnetClarke, account });

// 1. Open a case with a 0.005 GEN deposit
const open = {
  address: CONTRACT_ADDRESS,
  functionName: 'open_case',
  args: [
    'The festival sold out all 500 tickets before noon.',
    'https://example.com/festival-report',
    '0xClaimantAddress',
  ],
  value: 5n * 10n ** 15n,
};
const openEstimate = await client.estimateTransactionFeesForWrite(open);
await client.writeContract({
  ...open,
  fees: { distribution: openEstimate.distribution, feeValue: openEstimate.feeValue },
});

// 2. Anyone resolves it
const resolve = { address: CONTRACT_ADDRESS, functionName: 'resolve', args: ['0'] };
const resolveEstimate = await client.estimateTransactionFeesForWrite(resolve);
await client.writeContract({
  ...resolve,
  fees: { distribution: resolveEstimate.distribution, feeValue: resolveEstimate.feeValue },
});

// 3. Winner withdraws
const withdraw = { address: CONTRACT_ADDRESS, functionName: 'withdraw', args: [] };
const withdrawEstimate = await client.estimateTransactionFeesForWrite(withdraw);
await client.writeContract({
  ...withdraw,
  fees: { distribution: withdrawEstimate.distribution, feeValue: withdrawEstimate.feeValue },
});

// Reads (need a GenLayer node RPC for gen_call; see docs Networks page)
const record = await client.readContract({
  address: CONTRACT_ADDRESS,
  functionName: 'get_case',
  args: ['0'],
});
```

## Tests

```bash
pip install genlayer-test "genvm-linter>=0.12.0rc1"
genvm-lint check contracts/evidence_judge.py
pytest tests/ -v
```

(`genvm-linter` 0.11.0 cannot load the current zip-packaged
py-genlayer runner and reports a spurious SDK-load failure; 0.12.0rc1
validates cleanly.)

Direct-mode tests cover escrow accounting, input rejection, supported
and unsupported verdicts, cancel authorization, single-payment
withdrawal, and validator agreement on equivalent reasoning.

## Limitations

- One evidence URL per case; pages that render differently over time
  can change verdicts between retries (the first finalized verdict is
  binding).
- The judge sees rendered text only (no screenshots/PDFs), truncated
  to 6,000 characters.
- Verdict quality is bounded by the validator models; ambiguous
  evidence resolves to `supported=false` by prompt design, refunding
  the creator.
