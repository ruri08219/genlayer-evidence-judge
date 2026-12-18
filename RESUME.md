# EvidenceJudge — build resume (2026-12-19)

Deploy-ready GenLayer Intelligent Contract package for testnet Clarke
(chain 4221). Built and locally validated only — **nothing deployed,
no keys used, agent wallet untouched.**

## Files

- `contracts/evidence_judge.py` — the contract (13,827 bytes).
  Header: `# v0.4.0` + `# { "Depends": "py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0" }`.
  Escrow flow: payable `open_case(claim, evidence_url, claimant)` →
  permissionless `resolve(case_id)` (fetch evidence with
  `gl.nondet.web.render`, judge with `gl.nondet.exec_prompt` under
  `gl.eq_principle.prompt_comparative`, principle positional-only) →
  pull-payment `withdraw()`; creator-only `cancel_case`; views
  `get_case/get_case_count/get_min_deposit/get_total_escrow/get_credit/contract_balance`.
  Cases stored as JSON in `gl.storage.TreeMap[str, str]`; accounting
  invariant `total_escrow = OPEN deposits + unwithdrawn credits`;
  judging prompt is prompt-injection-hardened (page treated as
  untrusted data, must cite evidence phrases, ambiguous → unsupported);
  fetch/judge failure leaves the case OPEN (retryable).
- `tests/test_evidence_judge.py` — 10 direct-mode tests.
- `tests/conftest.py` — compatibility shim: genlayer-test 0.30.2
  direct mode does not route EqComparative `ExecPromptTemplate`
  requests to LLM mocks; the shim compares the `supported` booleans
  of leader/validator verdicts. Test-harness only; contract code
  uses the stock SDK API unchanged.
- `deploy/deploy.mjs` — genlayer-js deploy script (`testnetClarke`
  preset, `createAccount(DEPLOYER_PRIVATE_KEY)` from env,
  `estimateTransactionFees` deploy profile, constructor arg
  `min_deposit = 1e15 wei` = 0.001 GEN, `waitForFinalization` +
  `isSuccessful`, writes `deployments/clarke.json`). `DRY_RUN=1`
  prints the fee estimate and sends nothing.
- `package.json` — genlayer-js ^2.0.0; scripts `deploy:clarke`,
  `lint`, `test`.
- `README.md` — design, equivalence judging, deploy + usage guide.
- `.gitignore` — node_modules/.venv/caches/.env.

## Validation results (exact)

- `python3 -m py_compile` (contract + tests): OK.
- `genvm-lint check contracts/evidence_judge.py` with
  **genvm-linter 0.12.0-rc.1**:
  ```
  ✓ Lint passed (3 checks)
  ✓ Validation passed
    Contract: EvidenceJudge
    Methods: 10 (6 view, 4 write)
  ```
  (genvm-linter 0.11.0 fails SDK load on the zip-packaged runner —
  spurious; use ≥0.12.0rc1.)
- `pytest tests/ -v` (genlayer-test 0.30.2, direct mode, GenVM
  bundle v0.6.0-rc19): **10 passed** — escrow on open, bad-input
  rejection, supported→claimant paid, unsupported→creator refunded,
  double-resolve reverts, cancel authorization, withdraw pays once,
  unknown case reverts, validator agrees on equivalent verdict,
  validator disagrees on opposite verdict.
- `node --check deploy/deploy.mjs`: OK. genlayer-js exports verified
  locally: `createAccount(privateKey)`, `createClient`,
  `isSuccessful`, `testnetClarke` (id 4221, consensus
  `0xa44222E0beDaB12329557499ae6E555b1c9D02ee`), client methods
  `deployContract/estimateTransactionFees/waitForFinalization` all
  present.
- **Runner hash verified against live chain 4221**: recent deploy
  transactions to the Clarke consensus contract carry the identical
  header hash `py-genlayer:kzybg95x1gn21dw72m7hyg0maaap04n4nx55j9yt6fkdqxtz6bz0`
  (blocks 1134454 `0x8a55cb6d…`, 1133700 `0x5b300782…`, 1132769
  `0xc972f063…`, checked 2026-12-19 via
  `https://rpc.testnet-chain.genlayer.com`).
  Note: `gen_getContractSchemaForCode` probes returned
  "runner absent" for every candidate hash including the docs'
  minimal example on Clarke/Bradbury/Studionet — that RPC path does
  not resolve packaged runners; it is not a valid preflight. The
  on-chain calldata evidence above is the reliable check.
- Live fee estimate (read-only, 2026-12-19, deploy profile
  200/200 timeunits, 0.5 GEN execution budget/round, 1 appeal
  round): **feeValue 1,500,000,000,000,019,435 wei ≈ 1.5 GEN**
  reserved; unused budget is not consumed.

## Deploy (main agent, after faucet funding)

Prereqs: agent wallet `0x1751ee92b31146087EcFAE2328D36B32d760B7f5`
holds test GEN on chain 4221 (faucet: 100 GEN/week at
testnet-faucet.genlayer.foundation — claim with af, then transfer
af → agent wallet on 4221; deploy needs ≈1.5 GEN reserved, keep
≥5 GEN in the agent wallet to also cover open/resolve/withdraw
demo calls).

```bash
cd ~/workspace/genlayer/clarke-builder
npm install
DRY_RUN=1 DEPLOYER_PRIVATE_KEY=<agent-wallet-key> npm run deploy:clarke   # fee preflight
DEPLOYER_PRIVATE_KEY=<agent-wallet-key> npm run deploy:clarke             # real deploy
```

Success prints the contract address + deploy tx hash and writes
`deployments/clarke.json`. Then exercise it once end-to-end before
submitting (README "Use it" section): `open_case` with a real
public evidence URL + 0.005 GEN, `resolve`, `withdraw` — each write
needs its own `estimateTransactionFeesForWrite` fee (script pattern
in README). Reads (`get_case`) need a GenLayer node RPC for
`gen_call`; the `testnetClarke` preset's node RPC is
`https://rpc.clarke.genlayer.com` (docs still say "not published
yet" — verify read path at deploy time; tx submission goes through
the chain RPC and does not depend on it).

## Portal builder submission will need

- Public GitHub repo URL (push this workdir as-is; `.gitignore`
  covers node_modules/.venv/caches; commit `deployments/clarke.json`
  after deploy).
- Deploy tx hash + contract address from `deployments/clarke.json`.
- Short description: escrow judged against live web evidence via
  `prompt_comparative` equivalence (README has the wording).
- Ideally the demo case id + resolve tx hash from the end-to-end
  exercise, showing a real verdict settled on Clarke.

## SDK sources used

docs.genlayer.com (Networks/Clarke page, contract + equivalence
guides, genlayer-js + fee pages, llms-full.txt) and the GenVM
v0.4 SDK source shipped in the v0.6.0-rc19 runner bundle
(`genlayer` stdlib: `gl.contract.Contract`, `gl.storage.TreeMap`,
`gl.nondet.web.render`, `gl.nondet.exec_prompt`,
`gl.eq_principle.prompt_comparative` positional principle,
`@gl.public.write.payable`, `gl.message.sender_address/.value`,
`@gl.evm.contract_interface` + `emit_transfer`, `self.balance`,
`Address.as_hex` EIP-55 checksummed, `gl.vm.UserError`).
