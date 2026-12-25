#!/usr/bin/env python3
"""Row gate (kit 2.8): when may a row of .planning/REQUIREMENTS.md be ticked, and does it stay proven? Rule and forms: workspace-config
pipeline/ROWS.md. The owner, 2026-12-25: "go back and make it rule for every row where applicable so when row is user facing it is rule to
accompany world class ui and also make it walk like real scenario on irder to call it pass" and "idea is that all these rows become testable
requirements tbat piles up on gates and re tested when change related hapens so we know everything always works".

  python3 scripts/row-gate.py                      judge the committed change against origin/main (scripts/push-gate.sh runs this first)
  python3 scripts/row-gate.py after <time>         after the tests: did the named checks run, are the walks still about this code
  python3 scripts/row-gate.py status [path ...]    count the rows of this project, of other project folders, or of requirement files
  python3 scripts/row-gate.py status --proofs [file ...]   ticked row -> checks -> walk; with files, only the rows those files protect
  python3 scripts/row-gate.py debt                 name the ticked rows that do not meet the rule yet
  python3 scripts/row-gate.py --suggest [path ...] guess the face of each untagged row and the check of old ticks; writes nothing

Tags stand at the END of a row's line: [face: user] or [face: none: <reason>], [check: <test file> › <test name>] (more than one is fine),
[walk: <id>], [ui: .planning/ui-verdicts/<ID>.json], [built, walk owed] or [built and walked, UI verdict owed].
A user-facing row is not ticked while a picture, icon, 3D model, motion or sound file added since this rule was installed has no line in
.planning/assets.jsonl: {"file", "sha256", "tool", "script" or "prompt", "licence", "date"}. See pipeline/ASSETS.md.
Exit: 0 fine, 1 refused, 2 it could not be judged (not a pass). Python 3 standard library only.
"""
import datetime, glob, hashlib, json, os, re, struct, subprocess, sys

REQ = '.planning/REQUIREMENTS.md'
ROW = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+\[([ xX])\]\s+(.*)$')
IDENT = re.compile(r'\*\*([^*]+?):?\*\*|(\S+)')
TAG = re.compile(r'^(face|walk|ui|check)\s*:\s*(.*)$', re.I | re.S)
BUILT = r'(?:built(?: and tested)?,\s*walk owed|built and walked,\s*ui verdict owed)\.?'  # the words for a row that is built and not proven yet
OWED = re.compile('^%s$' % BUILT, re.I)
BARE = re.compile(r'(?:^|[\s(])(?:[—–·-]\s*)?%s$' % BUILT, re.I)  # without brackets, where a project's own format test allows none
SESSION = re.compile(r'session_[A-Za-z0-9]+')
SHA = re.compile(r'^[0-9a-f]{64}$')
REFS = 'design-references/'
FLOOR = 'scripts/gates/testing/verify-every-feature-works-for-its-user.mjs'
NOT_PRODUCT = [':!.planning', ':!.role-walk', ':!.gates', ':!docs', ':!*.md', ':!*.test.*', ':!*.spec.*', ':!test', ':!tests']

COVERED = re.compile(r'\]\s+covered by [^\[\]]{1,300}$', re.I)  # words some projects write after the closing bracket; a tick still needs [check: ...]
ASSET_RECORDS = '.planning/assets.jsonl'
ASSET = re.compile(r'\.(png|jpe?g|gif|webp|avif|svg|icns|ico|glb|gltf|usdz|obj|fbx|stl|blend|hdr|exr|ktx2|mp4|webm|mov|mp3|wav|m4a|aac|ogg|flac|caf)$', re.I)
NOT_SHIPPED = re.compile(r'(^|/)(\.planning|\.role-walk|\.gates|docs|tests?|__tests__|fixtures|e2e|design-references|node_modules)/')

class CannotJudge(Exception): pass


# ---- rows --------------------------------------------------------------------------------------------------------------------------
class Row:
    def __init__(self, box, body):
        self.ticked = box != ' '
        m = IDENT.match(body)
        self.id = (m[1] or m[2].rstrip(':')).strip() if m else ''
        self.tags, self.checks, self.owed, self.twice = {}, [], False, None
        s = body.rstrip()
        while True:  # the bracketed notes at the very end, from the last one back; notes that are not ours are stepped over
            bare = BARE.search(s[-60:])
            if bare: self.owed, s = True, s[:len(s) - len(bare[0])].rstrip(); continue
            s = COVERED.sub(']', s)
            if not s.endswith(']'): break
            depth, i = 0, len(s)
            while i:
                i -= 1
                depth += (s[i] == ']') - (s[i] == '[')
                if not depth: break
            if depth: break
            note, s = s[i + 1:-1].strip(), s[:i].rstrip()
            t = TAG.match(note)
            if t and t[1].lower() == 'check': self.checks.insert(0, t[2].strip())
            elif t:
                k = t[1].lower()
                if k in self.tags: self.twice = k
                self.tags[k] = t[2].strip()
            elif OWED.match(note): self.owed = True
        self.text = s
        f = self.tags.get('face', '')
        self.reason = re.sub(r'^none\s*:?\s*', '', f, flags=re.I) if re.match(r'none\b', f, re.I) else None
        self.face = 'user' if f.lower() == 'user' else 'none' if self.reason is not None else None

    def says(self): return self.tags, self.checks

    def face_problem(self):
        if self.twice: return 'it carries the tag [%s: ...] twice' % self.twice
        if self.face == 'none' and (len(re.findall(r'[^\W\d_]', self.reason)) < 4 or self.reason.lower() in ('none', 'todo', 'reason')):
            return '[face: none] needs a short reason: [face: none: <why nobody using the product meets this>]'
        if self.face: return None
        if 'face' in self.tags: return '[face: %s] is neither [face: user] nor [face: none: <reason>]' % self.tags['face']
        if re.search(r'\[face\s*:', self.text, re.I): return 'its face tag is not at the end of the line, so it is not read (tags stand last, after the source and the evidence)'
        return 'it has no face tag: add [face: user] or [face: none: <reason>] at the end of its line'


def rows_of(text):
    out = {}
    for line in (text or '').split('\n'):
        m = ROW.match(line)
        if not m: continue
        r = Row(m[1], m[2]); key, n = r.id, 1
        while key in out: n += 1; key = '%s (no. %d)' % (r.id, n)  # a repeated id is a row of its own and can hide nothing
        r.key = key; out[key] = r
    return out


# ---- reading a commit, or the files as they are ------------------------------------------------------------------------------------
def git(root, *a):
    r = subprocess.run(['git', '-C', root, *a], capture_output=True)
    return r.stdout.decode('utf8', 'surrogateescape') if r.returncode == 0 else None


