// Deploy EvidenceJudge to GenLayer testnet Clarke (chain 4221).
//
// Usage:
//   npm install
//   DEPLOYER_PRIVATE_KEY=0x... npm run deploy:clarke
//
// The deployer key is read from the environment only; never commit it.
// Clarke shares chain ID 4221 with Bradbury, so this script pins the
// `testnetClarke` chain preset (which carries Clarke's AddressManager
// 0xA79dA7c238905fD0F10298cD579B0733ad1B1d0E) and prints the resolved
// chain identity before sending anything.

import { readFileSync, writeFileSync, mkdirSync } from 'node:fs';
import { createAccount, createClient, isSuccessful } from 'genlayer-js';
import { testnetClarke } from 'genlayer-js/chains';

const MIN_DEPOSIT_WEI = 1_000_000_000_000_000n; // 0.001 GEN
const CONTRACT_PATH = new URL('../contracts/evidence_judge.py', import.meta.url);

// Fee-profile quantities for the deploy transaction. These are measured
// upper bounds for a single-round deploy of a ~13 KB contract; the SDK
// converts them into a live fee estimate against current network prices.
const DEPLOY_PROFILE = {
  leaderTimeunitsAllocation: 200n,
  validatorTimeunitsAllocation: 200n,
  executionBudgetPerRound: 500_000_000_000_000_000n, // 0.5 GEN cap
  totalMessageFees: 0n,
  appealRounds: 1n,
  rotations: [0n, 0n],
};

async function main() {
  const privateKey = process.env.DEPLOYER_PRIVATE_KEY;
  if (!privateKey) {
    throw new Error('DEPLOYER_PRIVATE_KEY env var is required (never hardcode it)');
  }
  const account = createAccount(privateKey);
  const client = createClient({ chain: testnetClarke, account });

  console.log('Deployer:', account.address);
  console.log('Chain:', testnetClarke.name, 'id', testnetClarke.id);
  console.log('Chain RPC:', testnetClarke.rpcUrls.default.http[0]);

  const code = new Uint8Array(readFileSync(CONTRACT_PATH));
  console.log('Contract bytes:', code.length);

  const estimate = await client.estimateTransactionFees(DEPLOY_PROFILE);
  console.log('Estimated deploy fee (wei):', estimate.feeValue.toString());
  console.log('Estimated deploy fee (GEN):', Number(estimate.feeValue) / 1e18);

  if (process.env.DRY_RUN === '1') {
    console.log('DRY_RUN=1: fee estimate only, nothing sent.');
    return;
  }

  const txId = await client.deployContract({
    code,
    args: [MIN_DEPOSIT_WEI],
    fees: {
      distribution: estimate.distribution,
      feeValue: estimate.feeValue,
    },
  });
  console.log('Deploy tx submitted:', txId);

  const transaction = await client.waitForFinalization({ hash: txId });
  if (!isSuccessful(transaction)) {
    throw new Error(
      `Deployment failed: ${transaction.statusName} / ${transaction.txExecutionResultName}`,
    );
  }

  const decoded = transaction.txDataDecoded;
  const contractAddress = decoded?.contractAddress ?? transaction.recipient;
  if (!contractAddress) throw new Error('Finalized deployment has no contract address');

  console.log('Contract deployed:', contractAddress);
  console.log('Deploy tx hash:', txId);

  mkdirSync(new URL('../deployments/', import.meta.url), { recursive: true });
  const record = {
    network: 'testnet-clarke',
    chainId: testnetClarke.id,
    contractAddress,
    deployTxHash: txId,
    deployer: account.address,
    minDepositWei: MIN_DEPOSIT_WEI.toString(),
    feeValueWei: estimate.feeValue.toString(),
    deployedAt: new Date().toISOString(),
  };
  writeFileSync(
    new URL('../deployments/clarke.json', import.meta.url),
    JSON.stringify(record, null, 2) + '\n',
  );
  console.log('Wrote deployments/clarke.json');
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
