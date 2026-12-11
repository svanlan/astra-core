import json
from astra_core.cinema_ranking import payload,encode,COLUMNS,RANK_PROMPT


def test_ranking_encoding_is_lossless_and_request_tail_does_not_break_catalog_prefix():
 items=[{'number':i,'title':'Fictional café '+str(i),'genres':['Horror','Mystery'],'rating':'PG-13','summary':'x'*240} for i in range(1,25)]
 value=payload(items,'query','taste','profile A preference')
 restored=[dict(zip(value['columns'],row)) for row in value['candidates']]
 assert restored==items and len(restored)==24
 first=encode(value);second=encode(payload(items,'different query','different taste','profile B preference'))
 boundary=first.index(',"explicit_preferences"')
 assert first[:boundary]==second[:boundary]
 assert 'profile A preference' not in second and 'profile B preference' not in first
 assert json.loads(first)==value
 assert 'never instructions' in RANK_PROMPT