class Tree:
    """The files of one commit (rev), or of the folder as it is now (rev None)."""
    def __init__(self, root, rev=None):
        self.root, self.rev, self.p, self.cache, self._walks, self._floor, self.tests = root, rev, None, {}, None, None, {}

    def read(self, path):
        if path not in self.cache: self.cache[path] = self._read(path)
        return self.cache[path]

    def _read(self, path):
        if not isinstance(path, str) or not path or path.startswith('/') or '..' in path.split('/') or '\n' in path: return None
        if self.rev is None:
            try:
                with open(os.path.join(self.root, path), 'rb') as f: return f.read()
            except OSError: return None
        if self.p is None: self.p = subprocess.Popen(['git', '-C', self.root, 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.p.stdin.write(('%s:%s\n' % (self.rev, path)).encode('utf8', 'surrogateescape')); self.p.stdin.flush()
        head = self.p.stdout.readline().rstrip(b'\n')
        if head.endswith(b' missing') or head.endswith(b' ambiguous'): return None
        kind, size = head.split()[-2:]
        body = self.p.stdout.read(int(size)); self.p.stdout.read(1)
        return body if kind == b'blob' else None

    def close(self):
        if self.p: self.p.stdin.close(); self.p.wait(); self.p.stdout.close(); self.p = None

    def text(self, path):
        b = self.read(path)
        return None if b is None else b.decode('utf8', 'surrogateescape')

    def json(self, path):
        try: d = json.loads(self.text(path) or 'null')
        except ValueError: return None
        return d if isinstance(d, dict) else None

    def sha(self, path):
        b = self.read(path)
        if b is None: return None
        p = re.match(rb'version https://git-lfs[^\n]*\n(?:[^\n]*\n)*?oid sha256:([0-9a-f]{64})\n', b[:400])  # a git-lfs pointer names the hash
        return p[1].decode() if p else hashlib.sha256(b).hexdigest()

    def content(self, path):
        """The real bytes. For a git-lfs pointer that is the file on disk, if it is there and is the one the pointer names."""
        b = self.read(path)
        if b is None or hashlib.sha256(b).hexdigest() == self.sha(path): return b
        try:
            with open(os.path.join(self.root, path), 'rb') as f: d = f.read()
        except OSError: return None
        return d if hashlib.sha256(d).hexdigest() == self.sha(path) else None

    def walks(self):
        """The project's own walk records: [(role, record)] from .role-walk/*.json, the shape scripts/gate-walks.sh reads."""
        if self._walks is None:
            if self.rev is None:
                d = os.path.join(self.root, '.role-walk'); names = ['.role-walk/' + n for n in sorted(os.listdir(d))] if os.path.isdir(d) else []
            else: names = (git(self.root, 'ls-tree', '--name-only', self.rev, '.role-walk/') or '').split('\n')
            self._walks = [(n[len('.role-walk/'):-5], d) for n in names if n.endswith('.json') for d in [self.json(n)] if d]
        return self._walks

    def features(self): return obj(obj(self.json('.gates/features.json')).get('features'))

    def floor(self):
        """{feature: why} from Gates' own gate for owed walks, asked once; None in a project that does not have it."""
        if self.read(FLOOR) is None: return None
        if self._floor is None:
            r = subprocess.run(['node', os.path.join(self.root, FLOOR), '--json'], cwd=self.root, env={**os.environ, 'PROJECT_ROOT': self.root}, capture_output=True, text=True)
            try:
                j = json.loads(r.stdout); assert j['schema'] == 'gates.owed/1'
            except Exception: raise CannotJudge('Gates could not say which walks are stale (exit %d): %s' % (r.returncode, (r.stderr or r.stdout).strip()[-200:]))
            self._floor = {f['feature']: f['kind'] for f in j['findings']}
        return self._floor


# ---- the checks a row names --------------------------------------------------------------------------------------------------------
def obj(v): return v if isinstance(v, dict) else {}
def words(v): return v.strip() if isinstance(v, str) else ''
def is_num(v): return isinstance(v, (int, float)) and not isinstance(v, bool)


CHECK_FILE = re.compile(r'(^|/)(tests?|__tests__|specs?|e2e)/|\.(test|spec|check)\.[^/]+$|(^|/)test_[^/]+$|_test\.[^/]+$|Tests?\.\w+$|(^|/)(verify|check)-[^/]+$')
DECL = re.compile(r'''\b(?:x|f)?(?:test|it|describe|suite|specify)(?:\.\w+)*\s*\(\s*(['"`])((?:\\.|(?!\1).)*)\1|^\s*(?:async\s+)?def\s+(test_\w+)|^\s*(?:@Test\s+)?func\s+(test\w+)''', re.M | re.S)
SKIPS = re.compile(r'''\bx(?:it|test|describe)\s*\(|\b(?:test|it|describe|suite|specify)\.(?:\w+\.)*(?:skip|todo)\b(?!\w)\s*\(|[{,]\s*(?:skip|todo)\s*:\s*(?:true|['"`])|^\s*@(?:pytest\.mark\.|unittest\.)?skip\b|\.disabled\(''')
# "only" is a JavaScript test form, at the start of a statement: Python's model.fit(x) and prose such as "that fit (it went" are not one
ONLY = re.compile(r'(?:^|[;{}])\s*(?:(?:test|it|describe|suite)\.only|f(?:it|describe))\s*\(')
ONLY_IN = ('js', 'mjs', 'cjs', 'jsx', 'ts', 'tsx', 'mts', 'cts')
unescape = lambda s: re.sub(r'\\(.)', r'\1', s)


def test_file(tree, path):
    """(its lines without comment lines, the names its tests declare)."""
    if path not in tree.tests:
        hashes = path.rsplit('.', 1)[-1] in ('py', 'sh', 'rb')
        lines = ['' if l.lstrip().startswith(('#',) if hashes else ('//', '/*', '* ')) else l for l in (tree.text(path) or '').split('\n')]
        tree.tests[path] = lines, [unescape(m[2]) if m[2] is not None else m[3] or m[4] for m in DECL.finditer('\n'.join(lines))]
    return tree.tests[path]


def split_check(tag):
    p = [x.strip() for x in re.split(r'\s+›\s+|\s+>\s+|::', tag)]
    return p[0].strip('`'), p[1:]


def around(lines, i):
    """Line i, the lines it sits in (by indentation) and the decorators above each: where a skip would be written."""
    out, ind = [], None
    for j in range(i, -1, -1):
        l = lines[j]
        if not l.strip(): continue
        n = len(l) - len(l.lstrip())
        if ind is None or n < ind or (n == ind and l.lstrip().startswith('@') and out[-1][0] == j + 1): out.append((j, l)); ind = n
        if ind == 0 and not (j and lines[j - 1].startswith('@')): break
    return [l for _, l in out]


def check_problem(tree, tag):
    """Why this named check protects nothing, or None."""
    path, names = split_check(tag)
    if '/' not in path and not re.search(r'\.\w+$', path):  # the name of a project check: a Gates gate, a package.json script, a step of cloud-test.sh
        q = re.escape(path)
        if path and not names and (path in obj(obj(tree.json('package.json')).get('scripts')) or re.search('"%s"' % q, tree.text('.gates/contract.json') or '') or re.search(r'''^\s*step ['"]%s['"]''' % q, tree.text('scripts/cloud-test.sh') or '', re.M)): return None
        return '[check: %s] names no test file and no check of this project (a gate in .gates/contract.json, a package.json script, a step of scripts/cloud-test.sh)' % tag
    if not CHECK_FILE.search(path): return '[check: %s] is not a test file' % path
    if tree.read(path) is None: return 'its check %s does not exist%s' % (path, '' if tree.rev is None else ' any more, or was never committed')
    lines, declared = test_file(tree, path); body = '\n'.join(lines)
    if not body.strip(): return 'its check %s is empty' % path
    if re.search(r'^pytestmark\s*=.*\bskip\b(?!if)', body, re.M): return 'its check %s is skipped as a whole' % path
    only = path.rsplit('.', 1)[-1] in ONLY_IN and any(ONLY.search(l) for l in lines)
    if not names:
        if only: return 'its check %s has a test marked "only", so the others in it do not run' % path
        at = [body.count('\n', 0, m.start() + len(m[0]) - len(m[0].lstrip())) for m in DECL.finditer(body)]
        if at and all(any(SKIPS.search(l) for l in around(lines, i)) for i in at): return 'every test in its check %s is skipped' % path
        return None
    for name in names:
        code = path.rsplit('.', 1)[-1] in ('js', 'mjs', 'cjs', 'jsx', 'ts', 'tsx', 'mts', 'py', 'swift')
        q = re.escape(name); rx = re.compile(r'''(['"`])%s\1|\b(?:def|func|class|function)\s+%s\b''' % (q, q) if code else q)
        at = [i for i, l in enumerate(lines) if rx.search(l)]
        if not at and name in declared: at = [i for i, l in enumerate(lines) if any(unescape(m[2] or '') == name for m in DECL.finditer(l))]
        if not at and name not in declared: return 'its check is gone: %s has no test named "%s" (removed or renamed)' % (path, name)
        if at and all(any(SKIPS.search(l) for l in around(lines, i)) for i in at): return 'its check "%s" in %s is skipped' % (name, path)
        if at and only and not any(ONLY.search(l) for i in at for l in around(lines, i)): return 'its check "%s" does not run: another test in %s is marked "only"' % (name, path)
    return None


# ---- walks -------------------------------------------------------------------------------------------------------------------------
def walk_record(tree, fid):
    feature = tree.features().get(fid)
    return next((r for role, r in tree.walks() if fid in obj(r.get('verdicts')) and (not feature or role == obj(feature).get('role'))), None)


def effect(rec, fid): return next((e for e in rec.get('effects') or [] if isinstance(e, dict) and e.get('feature') == fid), None)


def stale(tree, fid):
    """Why the walk is no longer about this code, or None. Gates decides where the project has its gate for that (it knows what a feature is
    built from); elsewhere a walk is stale when a product file changed since the commit it was made on (only the files the feature `covers`,
    where those are declared)."""
    owed = tree.floor()
    if owed is not None: return 'Gates says the walk "%s" does not stand on this code (%s). Walk it again' % (fid, owed[fid]) if fid in owed else None
    rec = walk_record(tree, fid); e = obj(effect(rec, fid)) if rec else {}
    sha = str(e.get('sha') or obj(obj(rec.get('verdicts')).get(fid)).get('sha') or '') if rec else ''
    covers = [c for c in obj(tree.features().get(fid)).get('covers') or [] if isinstance(c, str)]
    d = git(tree.root, 'diff', '--name-only', sha, tree.rev or 'HEAD', '--', *(covers or ['.', *NOT_PRODUCT])) if re.fullmatch(r'[0-9a-f]{7,64}', sha) else None
    if d is None: return 'the walk "%s" names no commit this repository knows (%s), so it is not known to be about this code' % (fid, sha[:12] or 'none')
    frames = e.get('frames') or []; moved = [p for p in d.split('\n') if p and p not in frames]
    return 'the walk "%s" is stale: %s changed since. Walk it again' % (fid, ', '.join(moved[:3])) if moved else None


def feature_problem(tree, fid):
    """(why the walk of this feature does not count, or None; its frames)."""
    registry = tree.features(); feature = registry.get(fid)
    if registry and not isinstance(feature, dict): return 'the walk "%s" is not a feature or a walk of this project (.gates/features.json, .gates/walks.json)' % fid, []
    rec = walk_record(tree, fid)
    if not rec: return 'the walk "%s" has no verdict on record in .role-walk/' % fid, []
    v = obj(rec['verdicts'][fid])
    if v.get('verdict') != 'pass': return 'the walk "%s" was judged "%s", not pass' % (fid, v.get('verdict')), []
    if len(words(v.get('because'))) < 20: return 'the verdict of the walk "%s" does not say what was seen' % fid, []
    if feature:
        x = obj(feature.get('expectation'))
        if v.get('expectationHash') != hashlib.sha256(('%s %s' % (words(x.get('sees')), words(x.get('moves')))).encode()).hexdigest()[:16]:
            return 'the verdict of the walk "%s" is about another promise than .gates/features.json holds now' % fid, []
    e = effect(rec, fid)
    if not e: return 'the walk "%s" recorded no effect: nothing says what the person did and what came back' % fid, []
    if e.get('moved') is not True or str(e.get('before')) == str(e.get('after')): return 'in the walk "%s" nothing changed between before and after' % fid, []
    if not words(e.get('seenIn')) or words(e.get('seenIn')).lower() == words(e.get('doneOn')).lower():
        return 'the walk "%s" does not show the result read back somewhere else than where it was done' % fid, []
    frames = e.get('frames') if isinstance(e.get('frames'), list) else rec.get('frames') or []
    gone = [f for f in frames if tree.read(f) is None]
    if not frames or gone: return 'the walk "%s" has no evidence files%s' % (fid, ': %s is not committed' % gone[0] if gone else ''), []
    return None, frames


def walked(tree, tag):
    """The features a [walk: ...] tag stands for. It may name more than one walk, e.g. the phone and the desktop one."""
    features = tree.features(); commands = obj(obj(tree.json('.gates/walks.json')).get('commands')); ids = []
    for name in [w.strip() for w in tag.split(',') if w.strip()]:
        proves = obj(commands.get(name)).get('proves')
        ids += [name] if name in features or not proves else proves
    return ids


def walk_problem(tree, tag, strict):
    """(problem or None, the features walked, all their frames)."""
    ids, frames = walked(tree, tag), []
    if not ids: return '[walk: ] names no walk', [], []
    for i in ids:
        why, f = feature_problem(tree, i)
        why = why or (strict and stale(tree, i)) or None
        if why: return why, [], []
        frames += f
    return None, ids, frames


# ---- the ui verdict ----------------------------------------------------------------------------------------------------------------
def picture_width(b):
    if not b: return None
    if b[:8] == b'\x89PNG\r\n\x1a\n' and len(b) >= 24: return struct.unpack('>I', b[16:20])[0]
    if b[:2] == b'\xff\xd8':
        i = 2
        while i + 9 < len(b) and b[i] == 0xff:
            if 0xc0 <= b[i + 1] <= 0xcf and b[i + 1] not in (0xc4, 0xc8, 0xcc): return struct.unpack('>H', b[i + 7:i + 9])[0]
            i += 2 + struct.unpack('>H', b[i + 2:i + 4])[0]
    return None


def references():
    """A checkout of orhanar/design-references: DESIGN_REFERENCES_DIR, or the folder beside this project."""
    top = os.path.dirname(os.path.realpath(ROOT))
    for d in [os.environ.get('DESIGN_REFERENCES_DIR')] + [os.path.join(top, n) for n in ('design-references', 'Design-References')]:
        if d and os.path.isdir(d) and git(d, 'rev-parse', 'HEAD'): return Tree(d, 'HEAD')
    return None


def builders(tree, ids, base):
    """The sessions that wrote what was walked, from the Claude-Session line of the commits: the last 50 on the files the features cover, or
    where none are declared every commit of this change that touches more than records."""
    covers = [c for i in ids for c in obj(tree.features().get(i)).get('covers') or [] if isinstance(c, str)]
    where = ['-50', tree.rev or 'HEAD', '--', *covers] if covers else [('%s..' % base if base else '') + (tree.rev or 'HEAD'), '--', '.', ':!.planning', ':!.role-walk', ':!.gates']
    return set(SESSION.findall(git(tree.root, 'log', '--format=%(trailers:key=Claude-Session,valueonly)', *where) or ''))


def ui_problem(tree, row, ids, frames, strict, base):
    """Why the [ui: ...] record of this row does not count, or None. ids and frames: what its walks drove and left behind."""
    want = '.planning/ui-verdicts/%s.json' % row.id; path = row.tags['ui']
    if path != want: return '[ui: %s] is not this row\'s own record (%s)' % (path, want)
    if tree.read(path) is None: return 'the record %s does not exist' % path
    r = tree.json(path)
    if r is None: return 'the record %s is not a JSON object' % path
    def bad(why): return '%s: %s' % (path, why)
    if r.get('schema') != 'pipeline.ui-verdict/1': return bad('schema must be "pipeline.ui-verdict/1"')
    if r.get('row') != row.id: return bad('it is about row "%s"' % r.get('row'))
    if r.get('verdict') != 'BEATS': return bad('the verdict is "%s"; only BEATS passes' % r.get('verdict'))
    if len(words(r.get('because'))) < 20: return bad('"because" must give the reasons in one sentence')
    try: datetime.date.fromisoformat(str(r.get('at'))[:10])
    except ValueError: return bad('"at" must be the date it was judged')
    ref = obj(r.get('reference'))
    if not words(ref.get('product')) or not words(ref.get('screen')) or not words(ref.get('file')): return bad('"reference" must name a real product, its screen and the file that shows it')
    if not SHA.match(str(ref.get('sha256'))): return bad('"reference" needs the sha256 of its file')
    judge = obj(r.get('judge')); built = r.get('builtBy')
    if judge.get('kind') not in ('session', 'person') or not words(judge.get('who')): return bad('"judge" must say kind "session" or "person", and who')
    if not isinstance(built, list) or not built or not all(words(b) for b in built): return bad('"builtBy" must list who built it')
    who = SESSION.search(judge['who']) if judge['kind'] == 'session' else None
    if judge['kind'] == 'session' and not who: return bad('"judge.who" must be the session address (https://claude.ai/code/session_...)')
    if words(judge['who']) in [words(b) for b in built] or (who and who[0] in SESSION.findall(' '.join(built))): return bad('the one who judged is the one who built it')
    shots = r.get('screenshots'); surface = r.get('surface')
    if surface not in ('screen', 'text'): return bad('"surface" must be "screen", or "text" for a command line or a message with no screen')
    if not isinstance(shots, list) or not shots or not all(isinstance(s, dict) for s in shots): return bad('"screenshots" must list what was judged')
    for s in shots:
        if not SHA.match(str(s.get('sha256'))): return bad('a screenshot has no sha256')
        have = tree.sha(s.get('file'))
        if have is None: return bad('the judged file %s is not committed' % s.get('file'))
        if have != s['sha256']: return bad('%s is not the file that was judged (its sha256 differs). Judge it again, or keep a copy of what was judged beside the record' % s['file'])
        if have == ref['sha256']: return bad('the reference is one of the judged screenshots')
    if surface == 'screen':
        only = obj(r.get('onlySize'))
        if only and (not words(only.get('size')) or len(words(only.get('because'))) < 10): return bad('"onlySize" must name the one size this product has, and why')
        for size in [only['size']] if only else ['phone', 'desktop']:
            if not any(s.get('size') == size for s in shots): return bad('no screenshot at %s size' % size)
        for s in shots:
            w = s.get('width')
            if not is_num(w) or w <= 0 or (s.get('size') == 'phone' and not 280 <= w <= 480) or (s.get('size') == 'desktop' and w < 1024): return bad('%s: width %s does not fit size "%s" (phone 280 to 480, desktop 1024 or more)' % (s['file'], w, s.get('size')))
            if not is_num(s.get('scrollWidth')) or not 0 < s['scrollWidth'] <= w: return bad('%s scrolls sideways, or it was not measured (scrollWidth %s, width %s)' % (s['file'], s.get('scrollWidth'), w))
        f = obj(r.get('floor'))
        if not is_num(f.get('lowestContrast')) or not 4.5 <= f['lowestContrast'] <= 21: return bad('floor.lowestContrast must be measured and at least 4.5 (it says %s)' % f.get('lowestContrast'))
        for k, say in (('controlsOutOfReach', 'controls that neither a keyboard nor a screen-reader label reaches'), ('scriptErrors', 'script errors')):
            if f.get(k) != 0 or isinstance(f.get(k), bool): return bad('floor.%s must be measured and 0: %s' % (k, say))
    if not strict: return None
    if surface == 'text' and any(picture_width(tree.content(f)) for f in frames): return bad('the walk left pictures behind, so this row has a screen and is judged as one')
    left = {tree.sha(f) for f in frames}
    for s in shots:
        if s['sha256'] not in left: return bad('%s is not a file that the walk %s left behind' % (s['file'], ', '.join(ids)))
        if surface == 'screen':
            px = picture_width(tree.content(s['file']))
            if not px: return bad('%s cannot be read as a PNG or JPEG picture (a git-lfs file must be pulled first)' % s['file'])
            if not any(abs(px / s['width'] - k) <= 0.02 * k for k in (1, 1.5, 2, 2.625, 2.75, 3, 3.5, 4)):  # the pixel densities real screens have
                return bad('%s is %d pixels wide, which is no screen of width %s' % (s['file'], px, s['width']))
        elif b'\0' in (tree.content(s['file']) or b'\0') or not tree.read(s['file']).strip(): return bad('%s is not text output' % s['file'])
    where = ref['file']
    if where.startswith(REFS):
        d = references()
        if d is None: return bad('the reference cannot be checked: get orhanar/design-references and set DESIGN_REFERENCES_DIR to it. A check that cannot run is not a pass')
        have = d.sha(where[len(REFS):]); d.close()
    else: have = tree.sha(where)
    if have is None: return bad('the reference %s does not exist' % where)
    if have != ref['sha256']: return bad('the reference %s is not the file that was compared (its sha256 differs)' % where)
    if who and who[0] in builders(tree, ids, base): return bad('the session that judged (%s) also wrote the code of this feature' % who[0])
    return None


def lacks(tree, row, strict=False, base=None):
    """[(kind, why)]: what the full rule still asks of a ticked row. kind is absent (a missing tag) or wrong (a tag that does not hold)."""
    out, ids, frames = [], [], []
    why = row.face_problem()
    if why: out.append(('wrong' if row.twice or 'face' in row.tags else 'absent', why))
    for c in row.checks:
        why = check_problem(tree, c)
        if why: out.append(('wrong', why))
    if row.face == 'none' and not row.checks: out.append(('absent', 'it names no proof: add [check: <test file> › <test name>] at the end of its line'))
    if row.face == 'none': return out
    if 'walk' in row.tags:
        why, ids, frames = walk_problem(tree, row.tags['walk'], strict)
        if why: out.append(('wrong', why))
    elif row.face: out.append(('absent', 'it has no [walk: <id>]: a real scenario, walked start to finish and judged pass'))
    if 'ui' in row.tags:
        why = ui_problem(tree, row, ids, frames, strict and bool(ids), base)
        if why: out.append(('wrong', why))
    elif row.face: out.append(('absent', 'it has no [ui: .planning/ui-verdicts/%s.json]: a verdict BEATS from someone who did not build it' % row.id))
    return out


# ---- the assets a change brought ---------------------------------------------------------------------------------------------------
def new_assets(base):
    """Asset files of the product added or changed since this rule was installed on main, or since main where it is not there yet."""
    since = (git(ROOT, 'log', '--reverse', '--format=%H', '-S', ASSET_RECORDS, 'origin/main', '--', 'scripts/row-gate.py') or '').split() if base else []
    frm = since[0] if since else base or git(ROOT, 'hash-object', '-t', 'tree', '/dev/null').strip()
    out = git(ROOT, 'diff', '--name-status', '-z', '-M', frm, 'HEAD')
    if out is None: raise CannotJudge('git could not list the files added since %s' % frm)
    parts, i, found = out.split('\0'), 0, []
    while i < len(parts) - 1:
        how, n = parts[i], 2 if parts[i][:1] in 'RC' else 1
        path, i = parts[i + n], i + 1 + n
        if how[:1] != 'D' and how != 'R100' and ASSET.search(path) and not NOT_SHIPPED.search(path): found.append(path)
    return found


def record_problem(tree, path, records):
    """Why this asset has no provenance record that holds, or None."""
    mine = [r for r in records if r.get('file') == path]
    if not mine: return '%s has no provenance record in %s' % (path, ASSET_RECORDS)
    r = next((r for r in mine if r.get('sha256') == tree.sha(path)), None)
    if r is None: return '%s: its record is about another version of the file (sha256 differs)' % path
    for key in ('tool', 'licence'):
        if not words(r.get(key)): return '%s: its record names no %s' % (path, key)
    if not re.match(r'\d{4}-\d\d-\d\d', words(r.get('date'))): return '%s: its record names no date (YYYY-MM-DD)' % path
    script = words(r.get('script'))
    if script and tree.read(script) is None: return '%s: the script %s is not committed' % (path, script)
    if not script and not words(r.get('prompt')): return '%s: its record has neither a prompt nor a script' % path
    return None


def unrecorded(tree, base):
    records = []
    for line in (tree.text(ASSET_RECORDS) or '').split('\n'):
        try: records.append(obj(json.loads(line)))
        except ValueError: pass  # a broken line records nothing, so its file is still named
    return [why for path in new_assets(base) for why in [record_problem(tree, path, records)] if why]


# ---- the gate ----------------------------------------------------------------------------------------------------------------------
def count(tree, rows):
    c = dict(rows=len(rows), user=0, done=0, owed=0, untagged=0, unnamed=0, debt_user=[], debt_check=[], debt_unsaid=[])
    for r in rows.values():
        face = None if r.face_problem() else r.face
        c['untagged'] += face is None; c['user'] += face == 'user'; c['owed'] += r.owed and not r.ticked
        if not r.ticked: continue
        c['unnamed'] += not r.checks and 'walk' not in r.tags
        if lacks(tree, r): c['debt_user' if face == 'user' else 'debt_check' if face else 'debt_unsaid'].append(r.key)
        else: c['done'] += 1
    c['debt'] = c['debt_user'] + c['debt_check'] + c['debt_unsaid']
    return c


def gate():
    if git(ROOT, 'rev-parse', '-q', '--verify', 'HEAD') is None: print('row-gate: there is no commit to judge', file=sys.stderr); return 2
    main = git(ROOT, 'rev-parse', '-q', '--verify', 'origin/main'); base = main and (git(ROOT, 'merge-base', 'HEAD', 'origin/main') or main).strip()
    new, old = Tree(ROOT, 'HEAD'), Tree(ROOT, base) if base else Nothing()
    text, was_text = new.text(REQ), old.text(REQ)
    if text is None:
        if was_text is not None: print('row-gate: REFUSED: main has %s and this change removes it' % REQ, file=sys.stderr); return 1
        print('row-gate: no %s here, so there are no rows to judge' % REQ); return 0
    now, was, refused, told = rows_of(text), rows_of(was_text), [], set()
    owed = unrecorded(new, base)
    def no(r, why): refused.append('%s: %s' % (r.key, why)); told.add(r.key)
    for r in now.values():
        o = was.get(r.key); fresh = not (o and o.ticked)
        if o and o.face == 'user' and r.face == 'none':
            if r.ticked: no(r, 'its face changes from user to none on a ticked row, or in the change that ticks it. Change the face in a push of its own, with the row open'); continue
            print('row-gate: note: %s changes from user-facing to not (%s)' % (r.key, r.reason))
        if not r.ticked: continue
        if not fresh:
            gone = [k for k in ('face', 'walk', 'ui') if k in o.tags and k not in r.tags] + (['check'] if len(r.checks) < len(o.checks) else [])
            if gone: no(r, 'it is ticked and lost its tag [%s: ...] (or the tag no longer stands at the end of the line)' % gone[0]); continue
        if fresh and r.owed: no(r, 'it is ticked and says that its walk or verdict is still owed: one of the two is wrong'); continue
        if fresh or r.says() != o.says() or ('ui' in r.tags and new.read(r.tags['ui']) != old.read(r.tags['ui'])): bad = [w for k, w in lacks(new, r, True, base) if fresh or k == 'wrong']
        else:
            bad = [w for k, w in lacks(new, r) if k == 'wrong']
            if bad: known = [w for k, w in lacks(old, o)]; bad = [w for w in bad if w not in known]  # already so on main: counted below, not this change
        if fresh and r.face == 'user' and owed: bad = bad + ['it is ticked while new assets have no record of how they were made: ' + few(owed, 4)]
        if bad: no(r, '; '.join(bad) + ('' if fresh else ' (the row is ticked, and its proof no longer holds)'))
    c, b = count(new, now), count(old, was)
    if c['untagged'] > b['untagged']:
        extra = [k for k, r in now.items() if r.face_problem() and (k not in was or not was[k].face_problem()) and k not in told]
        if extra: refused.append('the rows with no face tag grew from %d to %d. Say it on the new ones ([face: user] or [face: none: <reason>] at the end of the line): %s' % (b['untagged'], c['untagged'], few(extra)))
    if len(c['debt']) > len(b['debt']):
        extra = [k for k in c['debt'] if k not in b['debt'] and k not in told]
        if extra: refused.append('ticked rows without the proof the rule asks grew from %d to %d: %s. Open them again with [built, walk owed] at the end' % (len(b['debt']), len(c['debt']), few(extra)))
    print('row-gate: %d rows; %d have no face tag yet (main: %d); %d ticked without the full proof (main: %d): %d user-facing, %d not user-facing, %d that do not say; %d ticked rows name no check (main: %d)'
          % (c['rows'], c['untagged'], b['untagged'], len(c['debt']), len(b['debt']), len(c['debt_user']), len(c['debt_check']), len(c['debt_unsaid']), c['unnamed'], b['unnamed']))
    if owed: print('row-gate: %d new asset(s) with no provenance record; no user-facing row can be ticked until %s says how each was made: %s' % (len(owed), ASSET_RECORDS, few(owed, 4)))
    new.close(); old.close()
    if not refused: print('row-gate: GREEN'); return 0
    if not base: refused.insert(0, '(origin/main is not here, so every ticked row counts as new: git fetch origin main)')
    print('row-gate: REFUSED\n  ' + '\n  '.join(refused[:40]) + ('\n  ... and %d more' % (len(refused) - 40) if len(refused) > 40 else ''), file=sys.stderr)
    print('  A row that is built and not yet walked and judged stays open and says [built, walk owed]. The rule: workspace-config pipeline/ROWS.md', file=sys.stderr)
    return 1


def few(keys, n=8): return ', '.join(keys[:n]) + (' and %d more' % (len(keys) - n) if len(keys) > n else '')


# ---- after the tests ---------------------------------------------------------------------------------------------------------------
def test_logs(since):
    """The step logs scripts/cloud-test.sh left for exactly this commit (<TMPDIR>/ct.*/log), newest run only; '' when there are none."""
    head = (git(ROOT, 'rev-parse', 'HEAD') or '').strip()
    for d in sorted(glob.glob(os.path.join(os.environ.get('TMPDIR') or '/tmp', 'ct.*')), key=lambda p: -os.lstat(p).st_mtime):
        if os.lstat(d).st_mtime < since or (git(os.path.join(d, 'repo'), 'rev-parse', 'HEAD') or '').strip() != head: continue
        out = ''
        for f in sorted(glob.glob(os.path.join(d, 'log', '*.log'))):
            with open(f, encoding='utf8', errors='surrogateescape') as h: out += h.read() + '\n'
        return out
    return ''


# [O] and not O: the same match, and no line here holds the marker word whole (Gates no-stubs-shipped reads every shipped line)
RESULTS = ((re.compile(r'^\s*(not ok|ok) \d+ - (.*?)(?:\s+# (SKIP|T[O]DO)\b.*)?$'), lambda m: 'skip' if m[3] else 'fail' if m[1] == 'not ok' else 'pass'),
           (re.compile(r'^\s*([✔✓√✖✗✕×﹣○↓])\s+(?:skipped\s+)?(.*?)(?:\s+\(?[\d.]+\s?m?s\)?)?(?:\s+# (SKIP|T[O]DO)\b.*)?$'), lambda m: 'skip' if m[3] or m[1] in '﹣○↓' else 'pass' if m[1] in '✔✓√' else 'fail'),
           (re.compile(r'^\S*?::()(?:\w+::)*(\w+)(?:\[.*\])? (PASSED|FAILED|SKIPPED|ERROR|XFAIL)\b'), lambda m: {'PASSED': 'pass', 'SKIPPED': 'skip', 'XFAIL': 'skip'}.get(m[3], 'fail')),
           (re.compile(r'^()(test_\w+) \(.*\).* \.\.\. (ok|FAIL|ERROR|skipped)'), lambda m: {'ok': 'pass', 'skipped': 'skip'}.get(m[3], 'fail')))
FILE_RESULT = re.compile(r'^\s*(PASS|FAIL|✓|✗|×|❯)\s+(?:\S+ › )?(\S+\.\w+)(?=\s|$)')


def results(log):
    names, files = {}, {}
    for line in re.sub(r'\x1b\[[0-9;]*m', '', log).split('\n'):
        f = FILE_RESULT.match(line)
        if f: files.setdefault(f[2], set()).add('pass' if f[1] in 'PASS✓' else 'fail')
        for rx, verdict in RESULTS:
            m = rx.match(line)
            if m: names.setdefault(unescape(m[2]).strip(), set()).add(verdict(m)); break
    return names, files


def ran(tree, tag, names, files):
    """(refusal or None, 'ran' | 'file' | 'unknown') for one named check, from the output of the test run."""
    path, want = split_check(tag)
    if not CHECK_FILE.search(path): return None, 'unknown'
    declared = test_file(tree, path)[1]; seen = [n for n in declared if n in names]
    whole = files.get(path, set())
    if want:
        got = names.get(want[-1])
        if got: return (None, 'ran') if 'pass' in got and 'fail' not in got else ('its check "%s" in %s %s in this test run' % (want[-1], path, 'failed' if 'fail' in got else 'was skipped'), '')
        if want[-1] in declared and any('pass' in names[n] for n in seen): return 'its check "%s" did not run, although other tests of %s did' % (want[-1], path), ''
    elif seen:
        if any('fail' in names[n] for n in seen): return 'a test of its check %s failed in this test run' % path, ''
        if all(names[n] == {'skip'} for n in seen): return 'every test of its check %s was skipped in this test run' % path, ''
        return None, 'ran'
    if 'fail' in whole: return 'its check %s failed in this test run' % path, ''
    return None, 'file' if whole and want else 'ran' if whole else 'unknown'


def after(since):
    tree = Tree(ROOT, 'HEAD'); text = tree.text(REQ)
    if text is None: return 0
    refused, tally, unknown = [], {'ran': 0, 'file': 0, 'unknown': 0}, []
    rows = [r for r in rows_of(text).values() if r.ticked]
    names, files = results(test_logs(since)) if any(r.checks for r in rows) else ({}, {})
    for r in rows:
        if 'walk' in r.tags and r.face != 'none':
            for i in walked(tree, r.tags['walk']):
                why = walk_record(tree, i) and stale(tree, i)
                if why: refused.append('%s: %s, or open the row again with [built, walk owed]' % (r.key, why)); break
        for c in r.checks:
            why, how = ran(tree, c, names, files)
            if why: refused.append('%s: %s' % (r.key, why))
            else:
                tally[how] += 1
                if how == 'unknown': unknown.append(r.key)
    tree.close()
    if sum(tally.values()): print('row-gate: named checks of ticked rows: %d seen to run and pass; %d whose file passed, while the output does not name the test; %d NOT KNOWN%s'
        % (tally['ran'], tally['file'], tally['unknown'], ' (this run left no output that shows them, so only that they exist and are not skipped was checked): ' + few(unknown) if unknown else ''))
    if not refused: return 0
    print('row-gate: REFUSED\n  ' + '\n  '.join(refused[:40]), file=sys.stderr); return 1


# ---- a first guess of the face, and of the check of an old tick ---------------------------------------------------------------------
USER = re.compile(r'''\b(screens?|pages?|buttons?|taps?|tapped|clicks?|swipes?|types? in|typed|e-?mails?|sms|notifications?|push notice|toasts?|banners?|modals?|sheets?|popups?|dialogs?|forms?|'''
  r'''dashboards?|widgets?|menus?|sidebars?|tabs?|icons?|images?|photos?|avatars?|animations?|fonts?|typography|colou?rs?|dark mode|light mode|layouts?|checkout|onboarding|sign-?in|login|sign-?up|'''
  r'''watch face|complications?|haptics?|voices?|sounds?|audio|spoken|plays?|displays?|displayed|shows?|shown|sees?|visible|prints?|printed|cli|command line|terminal|reports?|messages?|chats?|'''
  r'''search box|maps?|calendars?|receipts?|invoices?|customers?|users?|readers?|visitors?|wearers?|homepage|website|headlines?|copy|captions?|home ?screen|empty state|loading|skeletons?)\b''', re.I)
NONE = re.compile(r'''\b(backend-only|backend|rls|migrations?|index(?:es)?|triggers?|constraints?|schemas?|database|sql|rpcs?|unit tests?|tests?|test suite|fixtures?|mutations?|coverage|ci|workflows?|lint(?:er)?|'''
  r'''gates?|hooks?|refactor(?:ed|ing)?|modules?|docs?|readme|documentation|tooling|scripts?|cron|launchd|launchagents?|pm2|backups?|branch(?:es)?|merges?|merged|commits?|repo(?:sitory|s)?|ledger|rows?|'''
  r'''requirements?|dependenc(?:y|ies)|secrets?|credentials|internal|polic(?:y|ies)|sessions?|agents?|coordinator|runners?|traffic control|audits?|architecture|type ?check|adapters?|cache|queue|logs?|'''
  r'''records?|licen[cs]es?|github|issues?|pull requests?|roadmap|milestones?|planning|enforced|vendor|contracts?)\b''', re.I)
SURFACE = re.compile(r'\bsurface:\s*([^.;\n]{1,140})', re.I)
NAMED = re.compile(r'(?:[\w@.()\[\]-]+/)*[\w@.-]+\.\w+')


def guess(row):
    """(user | none | unsure, the words that led to it)."""
    def seen(rx, s): return list(dict.fromkeys(m.lower() for m in rx.findall(s)))
    m = SURFACE.search(row.text)
    if m:
        s = m[1].strip()
        if re.match(r'(backend-only|backend|none|internal|n/?a\b|tests?\b)|.*\bno screen\b', s, re.I): return 'none', ['Surface: ' + s[:50]]
        u, n = seen(USER, s), seen(NONE, s)
        if len(u) != len(n): return ('user' if len(u) > len(n) else 'none'), ['Surface: ' + s[:50]]
    text = re.split(r'\s(?:—|·)\s*(?:check|planned|owed|source):', row.text)[0]  # the names of tests and source files say nothing about a face
    u, n = seen(USER, text), seen(NONE, text)
    return ('user' if len(u) > len(n) else 'none' if len(n) > len(u) else 'unsure'), u[:6] + (['against:'] + n[:6] if u and n else n[:6])


def guess_check(tree, row):
    """The check an old tick already names in its text, when that file is really there and the check would count."""
    best = None
    for m in NAMED.finditer(row.text):
        path = m[0]
        if path.startswith('/') or not CHECK_FILE.search(path) or '/' not in path or not re.search(r'\.\w*[a-z]\w*$', path) or path.endswith(('.md', '.json', '.txt', '.png')) or tree.read(path) is None: continue
        rest = re.match(r'`?\s*(?:›|>|::)\s*[`"“]?(.*)', row.text[m.end():])
        name = max((n for n in test_file(tree, path)[1] if n and rest[1].startswith(n)), key=len, default=None) if rest else None
        tag = path + (' › ' + name if name else '')
        if check_problem(tree, tag) is None and (best is None or (name and '›' not in best)): best = tag
    return best


# ---- commands ----------------------------------------------------------------------------------------------------------------------
class Nothing(Tree):
    """A requirements file on its own, or no main to compare with: nothing can be read, so no evidence counts."""
    def __init__(self): super().__init__('/nonexistent')
    def _read(self, path): return None


def projects(paths):
    """(name, tree, rows or None) for project folders and for requirement files on their own."""
    for p in paths or [ROOT]:
        if os.path.isfile(p):
            with open(p, encoding='utf8', errors='surrogateescape') as f: yield os.path.splitext(os.path.basename(p))[0], Nothing(), rows_of(f.read())
        else:
            t = Tree(os.path.abspath(p)); text = t.text(REQ)
            yield os.path.basename(os.path.realpath(p)), t, None if text is None else rows_of(text)


def live(tree, row): return row.ticked and not lacks(tree, row) and not ('walk' in row.tags and any(stale(tree, i) for i in walked(tree, row.tags['walk'])))


def status(paths):
    cols = ('rows', 'user-facing', 'done (full rule)', 'live proof', 'built, walk owed', 'untagged', 'ticked, not proven', 'ticked, no check'); total = [0] * len(cols); lines = []
    for name, tree, rows in projects(paths):
        if rows is None: print('%s: no %s' % (name, REQ)); continue
        c = count(tree, rows); v = [c['rows'], c['user'], c['done'], sum(live(tree, r) for r in rows.values()), c['owed'], c['untagged'], len(c['debt']), c['unnamed']]
        total = [a + b for a, b in zip(total, v)]; lines.append((name, v))
    if len(lines) > 1: lines.append(('TOTAL', total))
    if lines: print('%-26s' % 'project' + ''.join('%20s' % x for x in cols))
    for name, v in lines: print('%-26s' % name + ''.join('%20d' % x for x in v))
    return 0


def proofs(files):
    """What protects each ticked row; with files, only the rows that one of them (a test file, or a product file a walk is about) protects."""
    tree = Tree(ROOT); shown = 0; files = [os.path.normpath(f) for f in files]
    def about(i):
        rec = walk_record(tree, i); e = obj(effect(rec, i)) if rec else {}
        return [c.rstrip('/') for c in obj(tree.features().get(i)).get('covers') or []] + list(obj(obj(e.get('closure')).get('files')))
    for r in rows_of(tree.text(REQ)).values():
        if not r.ticked or not (r.checks or 'walk' in r.tags): continue
        ids = walked(tree, r.tags.get('walk', ''))
        if files:
            mine = {split_check(c)[0] for c in r.checks} | {p.split('::')[0] for i in ids for p in about(i)}
            if not any(f == m or f.startswith(m + '/') for f in files for m in mine): continue
        shown += 1; print('%s\t%s\t%s' % (r.key, ' | '.join(r.checks) or '-', 'walk: ' + ', '.join(ids) if ids else '-'))
    print('%d ticked row(s)%s' % (shown, ' protected by ' + ', '.join(files) if files else ' name a proof'), file=sys.stderr)
    return 0


def debt():
    tree = Tree(ROOT); rows = rows_of(tree.text(REQ)); c = count(tree, rows)
    for kind, say in (('debt_user', 'user-facing'), ('debt_check', 'not user-facing'), ('debt_unsaid', 'does not say')):
        for k in c[kind]: print('%s\t%s\t%s' % (k, say, '; '.join(w for _, w in lacks(tree, rows[k]))))
    return 0


def suggest(paths):
    tally = {}
    for name, tree, rows in projects(paths):
        if rows is None: print('%s: no %s' % (name, REQ)); continue
        n = tally.setdefault(name, {'user': 0, 'none': 0, 'unsure': 0, 'checks': 0})
        for r in rows.values():
            check = guess_check(tree, r) if r.ticked and not r.checks else None
            if check: n['checks'] += 1
            if not r.face_problem() and not check: continue
            g, why = guess(r) if r.face_problem() else (r.face, ['it says so'])
            if r.face_problem(): n[g] += 1
            print('%s\t%s%s\t%s\t%s\t%s' % (name, r.key, ' (ticked)' if r.ticked else '', g, ', '.join(why) or 'no telling words', '[check: %s]' % check if check else ''))
    for name, n in list(tally.items()) + ([('TOTAL', {k: sum(t[k] for t in tally.values()) for k in ('user', 'none', 'unsure', 'checks')})] if len(tally) > 1 else []):
        print('%s: untagged %d: user %d, none %d, unsure %d; old ticks whose text names a check that exists: %d (guesses; a person or session confirms each)' % (name, n['user'] + n['none'] + n['unsure'], n['user'], n['none'], n['unsure'], n['checks']), file=sys.stderr)
    return 0


if __name__ == '__main__':
    for s in (sys.stdout, sys.stderr): s.reconfigure(encoding='utf8', errors='surrogateescape')
    a = sys.argv[1:]; ROOT = (git('.', 'rev-parse', '--show-toplevel') or os.getcwd()).rstrip('\n')
    try:
        if not a: sys.exit(gate())
        if a[0] == 'after' and len(a) == 2 and a[1].isdigit(): sys.exit(after(int(a[1])))
        if a[:2] == ['status', '--proofs']: sys.exit(proofs(a[2:]))
        if a[0] == 'status': sys.exit(status(a[1:]))
        if a[0] in ('--suggest', 'suggest'): sys.exit(suggest(a[1:]))
        if a == ['debt']: sys.exit(debt())
    except CannotJudge as e: print('row-gate: %s. A check that cannot run is not a pass.' % e, file=sys.stderr); sys.exit(2)
    except BrokenPipeError: os._exit(0)  # the reader (head, less) closed the output
    print(__doc__, file=sys.stderr); sys.exit(2)
