"""GTK4/Adwaita native desktop. Collection lifetime is independent of this process."""
import json
import math
import time
import sqlite3
import datetime as dt
import threading
from pathlib import Path
import gi
gi.require_version('Gtk','4.0')
gi.require_version('Adw','1')
from gi.repository import Gtk,Adw,Gio,GLib,Gdk
from .query import query,record,health,METRICS
from .store import STATE,dumps

CSS='''
window {background:#10171d;color:#dce6eb;font-family:"Noto Sans";font-size:12px;}
headerbar {background:#172129;border-bottom:1px solid #30404b;}
.sidebar {background:#141e26;border-right:1px solid #30404b;padding:16px;}
.brand {font-family:serif;font-size:25px;color:#f1f6f8;font-weight:bold;}
.eyebrow {font-size:10px;letter-spacing:2px;color:#79b5c2;}
.nav {padding:10px 14px;border-radius:6px;}
.nav:checked {background:#263e47;color:#8cddd3;}
.content {padding:18px;background:#10171d;}
.title {font-family:serif;font-size:30px;font-weight:bold;}
.subtitle {color:#8fa7b4;font-size:12px;}
.card {background:#19262f;border:1px solid #2b404d;border-radius:9px;padding:12px;}
.number {font-size:25px;font-family:monospace;color:#a6e7dd;font-weight:bold;}
.tablehead {color:#8fa7b4;font-size:11px;letter-spacing:1px;padding:8px;}
.row {padding:9px;border-bottom:1px solid #243540;}
.row:hover {background:#243a46;}
.mono {font-family:monospace;font-size:11px;}
button {border-radius:6px;background-image:none;background-color:#253944;color:#e0edf2;border:1px solid #385361;box-shadow:none;} button:hover {background-color:#304c5a;} button:disabled {color:#8296a0;background-color:#1b2a33;} list, row, viewport {background:transparent;} entry {background:#17262f;border:1px solid #334c5b;}
.status {color:#81c8ba;font-size:11px;}
textview,textview text {background:#15212a;color:#d6e2e9;font-family:monospace;font-size:12px;}
'''

def label(text='',css=None,x=0):
    w=Gtk.Label(label=str(text),xalign=x)
    if css:w.add_css_class(css)
    return w

def pretty(n):
    if n is None:return 'Unknown'
    if isinstance(n,float):return f'{n:,.2f}'
    return f'{n:,}'

class Chart(Gtk.DrawingArea):
    def __init__(self,on_select):
        super().__init__();self.data=[];self.metric='input';self.on_select=on_select;self.set_content_height(135);self.set_hexpand(True);self.set_draw_func(self.draw)
        click=Gtk.GestureClick.new();click.connect('released',self.click);self.add_controller(click)
    def click(self,g,n,x,y):
        if self.data:
            i=min(len(self.data)-1,max(0,int((x-10)/max(1,self.get_width()-20)*len(self.data))));self.on_select(self.data[i]['hour'])
    def draw(self,w,cr,width,height):
        cr.set_source_rgb(.09,.145,.18);cr.paint()
        data=self.data[-120:];self.data=data
        if not data:return
        values=[r.get(self.metric) or 0 for r in data];mx=max(values) or 1;bw=(width-20)/len(values)
        for i,v in enumerate(values):
            cr.set_source_rgb(.36,.76,.71);cr.rectangle(10+i*bw,height-28-(height-45)*v/mx,max(1,bw-2),(height-45)*v/mx);cr.fill()
        cr.set_source_rgb(.55,.67,.73);cr.select_font_face('monospace');cr.set_font_size(10);cr.move_to(10,height-9);cr.show_text(data[0]['hour'][:16]+' UTC');cr.move_to(max(180,width-180),height-9);cr.show_text(data[-1]['hour'][:16]+' UTC')

PAGES={
 'overview':('Activity overview','Live request completions, token usage and recorded activity.'),
 'models':('Model × effort','Compare request accounting and direct verification-command exits by effective model and effort.'),
 'projects':('Projects','Browse starting projects and related worktrees. Select a project to see its sessions.'),
 'sessions':('Sessions & agents','Session history and agent lineage. Select a session to inspect its events.'),
 'digests':('Factual digests','Accepted whole-turn records and optional factual tags, retained through audit rotation.'),
 'events':('Source explorer','Chronological events with exact archived source references. Select a row to inspect.'),
 'quotas':('Plus windows','Recorded primary and secondary utilization snapshots; independent of token totals.'),
 'sources':('Collection health','Source coverage, parser issues and original-file preservation status.'),
}

