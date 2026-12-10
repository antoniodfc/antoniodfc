#!/usr/bin/env python3
"""Render a self-contained terminal profile SVG. Standard library only."""
import argparse, json, os, urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
CONFIG = json.loads((ROOT / 'profile.json').read_text())

def fetch(path, token):
    headers = {'Accept':'application/vnd.github+json','User-Agent':'terminal-profile-readme'}
    if token: headers['Authorization'] = f'Bearer {token}'
    with urllib.request.urlopen(urllib.request.Request('https://api.github.com'+path, headers=headers), timeout=30) as r:
        return json.load(r)

def public_stats(user):
    token = os.environ.get('GITHUB_TOKEN', '')
    profile = fetch(f'/users/{user}', token)
    repos = []
    for page in range(1, 1001):
        batch = fetch(f'/users/{user}/repos?type=owner&per_page=100&page={page}', token)
        repos.extend(r for r in batch if not r.get('private') and r.get('owner',{}).get('login','').lower() == user.lower())
        if len(batch) < 100: break
    else: raise RuntimeError('Repository pagination limit exceeded')
    return {'Repositories': str(profile['public_repos']), 'Stars received': str(sum(r['stargazers_count'] for r in repos)), 'Followers': str(profile['followers'])}

def render(user, stats):
    portrait = (ROOT / 'assets/portrait.txt').read_text().splitlines()
    W,H=1440,810
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-labelledby="title desc">', '<title id="title">Antonio Da Fonseca Correia — terminal profile</title>', '<desc id="desc">ASCII portrait and cloud engineering profile with public GitHub metrics.</desc>', '<rect width="1440" height="810" rx="8" fill="#202428"/>', '<g font-family="DejaVu Sans Mono, Consolas, Liberation Mono, monospace" font-size="19" xml:space="preserve">']
    def txt(x,y,s,color='#c5cbd0',size=None,anchor=None):
        extra=(f' font-size="{size}"' if size else '')+(f' text-anchor="{anchor}"' if anchor else '')
        parts.append(f'<text x="{x}" y="{y}" fill="{color}"{extra}>{escape(str(s))}</text>')
    for i,line in enumerate(portrait):
        # Explicit x offset: SVG renderers may collapse leading whitespace.
        leading = len(line) - len(line.lstrip(' '))
        txt(round(18 + leading * 4.365, 3), 15+i*7.7, line.lstrip(' ').replace(' ', '\u00a0'), '#d7dce0', 7.25)
    x=640; right=1410; y=42; line_h=28
    def heading(s):
        nonlocal y
        txt(x,y,s,'#d7dce0'); start=x+len(s)*11.5+14
        parts.append(f'<path d="M {start} {y-6} H {right}" stroke="#626b73" stroke-width="1" stroke-dasharray="3 3"/>'); y+=line_h
    def row(k,v):
        nonlocal y
        txt(x,y,k+':','#d4a579'); txt(right,y,v,'#a8c9df',anchor='end')
        start=x+(len(k)+1)*11.45+12; end=right-len(v)*11.45-12
        if end>start: parts.append(f'<path d="M {start} {y-4} H {end}" stroke="#58616a" stroke-width="2" stroke-linecap="round" stroke-dasharray="1 10"/>')
        y+=line_h
    heading(user+'@cloud')
    for idx, section in enumerate(CONFIG['sections']):
        if idx: y+=9; heading(section['title'])
        for k,v in section['rows']: row(k,v)
    y+=9; heading('GitHub Stats / public')
    for k,v in stats.items(): row(k,v)
    parts.append('</g></svg>')
    (ROOT/'assets/profile.svg').write_text('\n'.join(parts)+'\n')

if __name__ == '__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--offline',action='store_true'); args=parser.parse_args()
    user=os.environ.get('PROFILE_USER') or CONFIG['username']
    stats={k:'pending' for k in ('Repositories','Stars received','Followers')} if args.offline else public_stats(user)
    render(user,stats)
