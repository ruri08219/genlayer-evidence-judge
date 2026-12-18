import { createClient, isSuccessful } from 'genlayer-js';
import { testnetClarke } from 'genlayer-js/chains';
const client = createClient({ chain: testnetClarke });
const hash = '0xa2826d505bc12ea7d834cbc7c1dc5853584afa938b2bd8c8ea199f63d0b45615';
const tx = await client.getTransaction({ hash });
console.log('status:', tx.status, '| result:', tx.result, '| recipient:', tx.recipient);
console.log('isSuccessful:', isSuccessful(tx));
const addr = tx.recipient;
try {
  const count = await client.readContract({ address: addr, functionName: 'get_case_count', args: [] });
  console.log('get_case_count:', count);
} catch (e) { console.log('read ERR:', e.message.slice(0,300)); }