def live_snapshot():
    # Read-only, constant-size heartbeat. No historical totals or source-file scans.
    c=sqlite3.connect('file:'+str(STATE/'history.sqlite')+'?mode=ro',uri=True,timeout=1)
    try:
        meta=dict(c.execute("SELECT key,value FROM meta WHERE key IN ('last_collection','collection_seconds')"))
        version=tuple(c.execute("SELECT (SELECT max(rowid) FROM events),(SELECT max(rowid) FROM requests),(SELECT max(ts) FROM digests),(SELECT value FROM meta WHERE key='classification_updated_at')").fetchone())
        row=c.execute('SELECT ts FROM events ORDER BY ts DESC LIMIT 1').fetchone()
        return {'meta':meta,'version':version,'latest_event':row[0] if row else None}
    finally:c.close()

class Window(Adw.ApplicationWindow):
    def __init__(self,app,smoke=None):
        super().__init__(application=app,title='Codex Agent Hub');self.set_default_size(1380,900);self.area='overview';self.filters={};self.busy=False;self.result=None;self.smoke=smoke;self.smoke_path=smoke;self.offset=0;self.pending=False;self.updating=False;self.generation=0;self.cancel=None;self.is_closed=False;self.heartbeat_busy=False;self.live_version=None;self.rendered_version=None;self.last_query_started=0;self.nav_buttons={}
        outer=Gtk.Box(orientation=Gtk.Orientation.VERTICAL);self.set_content(outer)
        header=Adw.HeaderBar();header.set_title_widget(label('CODEX  /  AGENT HUB','eyebrow'));outer.append(header)
        body=Gtk.Box();outer.append(body);body.set_vexpand(True)
        side=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=7);side.set_size_request(205,-1);side.add_css_class('sidebar');body.append(side)
        side.append(label('Codex Hub','brand'));side.append(label('LOCAL OBSERVATORY','eyebrow'));side.append(Gtk.Separator(margin_top=16,margin_bottom=16))
        group=None
        for name,title in [('overview','Activity overview'),('models','Model × effort'),('projects','Projects'),('sessions','Sessions & agents'),('digests','Factual digests'),('events','Source explorer'),('quotas','Plus windows'),('sources','Collection health')]:
            b=Gtk.ToggleButton(label=title);b.add_css_class('nav')
            if group:b.set_group(group)
            else:group=b;b.set_active(True)
            b.connect('toggled',self.navigate,name);side.append(b);self.nav_buttons[name]=b
        spacer=Gtk.Box();spacer.set_vexpand(True);side.append(spacer);side.append(label('PRIVATE · OFFLINE','eyebrow'));side.append(label('No monitoring inference','subtitle'));side.append(label('Archive independent of window','subtitle'))
        content=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12);content.add_css_class('content');content.set_hexpand(True);body.append(content)
        heading=Gtk.Box(spacing=15);self.title=label('Activity overview','title');self.title.set_hexpand(True);heading.append(self.title);self.refresh=Gtk.Button(label='Refresh');self.refresh.connect('clicked',lambda *_:self.load());heading.append(self.refresh)
        settings=Gtk.Button(label='Settings');settings.connect('clicked',self.settings);heading.append(settings)
        export=Gtk.Button(label='Save selection');export.connect('clicked',self.export);heading.append(export);content.append(heading)
        self.description=label(PAGES['overview'][1],'subtitle');self.description.set_wrap(True);content.append(self.description)
        self.live_status=label('Connecting to collector…','status');self.live_status.set_wrap(True);content.append(self.live_status)
        bar=Gtk.Box(spacing=8)
        self.period=Gtk.DropDown.new_from_strings(['All history','Last minute','Last 5 minutes','Last hour','Last day','Last week','Custom dates']);self.period.set_selected(3);self.period.connect('notify::selected',lambda *_:None if self.updating else self.load());bar.append(self.period)
        self.project=Gtk.Entry(placeholder_text='Starting project / worktree');self.project.set_hexpand(True);bar.append(self.project)
        self.search=Gtk.Entry(placeholder_text='Search recorded text');self.search.set_hexpand(True);bar.append(self.search)
        apply=Gtk.Button(label='Apply filters');apply.connect('clicked',lambda *_:self.load());bar.append(apply);content.append(bar)
        advanced=Gtk.Expander(label='Scope & attribution filters');grid=Gtk.Grid(column_spacing=10,row_spacing=8);self.entries={}
        for i,(key,title) in enumerate([('path','Affected path'),('session','Session'),('model','Effective model'),('effort','Effort'),('action','Action'),('tool','Tool / plugin'),('since','From (ISO date)'),('until','Until (exclusive)'),('turn','Turn'),('lineage','Root + descendants'),('tag','Semantic tags, comma-separated'),('profile','Profile'),('role','Agent role')]):
            e=Gtk.Entry(placeholder_text=title);e.set_hexpand(True);e.connect('activate',lambda *_:self.load());self.entries[key]=e;grid.attach(e,i%4,i//4,1,1)
        advanced.set_child(grid);content.append(advanced)
        for e in (self.project,self.search):e.connect('activate',lambda *_:self.load())
        cards=Gtk.Box(spacing=12);self.cards={}
        for key,title in [('input','INPUT TOKENS'),('cached','CACHED INPUT'),('output','OUTPUT TOKENS'),('requests','REQUEST OBSERVATIONS'),('sessions','SESSIONS')]:
            box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=8);box.add_css_class('card');box.set_hexpand(True);box.append(label(title,'eyebrow'));value=label('—','number');box.append(value);self.cards[key]=value;cards.append(box)
        content.append(cards);self.cards_box=cards
        ch=Gtk.Box(spacing=15);ch.append(label('LATEST 120 RECORDED HOURLY BUCKETS / UTC','eyebrow'));ch.append(label('Select a bar to inspect its source interval','subtitle'))
        self.metric=Gtk.DropDown.new_from_strings(['Input tokens','Output tokens','Requests']);self.metric.connect('notify::selected',self.metric_changed);ch.append(self.metric);content.append(ch)
        self.chart=Chart(self.select_hour);content.append(self.chart);self.chart_heading=ch
        self.status=label('Opening private archive…','status');self.status.set_wrap(True);content.append(self.status)
        scroll=Gtk.ScrolledWindow();scroll.set_vexpand(True);self.rows=Gtk.ListBox();self.rows.set_selection_mode(Gtk.SelectionMode.NONE);scroll.set_child(self.rows);content.append(scroll)
        pager=Gtk.Box(spacing=12);prev=Gtk.Button(label='← Previous');prev.connect('clicked',lambda *_:self.page(-50));pager.append(prev);nxt=Gtk.Button(label='Next 50 →');nxt.connect('clicked',lambda *_:self.page(50));pager.append(nxt);self.page_label=label('','subtitle');self.page_label.set_wrap(True);self.page_label.set_hexpand(True);self.page_label.set_max_width_chars(100);pager.append(self.page_label);content.append(pager)
        self.connect('close-request',self.closed);self.timer=GLib.timeout_add_seconds(1,self.tick);GLib.idle_add(lambda:(self.tick(),False)[1]);GLib.idle_add(self.load)
    def closed(self,*_):
        self.is_closed=True
        if self.cancel:self.cancel.set()
        if self.timer:GLib.source_remove(self.timer);self.timer=None
        if getattr(self.get_application(),'monitor_window',None) is self:self.get_application().monitor_window=None
        if self.smoke_path:Path(self.smoke_path+'.closed').write_text(dt.datetime.now(dt.timezone.utc).isoformat())
        return False
    def page(self,delta):self.offset=max(0,self.offset+delta);self.load(reset=False)
    def navigate(self,b,area):
        if b.get_active() and hasattr(self,'title'):self.show_page(area)
    def show_page(self,area):
        self.area=area;self.offset=0;self.title.set_text(PAGES[area][0]);self.description.set_text(PAGES[area][1])
        self.cards_box.set_visible(area in ('overview','models','projects','sessions'))
        self.chart.set_visible(area=='overview');self.chart_heading.set_visible(area=='overview')
        if not self.nav_buttons[area].get_active():
            self.nav_buttons[area].set_active(True);return
        self.load()
    def metric_changed(self,*_):
        if hasattr(self,'chart'):self.chart.metric=['input','output','requests'][self.metric.get_selected()];self.chart.queue_draw()
    def tick(self):
        if self.is_closed:return False
        if not self.heartbeat_busy:
            self.heartbeat_busy=True
            def worker():
                try:GLib.idle_add(self.update_live,live_snapshot(),None)
                except Exception as e:GLib.idle_add(self.update_live,None,str(e))
            threading.Thread(target=worker,daemon=True).start()
        return True
    def update_live(self,snapshot,error):
        self.heartbeat_busy=False
        if self.is_closed:return False
        if error:self.live_status.set_text('Collector connection unavailable: '+error);return False
        self.live_version=snapshot['version'];stamp=snapshot['meta'].get('last_collection')
        age=(dt.datetime.now(dt.timezone.utc)-dt.datetime.fromisoformat(stamp.replace('Z','+00:00'))).total_seconds() if stamp else None
        state='LIVE' if age is not None and age<12 else 'COLLECTOR STALE'
        self.live_status.set_text(f"{state} · checked {max(0,int(age)) if age is not None else '?'}s ago · latest recorded event {snapshot['latest_event'] or 'none'} · usage updates at request completion")
        delay=5 if self.period.get_selected()==0 else 1
        if not self.busy and self.live_version!=self.rendered_version and time.monotonic()-self.last_query_started>=delay:self.load(reset=False)
        return False
    def load(self,*_,reset=True):
        if self.is_closed:return False
        if self.cancel:self.cancel.set()
        self.cancel=threading.Event();cancel=self.cancel;self.generation+=1;generation=self.generation
        self.busy=True;self.last_query_started=time.monotonic()
        if reset:self.offset=0
        f={k:e.get_text().strip() for k,e in self.entries.items() if e.get_text().strip()}
        if self.project.get_text():f['project']=self.project.get_text().strip()
        if self.search.get_text():f['q']=self.search.get_text().strip()
        period=self.period.get_selected()
        if period in range(1,6):f['since']=['1m','5m','1h','1d','1w'][period-1]
        self.filters=f;self.status.set_text('Loading '+PAGES[self.area][0]+'…');self.refresh.set_sensitive(True)
        area=self.area;offset=self.offset;version=self.live_version
        # Clear stale content when changing views, rather than leaving another tab's rows visible.
        if self.result and (self.result['area']!=area or self.result['filters']!=f):
            while self.rows.get_first_child():self.rows.remove(self.rows.get_first_child())
        def worker():
            try:
                r=query(f,area,50,offset,save=False,cancel=cancel)
                if not cancel.is_set():GLib.idle_add(self.deliver,generation,version,r)
            except Exception as e:
                if not cancel.is_set():GLib.idle_add(self.failed,str(e),generation)
        threading.Thread(target=worker,daemon=True).start();return False
    def failed(self,error,generation=None):
        if self.is_closed or (generation is not None and generation!=self.generation):return False
        self.busy=False;self.rendered_version=self.live_version;self.refresh.set_sensitive(True);self.status.set_text('Query error: '+error);return False
    def deliver(self,generation,version,r):
        if self.is_closed or generation!=self.generation:return False
        self.rendered_version=version
        try:return self.render(r)
        except Exception as e:return self.failed(str(e),generation)
    def render(self,r):
        if r['area']!=self.area:
            self.busy=False;return False
        self.result=r;self.busy=False;self.refresh.set_sensitive(True)
        for k,w in self.cards.items():w.set_text(pretty(r['totals'].get(k)))
        self.chart.data=r['hourly'];self.chart.queue_draw();cov=r['coverage'];meta=cov['meta']
        self.status.set_text(f"Updated {meta.get('last_collection','not yet collected')} · classifier v{meta.get('classifier_version','1')} · {cov['sources']} sources · {len(cov['issues'])} source issues · {cov['unknown_model_requests']} unknown settings · {cov['legacy_estimated_requests']} legacy delta observations")
        while self.rows.get_first_child():self.rows.remove(self.rows.get_first_child())
        for row in r['rows']:
            b=Gtk.Button();box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=4);box.add_css_class('row');b.set_child(box);b.set_has_frame(False)
            if self.area=='models':
                main=f"{row.get('model') or 'Unknown model'}  /  {row.get('effort') or 'unknown effort'}";detail=f"{pretty(row['requests'])} observations ({pretty(row['authoritative_requests'])} response IDs / {pretty(row['legacy_observations'])} legacy) · {pretty(row['input'])} input · {pretty(row['cached'])} cached · {pretty(row['output'])} output · {row['sessions']} sessions · Test exits nonzero {row['failed_tests']} / zero {row['passed_tests']} · Failures/M input {pretty(row['failed_tests_per_million_input'])}"
            elif self.area=='digests':main=row['summary'];detail=f"{row['ts']}  ·  {row['workspace']}  ·  {row['session']} / {row['turn']}  ·  tags: {row['tags']}"
            elif self.area=='quotas':
                q=json.loads(row['raw']);main=f"{q.get('plan_type','Unknown plan')}  /  {row['limit_id']}  ·  {row['ts']}";detail=' · '.join(f"{k}: {v.get('used_percent')}% / {v.get('window_minutes')} min / reset {v.get('resets_at')}" for k,v in q.items() if k in ('primary','secondary') and v)+f" · Profile {row['profile']} · Account {row['account']}"
            elif self.area=='sources':main=row['path'];detail=f"{row['kind']} · {row['status']} · {pretty(row['size'])} source bytes · {row['error'] or 'preserved'}"
            elif self.area=='sessions':main=row.get('title') or row['session'];detail=f"{row['cwd']} · {row['role']} · {row['events']} events · {pretty(row['input'])} input · {row['first_event']} → {row['last_event']}"
            elif self.area=='projects':main=row['cwd'] or 'Unknown starting directory';detail=f"{row['sessions']} sessions · {pretty(row['events'])} events · {row['first_event']} → {row['last_event']}"
            else:main=f"{row['action']}  ·  {row['tool'] or row['kind']}  ·  {row['outcome'] or 'result not recorded'}";detail=f"{row['ts']}  ·  {row['cwd']}  ·  {row['model'] or '?'} / {row['effort'] or '?'}  ·  {row['session']}"
            a=label(main);a.set_wrap(True);a.set_max_width_chars(110);box.append(a);d=label(detail,'mono');d.set_wrap(True);d.set_max_width_chars(145);box.append(d)
            b.connect('clicked',self.inspect,row);self.rows.append(b)
        self.page_label.set_text(f"{self.offset+1 if r['count'] else 0}–{min(self.offset+50,r['count'])} of {r['count']:,} · Test exits nonzero {r['totals']['failed_tests']} / zero {r['totals']['passed_tests']} · Unknown test exits {r['totals'].get('unknown_test_outcomes',0)} · Unscoped commands {r['totals'].get('unscoped_verification_commands',0)} · Failures/M input: {pretty(r['totals']['failed_tests_per_million_input'])}")
        if self.smoke:
            Path(self.smoke).write_text(dumps({'populated':True,'area':self.area,'classifier_version':r.get('classifier_version'),'filters':r['filters'],'totals':r['totals'],'visible_rows':len(r['rows']),'application_id':'group.alnitak.CodexHub'}))
            # Exercise real drill-down widget creation; snapshot is saved as a render node.
            GLib.timeout_add(500,self.capture,self.smoke+'.png')
            if r['rows']:self.inspect(None,r['rows'][0])
            GLib.timeout_add_seconds(3,lambda:(self.close(),False)[1]);self.smoke=None
        return False
    def select_hour(self,hour):
        import datetime as dt
        self.updating=True;self.period.set_selected(6);self.entries['since'].set_text(hour);self.entries['until'].set_text((dt.datetime.fromisoformat(hour.replace('Z','+00:00'))+dt.timedelta(hours=1)).isoformat());self.updating=False;self.show_page('events')
    def inspect(self,b,row):
        if self.area=='models':
            self.entries['model'].set_text(row.get('model') or '');self.entries['effort'].set_text(row.get('effort') or '');self.show_page('events');return
        if self.area=='projects':self.project.set_text(row['cwd'] or '');self.show_page('sessions');return
        if self.area=='sessions':self.entries['session'].set_text(row['session']);self.show_page('events');return
        data=record(row['id']) if row.get('id') else row
        if self.area=='sources':
            from .store import connect
            c=connect();data=dict(row);data['archived_auxiliary_examples']=[dict(r) for r in c.execute('SELECT id,table_name,length(raw) archived_characters FROM projections WHERE source=? LIMIT 20',(row['path'],))];c.close()
        dialog=Adw.Window(application=self.get_application(),title='Source evidence',transient_for=self,modal=False,default_width=950,default_height=650)
        box=Gtk.Box(orientation=Gtk.Orientation.VERTICAL,spacing=12,margin_start=20,margin_end=20,margin_top=20,margin_bottom=20);dialog.set_content(box)
        box.append(label('Preserved source evidence','title'));box.append(label('Private contents · explicit inspection · exact original reference retained','subtitle'))
        text=json.dumps(data,indent=2,ensure_ascii=False);scroll=Gtk.ScrolledWindow();scroll.set_vexpand(True);view=Gtk.TextView(editable=False,monospace=True,wrap_mode=Gtk.WrapMode.WORD_CHAR);view.get_buffer().set_text(text[:100000]);scroll.set_child(view);box.append(scroll)
        if len(text)>100000:box.append(label('Preview capped at 100,000 characters. Use CLI record --raw for complete export.','subtitle'))
        close=Gtk.Button(label='Close evidence');close.connect('clicked',lambda *_:dialog.close());box.append(close);dialog.present()
        if self.smoke:GLib.timeout_add_seconds(2,lambda:(dialog.close(),False)[1])
    def capture(self,path):
        try:
            paintable=Gtk.WidgetPaintable.new(self.get_content());snapshot=Gtk.Snapshot.new();paintable.snapshot(snapshot,self.get_width(),self.get_height());node=snapshot.to_node();
            from gi.repository import Graphene
            viewport=Graphene.Rect().init(0,0,self.get_width(),self.get_height())
            texture=self.get_native().get_renderer().render_texture(node,viewport);texture.save_to_png(path)
        except Exception as e:Path(path+'.error').write_text(str(e))
        return False

    def settings(self,*_):
        dialog=Adw.PreferencesWindow(application=self.get_application(),title='Collection settings',transient_for=self,default_width=650,default_height=500)
        page=Adw.PreferencesPage();dialog.add(page);group=Adw.PreferencesGroup(title='Private local collection',description='Closing this application does not stop the user service. No network listener or model calls.');page.add(group)
        switch=Adw.SwitchRow(title='Open for interactive root activity',subtitle='One reusable window; children and guardian reviews are excluded')
        switch.set_active((STATE/'auto-window.enabled').exists())
        def toggle(row,*_):
            marker=STATE/'auto-window.enabled'
            if row.get_active():marker.write_text('Enabled from desktop settings')
            else:marker.unlink(missing_ok=True)
        switch.connect('notify::active',toggle);group.add(switch)
        row=Adw.ActionRow(title='Archive location',subtitle=str(STATE));group.add(row)
        from .collect import profiles
        row=Adw.ActionRow(title='Source profiles',subtitle=' · '.join(str(p) for p in profiles()));group.add(row)
        row=Adw.ActionRow(title='Additional profiles',subtitle='Edit profiles.json in the archive directory; restart the collector.');group.add(row)
        row=Adw.ActionRow(title='Backup / uninstall',subtitle='codex-hub archive backup --to PATH · python3 install.py --uninstall');group.add(row)
        row=Adw.ActionRow(title='Accounting',subtitle='Reasoning is a reported output subset. Legacy deltas are labeled; Plus percentages are independent snapshots.');group.add(row)
        dialog.present()

    def export(self,*_):
        r=query(self.filters,self.area,12,self.offset);self.status.set_text(f"Saved {r['count']} records: {r['saved']} · CLI: codex-hub results {r['query_id']}")

