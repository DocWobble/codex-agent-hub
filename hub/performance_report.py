"""Reproduce the local performance acceptance study from saved Hub exports."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
from statistics import median


def load_selection(folder, name):
    preview = json.loads((folder / f'{name}.query.json').read_text())
    return json.loads(Path(preview['saved']).read_text())


def stamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def turn(row):
    return row['session'], row['turn']


def usage(rows):
    rows = list(rows)
    return {
        'requests': len(rows),
        'input': sum(r['input'] or 0 for r in rows),
        'noncached': sum(r['noncached'] or 0 for r in rows),
        'output': sum(r['output'] or 0 for r in rows),
        'incomplete': sum(r['noncached'] is None or r['output'] is None for r in rows),
        'legacy': sum(r['basis'] != 'response_id' for r in rows),
    }


def comparisons(requests, completed):
    per_turn = defaultdict(list)
    for row in requests:
        if turn(row) in completed:
            per_turn[turn(row)].append(row)
    groups = defaultdict(list)
    excluded = Counter()
    for identity, rows in per_turn.items():
        settings = {(r['cwd'], r['model'], r['effort']) for r in rows}
        stats = usage(rows)
        if len(settings) != 1:
            excluded['mixed settings'] += 1
            continue
        if stats['incomplete'] or stats['legacy']:
            excluded['incomplete or legacy'] += 1
            continue
        setting = next(iter(settings))
        if not all(setting):
            excluded['unknown settings'] += 1
            continue
        groups[setting].append({'session': identity[0], 'turn': identity[1], **stats})
    pairs = []
    for (project, model, effort), low in groups.items():
        if effort != 'low':
            continue
        for higher in ('high', 'medium'):
            other = groups.get((project, model, higher), [])
            if other:
                pairs.append((project, model, higher, low, other))
    return pairs, dict(excluded)


def reruns(checks, requests):
    groups = defaultdict(list)
    for row in checks:
        if row['argv'] and row['workdir']:
            groups[(row['profile'], row['workdir'], tuple(json.loads(row['argv'])))].append(row)
    episodes = []
    for (_, workdir, argv), runs in groups.items():
        failures = []
        for row in sorted(runs, key=lambda r: (r['ts'], r['id'])):
            if row['outcome'] == 'failed':
                failures.append(row)
            elif row['outcome'] == 'passed' and failures:
                episodes.append(make_episode(workdir, argv, failures, row, requests))
                failures = []
        if failures:
            episodes.append(make_episode(workdir, argv, failures, None, requests))
    return sorted(episodes, key=lambda row: row['failed_at'])


def make_episode(workdir, argv, failures, passed, requests):
    first = failures[0]
    start = stamp(first['ts'])
    stop = stamp(passed['ts']) if passed else None
    # Interval usage is attributable to observed endpoint sessions, including
    # unrelated requests in those sessions during that interval.
    sessions = {r['session'] for r in failures}
    if passed:
        sessions.add(passed['session'])
    interval = [
        r for r in requests
        if stop and r['session'] in sessions and start <= stamp(r['ts']) <= stop
    ]
    return {
        'workdir': workdir,
        'argv': argv,
        'failed_at': first['ts'],
        'failures': [r['id'] for r in failures],
        'passed': passed['id'] if passed else None,
        'passed_at': passed['ts'] if passed else None,
        'minutes': (stop - start).total_seconds() / 60 if stop else None,
        'attempts': len(failures) + int(passed is not None),
        'usage': usage(interval) if interval else None,
        'sessions': sorted(sessions),
    }


def tagged_outcomes(digests, runs, unscoped):
    by_turn = defaultdict(list)
    unknown = {turn(row) for row in unscoped}
    for row in runs:
        by_turn[turn(row)].append(row)
    result = []
    for digest in digests:
        checks = sorted(by_turn[turn(digest)], key=lambda r: (r['ts'], r['id']))
        known = [r for r in checks if r['outcome'] in ('passed', 'failed')]
        result.append({
            'session': digest['session'], 'turn': digest['turn'], 'workspace': digest['workspace'],
            'status': known[-1]['outcome'] if known else 'no known outcome',
            'any_pass': any(r['outcome'] == 'passed' for r in known),
            'unknown': turn(digest) in unknown or len(known) != len(checks),
            'checks': [{'id': r['id'], 'outcome': r['outcome']} for r in checks],
        })
    return result


def hourly(rows):
    buckets = defaultdict(list)
    for row in rows:
        buckets[row['ts'][:13] + ':00:00Z'].append(row)
    return {hr: usage(items) for hr, items in sorted(buckets.items())}


def lineage(sessions, requests, events):
    durations = defaultdict(dict)
    for row in events:
        if row['duration'] is not None:
            operations = durations[row['session']]
            key = row['operation_id']
            operations[key] = max(operations.get(key, 0), row['duration'])
    return [{
        'session': row['session'], 'role': row['role'],
        **usage(r for r in requests if r['session'] == row['session']),
        'tool_seconds': sum(durations[row['session']].values()),
    } for row in sessions]


def save_distribution(plt, dest, comparison):
    project, model, higher, low, other = comparison
    fig, ax = plt.subplots(figsize=(8.4, 4.7), layout='constrained')
    right = max(r['noncached'] for r in low + other) * 1.04
    for effort, rows in [('low', low), (higher, other)]:
        values = sorted(r['noncached'] for r in rows)
        ax.step([0, *values, right], [0, *(i / len(values) for i in range(1, len(values)+1)), 1],
                where='post', label=f'{effort} (n={len(values)})', linewidth=2.1)
    ax.set(title=f'{Path(project).name} · {model} · completed test-running turns',
           xlabel='Uncached input tokens per turn', ylabel='Fraction of turns at or below')
    ax.legend(loc='lower right')
    fig.savefig(dest / 'effort-distribution.png', dpi=160)
    plt.close(fig)


def save_timeline(plt, dest, sessions, requests, events):
    ids = [s['session'] for s in sessions]
    parent = next(s['session'] for s in sessions if s['role'] == 'user')
    ids = [parent, *(sid for sid in ids if sid != parent)]
    fig, axes = plt.subplots(2, 1, figsize=(11, 7), layout='constrained', sharey=True)
    start = min(stamp(r['ts']) for r in requests)
    positions = {sid: i for i, sid in enumerate(ids)}
    requests_x = [(stamp(r['ts']) - start).total_seconds()/60 for r in requests]
    requests_y = [positions[r['session']] for r in requests]
    for ax in axes:
        ax.scatter(requests_x, requests_y, s=8, color='#2869a9', label='Request receipt')
        for row in events:
            y = positions[row['session']]
            x = (stamp(row['ts']) - start).total_seconds()/60
            if row['started_at_ms'] and row['completed_at_ms'] and row['duration'] is not None:
                a = (datetime.fromtimestamp(row['started_at_ms']/1000, timezone.utc)-start).total_seconds()/60
                b = (datetime.fromtimestamp(row['completed_at_ms']/1000, timezone.utc)-start).total_seconds()/60
                ax.hlines(y+.20, a, b, color='#625399', linewidth=2)
            if row['action'] in ('test.run', 'build.run') and row['outcome'] in ('passed', 'failed'):
                ax.scatter(x, y-.20, marker='x' if row['outcome'] == 'failed' else 's',
                           color='#b43a33' if row['outcome'] == 'failed' else '#20825c', s=23)
            elif row['action'] in ('test.command', 'build.command', 'verification.command'):
                ax.scatter(x, y-.20, marker='|', color='#906313', s=28)
        ax.plot([], [], color='#625399', label='Recorded tool interval')
        ax.scatter([], [], marker='|', color='#906313', label='Check without scoped outcome')
        ax.set_yticks(range(len(ids)), ['Parent', *[f'Child {sid[:8]}…{sid[-4:]}' for sid in ids[1:]]])
        ax.set_xlabel(f'Minutes since {start:%Y-%m-%d %H:%M:%S} UTC')
    axes[0].invert_yaxis()
    axes[0].set_title('Parent and seven linked children · full observed lineage')
    axes[0].legend(loc='center right', fontsize=8)
    center = median(x for x, y in zip(requests_x, requests_y) if y and x > 300)
    axes[1].set_xlim(center-1.3, center+1.3)
    axes[1].set_title('Detail · three children reported requests within 38 seconds')
    fig.savefig(dest / 'agent-timeline.png', dpi=160)
    plt.close(fig)


def save_retries(plt, dest, mesh, selected):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8), layout='constrained')
    for ax, episodes, title in zip(axes, [mesh, selected],
                                   ['Meshmixer · all failed commands', 'Manta Flow · one exact unittest command']):
        resolved = [r for r in episodes if r['passed']]
        unresolved = [r for r in episodes if not r['passed']]
        for i, row in enumerate(episodes, 1):
            if not row['passed']:
                continue
            metrics = row['usage']
            known = metrics and not metrics['incomplete']
            tokens = metrics['noncached'] if known else 0
            marker = 'o' if known and not metrics['legacy'] else ('D' if known else '+')
            ax.scatter(row['attempts'], row['minutes'], s=32 + 14 * (tokens/1000)**.5,
                       marker=marker, color='#2869a9', alpha=.7)
            ax.annotate(str(i), (row['attempts'], row['minutes']), xytext=(5, 4),
                        textcoords='offset points', fontsize=8)
        for attempt, count in sorted(Counter(r['attempts'] for r in unresolved).items()):
            ax.scatter(attempt, .045, transform=ax.get_xaxis_transform(), marker='x', color='#b43a33')
            ax.text(attempt, .07, f'{count} with no passing rerun', transform=ax.get_xaxis_transform(),
                    ha='center', fontsize=8, color='#b43a33')
        if resolved:
            ax.set_yscale('symlog', linthresh=1)
            ax.set_ylim(0, max(r['minutes'] for r in resolved) * 1.45)
        ax.set_xticks(range(1, max(r['attempts'] for r in episodes)+1))
        ax.set_xlim(.6, max(r['attempts'] for r in episodes)+.65)
        ax.set(title=title, xlabel='Observed attempts including initial failure',
               ylabel='Minutes from first failure to passing rerun')
    fig.suptitle('Exact command and working directory · size shows uncached tokens · diamonds use legacy estimates')
    fig.savefig(dest / 'verification-retries.png', dpi=160)
    plt.close(fig)


def save_spike(plt, dest, weekly, extended, filters):
    import matplotlib.dates as mdates

    fig, ax = plt.subplots(figsize=(10.4, 3.6), layout='constrained')
    hours = extended['hours']
    bars = [stamp(hour) for hour in hours]
    values = [hours[hour]['noncached'] for hour in hours]
    ax.bar(bars, values, align='edge', width=1/24, color='#2869a9', label='Recorded request usage')
    ax.axvspan(stamp(filters['since']), stamp(filters['until']), alpha=.13, color='#20825c',
               label='Requested seven-day window')
    for spike in (weekly, extended):
        hour = spike['peak_hour']
        if hour:
            value = spike['hours'][hour]['noncached']
            ax.annotate(f'{value:,}', (stamp(hour), value), xytext=(6, 5),
                        textcoords='offset points')
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%b %d'))
    ax.set(title='Hourly uncached input · local Codex archive',
           xlabel='UTC date', ylabel='Uncached input tokens')
    ax.margins(y=.15)
    ax.legend()
    fig.savefig(dest / 'usage-spike.png', dpi=160)
    plt.close(fig)


def main(folder):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt

    folder = Path(folder)
    plt.style.use('seaborn-v0_8-whitegrid')
    names = ('all-test-requests', 'all-complete', 'requests', 'exact-week', 'recent',
             'verification', 'all-verification', 'all-digests', 'unscoped',
             'engineering-requests', 'lineage-sessions', 'lineage-requests',
             'lineage-activity', 'lineage-totals', 'nearby-guardian')
    data = {name: load_selection(folder, name) for name in names}

    def rows(name):
        return data[name]['rows']

    completed = {turn(row) for row in rows('all-complete')}
    pairs, exclusions = comparisons(rows('all-test-requests'), completed)
    ranked = sorted(pairs, key=lambda p: min(len(p[3]), len(p[4])), reverse=True)
    comparison = next(p for p in ranked if p[0] == '/home/director/aislemarker' and p[2] == 'medium')
    mesh = reruns([r for r in rows('verification') if r['cwd'] == '/home/director/meshmixer-linux'],
                  rows('requests'))
    manta_suite = '/home/director/Engineering/projects/manta_flow_clean/tests'
    selected = reruns([
        r for r in rows('all-verification')
        if r['workdir'] == 'file:///home/director/Engineering' and r['argv']
        and json.loads(r['argv'])[1:] == ['-m', 'unittest', 'discover', '-s', manta_suite, '-v']
    ], rows('engineering-requests'))
    agents = lineage(rows('lineage-sessions'), rows('lineage-requests'), rows('lineage-activity'))
    totals = data['lineage-totals']['totals']
    for key in ('requests', 'input', 'noncached', 'output'):
        if sum(row[key] for row in agents) != totals[key]:
            raise ValueError(f'Lineage reconciliation failed for {key}')
    if abs(sum(row['tool_seconds'] for row in agents) - totals['observed_tool_seconds']) > .001:
        raise ValueError('Lineage tool-duration reconciliation failed')
    by_status = tagged_outcomes(rows('all-digests'), rows('all-verification'), rows('unscoped'))

    def spike(sample):
        counts = hourly(sample)
        hour = max(counts, key=lambda h: counts[h]['noncached']) if counts else None
        contributors = defaultdict(list)
        for row in sample:
            if hour and row['ts'][:13] == hour[:13]:
                contributors[(row['cwd'], row['session'])].append(row)
        return {
            'hours': counts, 'peak_hour': hour,
            'contributors': [{'cwd': cwd, 'session': sid, **usage(items),
                              'turns': sorted({r['turn'] for r in items if r['turn']}),
                              'events': [r['event'] for r in items]}
                             for (cwd, sid), items in sorted(contributors.items())],
        }

    result = {
        'queries': {name: json.loads((folder/f'{name}.query.json').read_text())['query_id']
                    for name in names},
        'comparison': comparison,
        'comparison_pairs': [[p, m, e, len(a), len(b)] for p, m, e, a, b in ranked],
        'comparison_exclusions': exclusions,
        'mesh_retries': mesh, 'manta_retries': selected,
        'weekly_spike': spike(rows('exact-week')),
        'extended_spike': spike(rows('recent')),
        'lineage': agents, 'lineage_totals': totals, 'tagged_turns': by_status,
        'nearby_guardians': [{'session': r['session'], 'parent': r['parent'], 'role': r['role']}
                             for r in rows('nearby-guardian')],
    }
    save_distribution(plt, folder, comparison)
    save_timeline(plt, folder, rows('lineage-sessions'), rows('lineage-requests'),
                  rows('lineage-activity'))
    save_retries(plt, folder, mesh, selected)
    save_spike(plt, folder, result['weekly_spike'], result['extended_spike'],
               data['exact-week']['filters'])
    (folder / 'performance-evidence.json').write_text(json.dumps(result, indent=2) + '\n')
    for effort, items in [('low', comparison[3]), (comparison[2], comparison[4])]:
        print(effort, len(items), {
            key: {'mean': sum(r[key] for r in items)/len(items), 'median': median(r[key] for r in items)}
            for key in ('requests', 'noncached', 'output')
        })
    print('Tagged turns:', dict(Counter(r['status'] for r in by_status)))
    print('Evidence:', folder / 'performance-evidence.json')
