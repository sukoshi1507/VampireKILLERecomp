#!/usr/bin/env python3
"""Essais du menu : choix du niveau et code Konami (lancer depuis la racine, après build.py)."""
import os
import subprocess
os.makedirs('build/run',exist_ok=True)
R='build/VampireKiller_MD_FM.md'
def run(name,menu,frames=2901,game=True,shot=2900,extra=()):
    a=['python3','-I','tools/harness.py',R,f'build/run/{name}','--frames',str(frames),'--mdump','--shot',str(shot)]
    f=20
    for b in menu: a+=['--press',f'{f}:{b}:5']; f+=10
    a+=['--press',f'{f}:start:5']
    t=f-60
    if game: a+=['--press',f'{660+t}:start:10','--press',f'{960+t}:start:10']
    for e in extra: a+=['--press',e]
    a[a.index('--shot')+1]=str(shot)
    subprocess.run(a,check=True,stdout=subprocess.DEVNULL)
    d=open(f'build/run/{name}.msx','rb').read()[-16384:]
    print(f'{name:10} stage D000={d[0x1000]:2} affiche={d[0x411]:02x} etat={d[0]}')
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i',f'build/run/{name}_{shot}.ppm',f'build/run/{name}.png'],check=True)
KONAMI=['up','up','down','down','left','right','left','right','b','a']
run('zero',[])
run('droite3',['right']*3)
run('gauche1',['left'])
run('tour',['right']*19)
run('updown',['down','up'])
run('konami7',['right']*7+KONAMI)
def menu(name,keys):
    a=['python3','-I','tools/harness.py',R,f'build/run/{name}','--frames',str(40+10*len(keys)),'--shot',str(35+10*len(keys))]
    for i,b in enumerate(keys): a+=['--press',f'{20+i*10}:{b}:5']
    subprocess.run(a,check=True,stdout=subprocess.DEVNULL)
    subprocess.run(['ffmpeg','-loglevel','error','-y','-i',f'build/run/{name}_{35+10*len(keys)}.ppm',f'build/run/{name}.png'],check=True)
menu('menu',['right']*12+KONAMI)
subprocess.run('ffmpeg -loglevel error -y -i build/run/menu.png -i build/run/droite3.png -i build/run/gauche1.png -i build/run/konami7.png -filter_complex hstack=4 build/run/sel.png',shell=True,check=True)
