# Batch 2 query discovery report

Keyset paging (`SELECT id,status ... AND id GREATER_THAN '<last>' SORTBY id ASC`, 100-row pages) through the official HSDES MCP `search` tool, read-only, with checkpoint, definition hash and resume.

- Q1 16026853717: total=99048 ids=0 state=PAUSED_TIME_BUDGET last_id=0
- Q2 16027811005: total=53559 ids=300 state=PAUSED_MAX_PAGES last_id=14019602533
- Q3 16022833305: total=31 ids=31 state=COMPLETE last_id=22019799080
- Q4 14012297882: total= ids=0 state=PAUSED_TIME_BUDGET last_id=0

A timeout is never reported as zero. Q3 matches the REST capture by id set. Q2 is not zero (Geni was wrong). Q1 and Q4 are blocked by backend timeouts.
