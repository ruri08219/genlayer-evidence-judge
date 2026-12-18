import { createAccount, createClient, isSuccessful } from 'genlayer-js';
import { testnetClarke } from 'genlayer-js/chains';

const CONTRACT = '0xAEbca062d61E40E979b2b192C1087dc8148fEa7e';
const CLAIMANT = '0x31f2642f10c2ff42edc6de849bee3385fa88c7af';
const account = createAccount(process.env.DEPLOYER_PRIVATE_KEY);
const client = createClient({ chain: testnetClarke, account });

const PROFILE = {
  leaderTimeunitsAllocation: 200n,
  validatorTimeunitsAllocation: 200n,
  executionBudgetPerRound: 1_000_000_000_000_000_000n,
  totalMessageFees: 0n,
  appealRounds: 1n,
  rotations: [0n, 0n],
};
const est = await client.estimateTransactionFees(PROFILE);
console.log('resolve fee GEN:', Number(est.feeValue) / 1e18);
const hash = await client.writeContract({
  address: CONTRACT, functionName: 'resolve', args: ['0'],
  fees: { distribution: est.distribution, feeValue: est.feeValue },
});
console.log('resolve tx:', hash);
for (let i = 0; i < 200; i++) {
  const tx = await client.getTransaction({ hash });
  console.log('poll', i, 'status', tx.status, 'result', tx.result);
  if (isSuccessful(tx)) break;
  if (tx.status >= 6) break;
  await new Promise(r => setTimeout(r, 15000));
}
console.log('case 0:', JSON.stringify(await client.readContract({ address: CONTRACT, functionName: 'get_case', args: ['0'] })).slice(0, 1500));
console.log('credit(af):', await client.readContract({ address: CONTRACT, functionName: 'get_credit', args: [CLAIMANT] }));
console.log('total_escrow:', await client.readContract({ address: CONTRACT, functionName: 'get_total_escrow', args: [] }));
console.log(JSON.stringify({ resolveHash: hash }));
