#!/usr/bin/python3
"""Exercise real GTK pages and source/spike drill-down against the populated archive."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from hub import desktop
from gi.repository import GLib

pages=['overview','models','projects','sessions','digests','events','quotas','sources']
report=[];original=desktop.Window.render

def render(self,result):
    original(self,result)
    if self.area!=result['area']:return False
    report.append({'area':self.area,'count':result['count'],'rendered_rows':len(result['rows']),'totals':result['totals']})
    index=len(report)
    if index<len(pages):
        self.area=pages[index];GLib.idle_add(self.load)
    elif index==len(pages):
        self.area='events'
        if result['hourly']:GLib.idle_add(lambda:(self.select_hour(result['hourly'][-1]['hour']),False)[1])
    else:
        report[-1]['spike_filters']=self.filters
        if result['rows']:
            self.inspect(None,result['rows'][0]);report[-1]['evidence_window_opened']=len(self.get_application().get_windows())>1
        self.settings();report[-1]['settings_window_opened']=len(self.get_application().get_windows())>2
        Path('evidence/desktop-pages.json').write_text(json.dumps(report,indent=2))
        def finish():
            for w in self.get_application().get_windows():w.close()
            return False
        GLib.timeout_add_seconds(2,finish)
    return False

desktop.Window.render=render
desktop.launch()
