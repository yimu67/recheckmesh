# Independent reader for experience-02

Run `node examples/experience/check.mjs` at the repository root. Tested on Node 20.20.2 and 22.24.0 with only built-ins. Both input files are resolved relative to the script. The reader derives decisions from the accepted events using the [experience rules](../../EXPERIENCE.md) and [replication rules](../../PROTOCOL.md#4-replication).

| Check | Observed |
| --- | --- |
| 35 events, 30 vector queries | All nine fields matched for all 30 |
| Stop with e22 and e25 | Rejected, cursor 27, HOLD/stale, null basis |
| Stop with e22 and e23 | Same result, even though lab-b relayed e23 |
| Retry with e22 and e27 on the same reader | Cursor 28, legacy SKU blocked by e28, clean SKU and legacy quantity allowed |
| Change B’s trial input and expected result to 000123 | Stop rejected at 28 even though both actual values are 123 |

The stop test tries all 16 ordered pairs drawn with replacement from e22, e23, e25 and e27. Only e27 traces to a trial by operator B. Pair it with any one of the other three, in either order, to get six valid stops. All ten rejected histories resumed with a corrected stop. No unexpected vector disagreement surfaced.

```js
import { Reader } from './reader.mjs';

const client = new Reader();
client.sync(head, events); // Ordered array or its raw JSON text
const decision = client.query('import', 'v1', 'sku', 'clean');
```

Pass raw text at the JSON boundary to catch duplicate names and non-integer number tokens. An already decoded array may have lost that information. A failed refresh throws and leaves the reader stale. Use `disconnect()` when going offline.

This example scans the small in-memory log to answer each query. It covers the nine decision fields. Optional evidence summaries, HTTP transport and durable storage are outside this example. It trusts the fixture’s lab assignments.

中文摘要：30 项判断的九个字段全部吻合。16 种有序报告组合中，6 种可停用。其余 10 种都停在游标 27，补交有效的停用事件后均可恢复。转述报告不会改变试验所属的运营方。
