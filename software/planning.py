"""Evidence-driven sequence recalculation; navigation never manufactures a result."""
from collections import deque
from workstation import Rejected

class Sequence:
    def __init__(self,steps):
        self.steps=steps;self.revision=0;self.results={};self.skipped=set();self.events=[];self.recommended=next(iter(steps))
        for key,step in steps.items():
            if key in step.requires or any(x not in steps for x in step.requires):raise Rejected('Invalid explicit prerequisites')
        self.incoming={key:[] for key in steps}
        for key,s in steps.items():
            for child in (s.within,s.outside):
                if child is not None:self.incoming[child].append(key)
        self.recalculate(preferred=self.recommended)
    def descendants(self,key):
        seen=set();queue=[key]
        while queue:
            node=queue.pop()
            if node in seen:continue
            seen.add(node);s=self.steps[node]
            queue.extend(x for x in (s.within,s.outside) if x is not None)
            queue.extend(k for k,s in self.steps.items() if node in s.requires)
        return seen
    def available(self,key):
        if key not in self.steps or key in self.skipped:return False
        s=self.steps[key]
        if not all(dep in self.results for dep in s.requires):return False
        incoming=self.incoming[key]
        return not incoming or any(p in self.results and self.next_for(p)==key for p in incoming)
    def next_for(self,key):
        result=self.results.get(key)
        if result is None:return None
        s=self.steps[key]
        return s.within if result['interpretation']=='WITHIN_EXPECTED' else s.outside
    def recalculate(self,preferred=None):
        candidates=[k for k in self.steps if k not in self.results and self.available(k)]
        self.recommended=preferred if preferred in candidates else (candidates[0] if candidates else None)
        return self.recommended
    def record(self,key,entry):
        if entry['interpretation'] not in ('WITHIN_EXPECTED','OUTSIDE_EXPECTED'):return
        self.results[key]={'interpretation':entry['interpretation'],'value':entry['value'],'verification':entry['verification'],'revision':self.revision}
        self.skipped.discard(key);self.revision+=1
        self.recalculate(preferred=self.next_for(key))
    def revise(self,action,key,*,preferred=None):
        if key not in self.steps:raise Rejected('Unknown diagnostic test')
        invalidated=[]
        if action in ('SKIP','RETEST','PREVIOUS','MODIFY'):
            for node in self.descendants(key):
                if node in self.results:invalidated.append(node);del self.results[node]
        if action=='SKIP':self.skipped.add(key)
        elif action in ('RETEST','PREVIOUS','MODIFY'):self.skipped.discard(key)
        self.revision+=1
        recommendation=self.recalculate(preferred=preferred)
        event={'action':action,'step':key,'status':'SKIPPED' if action=='SKIP' else 'PLAN_REVISED','invalidated':sorted(invalidated),
               'plan_revision':self.revision,'recommended':recommendation,'measurement_result_created':False}
        self.events.append(event);return event
    def snapshot(self):
        return {'revision':self.revision,'recommended':self.recommended,'skipped':sorted(self.skipped),
                'tests':[{'id':k,'test_name':s.test_name,'why_this_test':s.why_this_test} for k,s in self.steps.items()],
                'results':dict(self.results),'available':[k for k in self.steps if self.available(k)],
                'alternatives':[{'id':k,'test_name':s.test_name,'why_this_test':s.why_this_test} for k,s in self.steps.items() if k!=self.recommended and k not in self.results and self.available(k)],
                'events':list(self.events)}
