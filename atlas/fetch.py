#!/usr/bin/env python3
"""Reads the public contribution year of one GitHub user into atlas/data.json.

  GH_TOKEN=... python3 atlas/fetch.py lekhanpro

Asks GitHub's GraphQL API first (the token of a GitHub Action is enough, it only reads public
data). If that fails, the counts come from the public contributions page, which needs no token,
and the days of each project stay as they were. The file is written only when a star or a project
day changed, and never when the answer looks broken: then the script stops with an error and the
last good picture stays. Standard library only.
"""
import datetime as dt, json, os, re, sys, time, urllib.request
HERE=os.path.dirname(os.path.abspath(__file__)); FILE=os.path.join(HERE,'data.json')
IST=dt.timezone(dt.timedelta(hours=5,minutes=30))
YEAR='''query($login:String!){user(login:$login){id contributionsCollection{
 contributionCalendar{weeks{contributionDays{date contributionCount}}}
 commitContributionsByRepository(maxRepositories:100){repository{nameWithOwner}contributions(first:100){nodes{occurredAt}}}
 pullRequestContributionsByRepository(maxRepositories:100){repository{nameWithOwner}contributions(first:100){nodes{occurredAt}}}}}}'''
WORK='''query($owner:String!,$name:String!,$id:ID!,$since:GitTimestamp!){repository(owner:$owner,name:$name){
 refs(refPrefix:"refs/heads/",first:50){nodes{target{...on Commit{history(first:100,since:$since,author:{id:$id}){nodes{author{date}}}}}}}}}'''

def get(url,body=None,head=None):
    for wait in (3,15,0):
        try:
            q=urllib.request.Request(url,data=body,headers={'User-Agent':'star-atlas',**(head or {})})
            with urllib.request.urlopen(q,timeout=40) as r: return r.read().decode()
        except OSError as e:
            if not wait: raise
            print('waiting:',e,file=sys.stderr); time.sleep(wait)

def ask(query,**v):
    a=json.loads(get('https://api.github.com/graphql',json.dumps({'query':query,'variables':v}).encode(),{'Authorization':'Bearer '+os.environ['GH_TOKEN']}))
    if a.get('errors') or not a.get('data'): raise RuntimeError(f"GraphQL: {a.get('errors') or a}")
    return a['data']

def commit_day(s):
    """commit contributions are stamped with midnight in some time zone; find the day that is meant"""
    t=dt.datetime.fromisoformat(s.replace('Z','+00:00')); return str((t+dt.timedelta(hours=12) if t.hour>=12 else t).date())
def day_here(s): return str(dt.datetime.fromisoformat(s.replace('Z','+00:00')).astimezone(IST).date())

def from_api(login,repos):
    u=ask(YEAR,login=login)['user']; c=u['contributionsCollection']
    days={d['date']:d['contributionCount'] for w in c['contributionCalendar']['weeks'] for d in w['contributionDays']}
    work={r:set() for r in repos}
    for field,when in (('commitContributionsByRepository',commit_day),('pullRequestContributionsByRepository',day_here)):
        for r in c[field]:
            owner,name=r['repository']['nameWithOwner'].split('/')
            if owner==login and name in work: work[name]|={when(n['occurredAt']) for n in r['contributions']['nodes']}
    for r in repos:     # commits on other branches do not count for the calendar, but they are his work on the project
        try: refs=ask(WORK,owner=login,name=r,id=u['id'],since=min(days)+'T00:00:00Z')['repository']['refs']['nodes']
        except Exception as e: print(f'branches of {r} not read: {e}',file=sys.stderr); raise
        work[r]|={n['author']['date'][:10] for b in refs for n in b['target'].get('history',{}).get('nodes',[])}
    return days,work

def from_page(login):
    h=get(f'https://github.com/users/{login}/contributions',head={'X-Requested-With':'XMLHttpRequest'})
    cell=dict(re.findall(r'data-date="([\d-]+)"[^>]*?id="([\w-]+)"',h)); tip=dict(re.findall(r'<tool-tip[^>]*?for="([\w-]+)"[^>]*>\s*([^<]*)<',h))
    def n(t):
        if t.startswith('No contributions'): return 0
        return int(re.match(r'([\d,]+) contribution',t).group(1).replace(',',''))
    return {d:n(tip[i]) for d,i in cell.items()}

def main():
    login=sys.argv[1]; old=json.load(open(FILE)) if os.path.exists(FILE) else {'stars':{},'work':{}}
    repos=[p['repo'] for p in json.load(open(os.path.join(HERE,'projects.json')))]
    try:
        if not os.environ.get('GH_TOKEN'): raise RuntimeError('no GH_TOKEN')
        days,work=from_api(login,repos); source='GraphQL API'
    except Exception as e:
        print(f'API not used ({e}); reading the public page',file=sys.stderr)
        days=from_page(login); work={r:set(old['work'].get(r,[])) for r in repos}; source='public page'
    last=max(days); first=str(dt.date.fromisoformat(last)-dt.timedelta(days=364))
    stars={d:n for d,n in sorted(days.items()) if n and d>=first}
    total=sum(stars.values()); before=sum(old['stars'].values())
    if len(days)<360 or not stars or total<before*.5: sys.exit(f'The answer looks broken: {len(days)} days, {total} contributions, {before} before. Nothing changed.')
    if abs((dt.datetime.now(IST).date()-dt.date.fromisoformat(last)).days)>2: sys.exit(f'The answer is old: last day {last}. Nothing changed.')
    work={r:sorted(d for d in work[r] if d in stars) for r in repos}
    if stars==old['stars'] and work==old['work']: print(f'No change ({source}).'); return
    with open(FILE+'.new','w') as f: json.dump({'to':last,'stars':stars,'work':work},f,indent=0); f.write('\n')
    os.replace(FILE+'.new',FILE); print(f'{len(stars)} stars, {total} contributions up to {last} ({source}).')
if __name__=='__main__': main()
