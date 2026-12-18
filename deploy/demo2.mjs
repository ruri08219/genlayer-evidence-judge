import { createAccount, createClient, isSuccessful } from 'genlayer-js';
import { testnetClarke } from 'genlayer-js/chains';

const CONTRACT = '0xAEbca062d61E40E979b2b192C1087dc8148fEa7e';
const CLAIMANT = '0x31f2642f10c2ff42edc6de849bee3385fa88c7af';
const account = createAccount(process.env.DEPLOYER_PRIVATE_KEY);
const client = createClient({ chain: testnetClarke, account });

async function write(label, call) {
  let est;
  for (let i = 0; i < 8; i++) {
    try { est = await client.estimateTransactionFeesForWrite(call); break; }
    catch (e) { console.log(label, 'estimate retry', i, e.message.slice(0,120)); await new Promise(r=>setTimeout(r,10000)); }
  }
  const hash = await client.writeContract({ ...call, fees: { distribution: est.distribution, feeValue: est.feeValue } });
  console.log(label, 'tx:', hash);
  for (let i = 0; i < 160; i++) {
    const tx = await client.getTransaction({ hash });
    if (isSuccessful(tx)) { console.log(label, 'SUCCESS status', tx.status); return hash; }
    if (tx.status >= 6) { console.log(label, 'terminal status', tx.status, 'result', tx.result); return hash; }
    await new Promise(r => setTimeout(r, 15000));
  }
  console.log(label, 'poll timeout'); return hash;
}

const resolveHash = await write('resolve', { address: CONTRACT, functionName: 'resolve', args: ['0'] });
console.log('case 0:', JSON.stringify(await client.readContract({ address: CONTRACT, functionName: 'get_case', args: ['0'] })).slice(0, 1500));
console.log('credit(af):', await client.readContract({ address: CONTRACT, functionName: 'get_credit', args: [CLAIMANT] }));
console.log('total_escrow:', await client.readContract({ address: CONTRACT, functionName: 'get_total_escrow', args: [] }));
console.log(JSON.stringify({ resolveHash }));