def launch(smoke=None):
    from .lifecycle import acquire_window_lock
    lock=acquire_window_lock()
    if lock is None:
        # Forward without initializing GTK or claiming the app name on another bus.
        # The file lock enforces one monitor even across separate D-Bus sessions.
        try:
            bus=Gio.bus_get_sync(Gio.BusType.SESSION,None)
            bus.call_sync('group.alnitak.CodexHub','/group/alnitak/CodexHub',
                          'org.freedesktop.Application','Activate',GLib.Variant('(a{sv})',({},)),
                          None,Gio.DBusCallFlags.NO_AUTO_START,1000,None)
        except GLib.Error:pass
        return 0
    Gtk.Window.set_default_icon_name('group.alnitak.CodexHub')
    app=Adw.Application(application_id='group.alnitak.CodexHub',flags=Gio.ApplicationFlags.DEFAULT_FLAGS)
    app.window_lock=lock
    def activate(a):
        win=next((w for w in a.get_windows() if isinstance(w,Window) and not w.is_closed),None)
        if win is None:
            provider=Gtk.CssProvider();provider.load_from_data(CSS.encode());Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(),provider,Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION);Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK);win=Window(a,smoke)
        a.monitor_window=win;win.present()
    app.connect('activate',activate)
    try:return app.run([])
    finally:lock.close()
