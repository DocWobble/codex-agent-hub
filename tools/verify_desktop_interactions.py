#!/usr/bin/python3
"""Regression: actual tab signals, in-flight navigation, live updates and cross-bus singleton."""
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from hub import desktop
from gi.repository import GLib

report={'pages':[],'errors':[],'heartbeats':0};origin_snapshot=desktop.live_snapshot
def snapshot():
    report['heartbeats']+=1
    return origin_snapshot()
desktop.live_snapshot=snapshot
origin_init=desktop.Window.__init__;origin_render=desktop.Window.render
pages=['overview','models','projects','sessions','digests','events','quotas','sources']
phase='race';index=0;baseline=None;started=time.monotonic();window=None

def finish():
    report['duration_seconds']=round(time.monotonic()-started,3)
    if report['heartbeats']>report['duration_seconds']+5:report['errors'].append('Heartbeat ran faster than the one-second timer')
    Path('evidence/desktop-interaction-regression.json').write_text(json.dumps(report,indent=2))
    for w in window.get_application().get_windows():w.close()
    return False

def singleton(w):
    launcher=str(Path.home()/'.local/bin/codex-hub')
    def run():
        results=[]
        for command in ([launcher,'gui'],[launcher,'gui'],['dbus-run-session','--',launcher,'gui']):
            p=subprocess.run(command,capture_output=True,text=True,timeout=15);results.append({'command':command,'exit':p.returncode,'stderr':p.stderr[-1000:]})
        GLib.idle_add(check,results)
    def check(results):
        report['singleton']={'launches':results,'main_windows':sum(isinstance(x,desktop.Window) for x in w.get_application().get_windows()),'same_main_window':w.get_application().monitor_window is w}
        if any(r['exit']!=0 for r in results) or report['singleton']['main_windows']!=1:report['errors'].append('Singleton check failed')
        w.capture('evidence/desktop-live-fixed.png');finish();return False
    threading.Thread(target=run,daemon=True).start()

def init(w,*args,**kwargs):
    global window
    origin_init(w,*args,**kwargs);window=w
    def race():
        # These are the same clicked signals as a pointer click, while a full-history query is running.
        w.period.set_selected(0)
        w.nav_buttons['sessions'].emit('clicked');w.nav_buttons['digests'].emit('clicked')
        return False
    GLib.timeout_add(50,race)
    def watchdog():
        if not w.is_closed:
            report['errors'].append('Timed out: '+w.status.get_text());finish()
        return False
    GLib.timeout_add_seconds(100,watchdog)

def render(w,r):
    global phase,index,baseline
    origin_render(w,r)
    if r['area']!=w.area:return False
    if phase=='race':
        if r['area']!='digests':return False
        report['rapid_navigation']={'result':r['area'],'heading':w.title.get_text(),'generation':w.generation,'seconds':round(time.monotonic()-started,3)}
        phase='pages';GLib.timeout_add(400,lambda:(w.nav_buttons[pages[index]].emit('clicked'),False)[1]);return False
    if phase=='pages':
        expected=pages[index]
        if r['area']!=expected:return False
        row={'area':r['area'],'heading':w.title.get_text(),'selected_tab':next(k for k,b in w.nav_buttons.items() if b.get_active()),'chart_visible':w.chart.get_visible(),'rows':len(r['rows']),'count':r['count']}
        report['pages'].append(row)
        if row['selected_tab']!=expected or row['chart_visible']!=(expected=='overview'):report['errors'].append('Wrong tab/layout: '+expected)
        if expected=='models':
            GLib.timeout_add(200,w.capture,'evidence/desktop-models-fixed.png')
        index+=1
        if index<len(pages):GLib.timeout_add(400,lambda:(w.nav_buttons[pages[index]].emit('clicked'),False)[1])
        else:
            phase='live_baseline'
            def live():w.period.set_selected(3);w.nav_buttons['overview'].emit('clicked');return False
            GLib.idle_add(live)
    elif phase=='live_baseline':
        if r['area']=='overview' and r['filters'].get('since')=='1h':
            baseline={'requests':r['totals']['requests'],'events':r['totals']['events'],'at':time.monotonic()};phase='live_wait'
            print('WAITING FOR LIVE UPDATE',baseline,flush=True)
    elif phase=='live_wait':
        if r['totals']['requests']>baseline['requests']:
            report['live_update']={'before_requests':baseline['requests'],'after_requests':r['totals']['requests'],'before_events':baseline['events'],'after_events':r['totals']['events'],'seconds':round(time.monotonic()-baseline['at'],3),'status':w.live_status.get_text(),'manual_refresh':False}
            phase='singleton';singleton(w)
    return False

desktop.Window.__init__=init;desktop.Window.render=render
desktop.launch()
if report['errors']:raise SystemExit('; '.join(report['errors']))
if 'singleton' not in report:
    Path('evidence/desktop-interaction-incomplete.json').write_text(json.dumps(report,indent=2))
    raise SystemExit('Desktop interaction check ended before singleton validation')
print(json.dumps(report,indent=2))
