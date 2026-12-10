"""Bounded per-session local context with stable prefixes between small compactions.

Full history remains in SQLite. Cloud context is separately bounded by the caller.
"""
from collections import OrderedDict

def with_references(history, references):
 """Keep stable history before changing reference data; caller appends the request.

 Preserve roles and local-only markers. This does not cache reference data.
 """
 return [*history, *references]

class LocalContext:
 def __init__(self,capacity=64,limit=6000):self.entries=OrderedDict();self.capacity=capacity;self.limit=limit
 @staticmethod
 def compact(turns):
  result=[];remaining=1200
  for turn in reversed(turns[-3:]):
   heard=turn['heard'][:400];answer=turn['response'][:800]
   if not remaining:break
   heard=heard[:remaining];remaining-=len(heard);answer=answer[:remaining];remaining-=len(answer)
   result.insert(0,{**turn,'heard':heard,'response':answer})
  return result
 def drop(self,terminal):
  for key in tuple(self.entries):
   if key[0]==terminal:self.entries.pop(key)
 def get(self,terminal,session,turns):
  turns=[{k:t[k] for k in ("id","heard","response","local_only","cloud_consent") if k in t} for t in turns]
  key=(terminal,session);cached=self.entries.pop(key,None)
  if cached and cached['last']:
   ids=[t['id'] for t in turns]
   if cached['last'] in ids:
    selected=cached['turns']+turns[ids.index(cached['last'])+1:]
   else:selected=self.compact(turns)
  else:selected=self.compact(turns)
  if len(selected)>24 or sum(len(t['heard'])+len(t['response']) for t in selected)>self.limit:selected=self.compact(turns)
  self.entries[key]={'last':turns[-1]['id'] if turns else None,'turns':selected}
  while len(self.entries)>self.capacity:self.entries.popitem(last=False)
  return [message for turn in selected for message in (
   {'role':'user','content':turn['heard'],'_local_only':turn.get('local_only',not turn.get('cloud_consent',False))},
   {'role':'assistant','content':turn['response'],'_local_only':turn.get('local_only',not turn.get('cloud_consent',False))})]
