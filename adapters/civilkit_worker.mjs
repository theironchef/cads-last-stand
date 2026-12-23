// CivilKit worker for the cads-last-stand adapter: builds each item's neutral recipe with the CivilKit kernel
// (the wasm kernel through @ck/kernel-client, driven with plain regen / massProps / probe / describe / distance /
// section / clearance / interference requests) and writes one observation per item.
//
//   node civilkit_worker.mjs --kernel-dist <kernel packages/dist> --wasm <ck_wasm.wasm>
//   stdin:  one JSON item per line: {"id": "...", "build": [...]}
//   stdout: one JSON observation per line (the adapter adds adapter/version/seconds)
//
// The worker never reads `expected`, `accept`, `class`, `alts`, `traps` or `reference`; it sees only the recipe.
// Steps are built with the kernel's own features; a step the worker has no command for makes the item `unsupported`.
import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';
import { join } from 'node:path';
import { createInterface } from 'node:readline';

const args = {};
for (let i = 2; i < process.argv.length; i++) {
  const a = process.argv[i];
  if (a.startsWith('--')) { args[a.slice(2)] = process.argv[i + 1]; i++; }
}
const dist = args['kernel-dist'] || process.env.CK_KERNEL_DIST;
const wasm = args['wasm'] || process.env.CK_WASM;
const kernelUrl = args['kernel-url'] || process.env.CK_KERNEL_URL || '';
// --no-effect-ok 1: pass the kernel's noEffectOk regen option. Off by default, so the
// default regen message is unchanged.
const noEffectOk = args['no-effect-ok'] === '1';
if (!dist || (!wasm && !kernelUrl)) { process.stderr.write('usage: civilkit_worker.mjs --kernel-dist DIR (--wasm FILE | --kernel-url URL)\n'); process.exit(2); }
const { meshFromBody } = await import(pathToFileURL(join(dist, 'render/src/mesh.js')).href);
// the kernel: the wasm in a Node worker (default), or the native kernel service (ck-native) over HTTP when a URL is given
let kernel;
if (kernelUrl) {
  const { NativeKernel } = await import(pathToFileURL(join(dist, 'kernel-client/src/native.js')).href);
  const token = args['kernel-token'] || process.env.CK_KERNEL_TOKEN || '';
  kernel = await NativeKernel.connect({ url: kernelUrl, token, timeoutMs: 0, keepAliveMs: 0 });
} else {
  const { createWorkerKernel } = await import(pathToFileURL(join(dist, 'kernel-client/src/worker.js')).href);
  kernel = await createWorkerKernel(wasm);
}
const TAG = 'item';
const ADAPTER = 'civilkit';

class Unsupported extends Error {}
class Refusal extends Error {}
class Crash extends Error {}

// ---------------------------------------------------------------- vector helpers
const num = (v) => { const x = Number(v); if (!Number.isFinite(x)) throw new Unsupported(`not a number: ${v}`); return x; };
const v3 = (a) => { if (!Array.isArray(a) || a.length !== 3) throw new Unsupported('expected 3 numbers'); return [num(a[0]), num(a[1]), num(a[2])]; };
const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const mul = (a, s) => [a[0] * s, a[1] * s, a[2] * s];
const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const len = (a) => Math.hypot(a[0], a[1], a[2]);
const norm = (a) => { const l = len(a); if (!(l > 1e-12)) throw new Unsupported('a zero-length direction'); return [a[0] / l, a[1] / l, a[2] / l]; };
const AXES = { '+x': [1, 0, 0], '+y': [0, 1, 0], '+z': [0, 0, 1], '-x': [-1, 0, 0], '-y': [0, -1, 0], '-z': [0, 0, -1], x: [1, 0, 0], y: [0, 1, 0], z: [0, 0, 1] };
const axisVec = (a) => (typeof a === 'string' ? (AXES[a] ?? (() => { throw new Unsupported(`axis ${a}`); })()) : norm(v3(a)));
/** a unit vector perpendicular to a */
const perp = (a) => norm(cross(a, Math.abs(a[0]) < 0.9 ? [1, 0, 0] : [0, 1, 0]));

// ---------------------------------------------------------------- builder
class Builder {
  constructor() { this.reset(); }
  reset() {
    this.features = []; this.seq = 1; this.stepName = new Map(); this.bodyNames = new Set(); this.body = null; this.surfaces = []; this.item = null; this.sweepSheets = new Map(); this.pendingSweeps = new Map(); this.nextOp = null; this.frames = []; this.blobs = {};
    this.solveSketches = false; this.lastResult = null;
    this.history = []; this.redo = [];
  }
  doc() {
    const d = { format: 'ck-part', version: 1, name: 'item', features: this.features, seq: this.seq, rollback: null, material: 'steel', counters: {} };
    if (Object.keys(this.blobs).length) d.blobs = this.blobs;
    return d;
  }
  /** a copy of the document state before a recipe step (for undo / redo) */
  snapshot() {
    return {
      features: JSON.parse(JSON.stringify(this.features)),
      seq: this.seq, stepName: new Map(this.stepName), bodyNames: new Set(this.bodyNames),
      body: this.body, surfaces: this.surfaces, solveSketches: this.solveSketches,
      frames: this.frames, blobs: this.blobs,
    };
  }
  restore(sn) {
    this.features = JSON.parse(JSON.stringify(sn.features));
    this.seq = sn.seq; this.stepName = new Map(sn.stepName); this.bodyNames = new Set(sn.bodyNames);
    this.body = sn.body; this.surfaces = sn.surfaces; this.solveSketches = sn.solveSketches;
    this.frames = sn.frames; this.blobs = sn.blobs;
  }
  nextId() { return 'F' + (this.seq++); }
  /** add a feature (id filled in) and register a step's name against it */
  add(f, step) {
    const fid = this.nextId();
    this.features.push({ id: fid, ...f });
    if (step && typeof step.name === 'string' && step.name) this.stepName.set(step.name, fid);
    return fid;
  }
  async regen() {
    const msg = { type: 'regen', tag: TAG, part: this.doc() };
    const opts = {};
    if (this.solveSketches) opts.solveSketches = true;
    if (noEffectOk) opts.noEffectOk = true;
    if (Object.keys(opts).length) msg.opts = opts;
    const r = await kernel.request(msg);
    if (r.trap) throw new Crash('kernel trap: ' + String(r.trap).slice(0, 300));
    if (!r.ok || !r.result) throw new Crash('kernel error: ' + String(typeof r.error === 'string' ? r.error : JSON.stringify(r.error ?? 'regen failed')).slice(0, 300));
    const errs = r.result.errors || [];
    if (errs.length) {
      const codes = errs.map((e) => (Array.isArray(e) ? e[1] : e)?.code ?? '');
      if (codes.includes('unsupported') || codes.includes('notImplemented')) throw new Unsupported('the kernel does not support this step (' + codes.join(', ') + ')');
      throw new Refusal(fmtErrors(errs));
    }
    this.body = r.result.body || null;
    this.surfaces = r.result.surfaces || [];
    this.lastResult = r.result;
    this.frames = r.result.frames || [];
    if (this.solveSketches) {
      const bad = [];
      for (const entry of r.result.sketches || []) {
        const [sid, obj] = Array.isArray(entry) ? entry : [entry?.id, entry];
        const st = obj?.status;
        if (st && st.solved === false) {
          const why = (st.conflicts || []).join(',') || (st.problems || []).map((pr) => pr.code || pr.message || '').filter(Boolean).join(',') || 'no solution';
          bad.push(`${sid}: ${why}`);
        }
      }
      if (bad.length) throw new Refusal('the sketch solver could not satisfy the constraints (' + bad.join('; ') + ')');
    }    return this.body;
  }
  async req(msg) {
    const r = await kernel.request({ tag: TAG, ...msg });
    if (r.trap) throw new Crash('kernel trap: ' + String(r.trap).slice(0, 300));
    if (!r.ok) { const e = typeof r.error === 'string' ? r.error : JSON.stringify(r.error ?? 'request failed'); throw new Refusal(msg.type + ': ' + String(e).slice(0, 300)); }
    return r.result;
  }
  /** frame plane from origin, x direction and y direction (z = x × y); returns the feature id */
  framePlane(origin, xDir, yDir) {
    return this.add({ type: 'plane', name: 'Plane', mode: 'frame', origin, xDir, yDir, visible: false });
  }
  /** plane from a recipe plane {point, x, normal}: sketch y = normal × x */
  recipePlane(pl) {
    const point = v3(pl.point), x = norm(v3(pl.x)), n = norm(v3(pl.normal));
    const y = cross(n, x);
    const id = this.framePlane(point, x, y);
    return { ref: { kind: 'feature', id }, id };
  }
  /** a plane feature through a point with a normal (arbitrary x) */
  normalPlane(point, normal) {
    const n = norm(normal), x = perp(n), y = cross(n, x);
    return this.framePlane(point, x, y);
  }
  addSketch(planeRef, points, entities, name, constraints) {
    const cs = Array.isArray(constraints) ? constraints : [];
    if (cs.length) this.solveSketches = true;
    return this.add({ type: 'sketch', name: name ?? 'Sketch', plane: planeRef, points, entities, constraints: cs });
  }
  /** nearest edge to a pick point; returns the kernel's edge reference {faces, at} */
  pickEdge(pick) {
    const p = v3(pick.point);
    if (!this.body || !Array.isArray(this.body.edges) || !this.body.edges.length) throw new Refusal('no edges to pick');
    let best = null, bd = Infinity;
    for (const e of this.body.edges) {
      if (!Array.isArray(e.pts) || e.pts.length < 2) continue;
      let d = Infinity;
      for (let i = 0; i + 1 < e.pts.length; i++) d = Math.min(d, segDist(p, e.pts[i], e.pts[i + 1]));
      if (e.pts.length === 1) d = Math.min(d, len(sub(p, e.pts[0])));
      if (d < bd) { bd = d; best = e; }
    }
    if (!best || !Array.isArray(best.faces) || best.faces.length < 2) throw new Unsupported('edge pick: no edge with two faces near the point');
    return { faces: best.faces.slice(0, 2), at: best.mid ?? best.pts[0], key: best.key };
  }
  async pickFace(pick, _bodyName) {
    const p = v3(pick.point);
    const res = await this.req({ type: 'probe', points: [p] });
    const pt = (res.points || [])[0];
    if (!pt || !pt.face) throw new Refusal('no face at the pick point');
    return pt.face;
  }
  /** the lump (body) index of each face id, from the regen body (faceBody[i] is the body of faces[i]) */
  faceLumps() {
    const b = this.body;
    if (!b || !Array.isArray(b.faces) || !Array.isArray(b.faceBody)) return null;
    const m = new Map();
    b.faces.forEach((f, i) => m.set(f.id, b.faceBody[i]));
    return m;
  }
  bodyIndex(name) {
    const names = this.body?.bodyNames;
    if (!Array.isArray(names)) return -1;
    const i = names.indexOf(name);
    if (i >= 0) return i;
    // lumps unnamed in the list: a name may still be missing; fall back to -1
    return -1;
  }
  async pickFaces(picks, bodyName) { const out = []; for (const pk of picks) out.push(await this.pickFace(pk, bodyName)); return out; }
}

function segDist(p, a, b) {
  const ab = sub(b, a), ap = sub(p, a);
  const l2 = dot(ab, ab);
  const t = l2 > 0 ? Math.max(0, Math.min(1, dot(ap, ab) / l2)) : 0;
  return len(sub(p, add(a, mul(ab, t))));
}
function fmtErrors(errs) {
  return errs.map((e) => {
    const [fid, er] = Array.isArray(e) ? e : [e?.feature ?? e?.id ?? '', e];
    const code = er?.code ?? er?.message ?? 'error';
    const params = er?.params ? ' ' + JSON.stringify(er.params).slice(0, 160) : '';
    return `${fid ? fid + ' ' : ''}${code}${params}`;
  }).join('; ').slice(0, 400);
}

// ---------------------------------------------------------------- recipe steps

const profileKinds = (prof) => {
  if (!prof || typeof prof !== 'object') throw new Unsupported('missing profile');
  return prof.kind;
};

// ---- exact rational arithmetic (BigInt fractions) for sketch offsets
const bAbs = (n) => (n < 0n ? -n : n);
function bGcd(a, b) { a = bAbs(a); b = bAbs(b); while (b) { const t = a % b; a = b; b = t; } return a; }
function R(n, d = 1n) { if (d === 0n) throw new Unsupported('a zero denominator'); if (d < 0n) { n = -n; d = -d; } const g = bGcd(n, d) || 1n; return [n / g, d / g]; }
const rAdd = (a, b) => R(a[0] * b[1] + b[0] * a[1], a[1] * b[1]);
const rSub = (a, b) => R(a[0] * b[1] - b[0] * a[1], a[1] * b[1]);
const rMul = (a, b) => R(a[0] * b[0], a[1] * b[1]);
const rDiv = (a, b) => { if (b[0] === 0n) throw new Unsupported('a zero divisor'); return R(a[0] * b[1], a[1] * b[0]); };
const rNeg = (a) => [-a[0], a[1]];
const rEq = (a, b) => a[0] === b[0] && a[1] === b[1];
function bSqrt(n) {
  if (n < 0n) return null;
  if (n < 2n) return n;
  let x = 1n << BigInt((n.toString(2).length + 1) >> 1);
  for (;;) { const y = (x + n / x) >> 1n; if (y >= x) return x * x === n ? x : null; x = y; }
}
function rSqrt(a) { const n = bSqrt(a[0]), d = bSqrt(a[1]); return n === null || d === null ? null : R(n, d); }
function parseDec(v) {
  const s = typeof v === 'string' ? v.trim() : String(v);
  const m = /^([+-]?)(\d+)(?:\.(\d+))?(?:[eE]([+-]?\d+))?$/.exec(s);
  if (!m) throw new Unsupported(`not a decimal number: ${v}`);
  const sign = m[1] === '-' ? -1n : 1n;
  const frac = m[3] || '';
  let n = BigInt(m[2] + frac);
  let d = 10n ** BigInt(frac.length);
  const e = m[4] ? parseInt(m[4], 10) : 0;
  if (e > 0) n *= 10n ** BigInt(e); else if (e < 0) d *= 10n ** BigInt(-e);
  return R(sign * n, d);
}
const rNum = (a) => Number(a[0]) / Number(a[1]);

/** the sharp-corner offset of a CCW polygon by d (negative: inward); exact rational arithmetic */
function offsetPolygon(prof) {
  const base = prof.of;
  if (!base || base.kind !== 'polygon') throw new Unsupported(`offset of profile kind ${base?.kind}`);
  const d = parseDec(prof.d);
  let pts = [];
  for (const p of base.points || []) {
    const q = [parseDec(p[0]), parseDec(p[1])];
    const last = pts[pts.length - 1];
    if (last && rEq(last[0], q[0]) && rEq(last[1], q[1])) continue;
    pts.push(q);
  }
  while (pts.length > 1 && rEq(pts[0][0], pts[pts.length - 1][0]) && rEq(pts[0][1], pts[pts.length - 1][1])) pts.pop();
  // drop collinear points between straight segments
  for (let changed = true; changed && pts.length > 3;) {
    changed = false;
    for (let i = 0; i < pts.length; i++) {
      const a = pts[(i - 1 + pts.length) % pts.length], b = pts[i], c = pts[(i + 1) % pts.length];
      const ux = rSub(b[0], a[0]), uy = rSub(b[1], a[1]), vx = rSub(c[0], b[0]), vy = rSub(c[1], b[1]);
      if (rEq(rSub(rMul(ux, vy), rMul(uy, vx)), [0n, 1n])) { pts.splice(i, 1); changed = true; break; }
    }
  }
  if (pts.length < 3) throw new Unsupported('offset of a degenerate polygon');
  const area2 = (ps) => {
    let s = [0n, 1n];
    for (let i = 0; i < ps.length; i++) { const a = ps[i], b = ps[(i + 1) % ps.length]; s = rAdd(s, rSub(rMul(a[0], b[1]), rMul(b[0], a[1]))); }
    return s;
  };
  let ar = area2(pts);
  if (ar[0] === 0n) throw new Unsupported('offset of a zero-area polygon');
  if (ar[0] < 0n) pts.reverse();
  const n = pts.length;
  const dirs = [], lines = [];
  for (let i = 0; i < n; i++) {
    const a = pts[i], c = pts[(i + 1) % n];
    const dx = rSub(c[0], a[0]), dy = rSub(c[1], a[1]);
    const L = rSqrt(rAdd(rMul(dx, dx), rMul(dy, dy)));
    if (!L) throw new Unsupported('offset of a polygon with an irrational side length');
    // outward unit normal of a CCW edge direction: (dy, -dx) / L
    const nx = rDiv(dy, L), ny = rNeg(rDiv(dx, L));
    lines.push({ p: [rAdd(a[0], rMul(d, nx)), rAdd(a[1], rMul(d, ny))], dir: [dx, dy] });
    dirs.push([dx, dy]);
  }
  const out = [];
  for (let i = 0; i < n; i++) {
    const l1 = lines[(i - 1 + n) % n], l2 = lines[i];
    const det = rSub(rMul(l1.dir[0], l2.dir[1]), rMul(l1.dir[1], l2.dir[0]));
    if (det[0] === 0n) throw new Unsupported('offset: neighbouring sides are parallel');
    const rx = rSub(l2.p[0], l1.p[0]), ry = rSub(l2.p[1], l1.p[1]);
    const t = rDiv(rSub(rMul(rx, l2.dir[1]), rMul(ry, l2.dir[0])), det);
    out.push([rAdd(l1.p[0], rMul(t, l1.dir[0])), rAdd(l1.p[1], rMul(t, l1.dir[1]))]);
  }
  // every side of the offset must keep its direction and enclose a positive area
  for (let i = 0; i < n; i++) {
    const a = out[i], c = out[(i + 1) % n];
    const dot = rAdd(rMul(rSub(c[0], a[0]), dirs[i][0]), rMul(rSub(c[1], a[1]), dirs[i][1]));
    if (dot[0] <= 0n) throw new Refusal('the offset leaves no profile');
  }
  if (area2(out)[0] <= 0n) throw new Refusal('the offset leaves no profile');
  return out.map((p) => [rNum(p[0]), rNum(p[1])]);
}

/** sketch entities for a recipe profile; returns {points, entities, constraints?} in sketch coordinates */
function profileGeometry(prof) {
  const k = profileKinds(prof);
  if (k === 'polygon') {
    const pts = prof.points.map((p) => [num(p[0]), num(p[1])]);
    const points = pts.map((p, i) => ({ id: `p${i + 1}`, x: p[0], y: p[1] }));
    const entities = pts.map((_, i) => ({ id: `e${i + 1}`, type: 'line', p1: `p${i + 1}`, p2: `p${((i + 1) % pts.length) + 1}` }));
    return { points, entities };
  }
  if (k === 'offset') return sketchPoly(offsetPolygon(prof));
  if (k === 'constrained') {
    const pts = (prof.points || []).map((p) => [num(p[0]), num(p[1])]);
    if (pts.length < 3) throw new Unsupported('constrained profile with fewer than three points');
    const r = sketchPoly(pts);
    const constraints = [];
    for (const c of prof.constraints || []) {
      const id = `k${constraints.length + 1}`;
      const lineOf = (v) => { const i = num(v); if (!Number.isInteger(i) || i < 0 || i >= pts.length) throw new Unsupported('a sketch constraint on a line out of range'); return i; };
      if (c.type === 'length') {
        const i = lineOf(c.line);
        constraints.push({ id, type: 'distance', refs: [`p${i + 1}`, `p${((i + 1) % pts.length) + 1}`], value: num(c.value) });
      } else if (c.type === 'equal' || c.type === 'perpendicular' || c.type === 'parallel') {
        const ls = c.lines || [];
        if (ls.length !== 2) throw new Unsupported(`sketch ${c.type} constraint needs two lines`);
        const i = lineOf(ls[0]), j = lineOf(ls[1]);
        constraints.push({ id, type: c.type, refs: [`e${i + 1}`, `e${j + 1}`] });
      } else throw new Unsupported(`sketch constraint ${c.type}`);
    }
    return { ...r, constraints };
  }
  if (k === 'circle') {
    const c = prof.center ? [num(prof.center[0]), num(prof.center[1])] : [0, 0];
    return { points: [{ id: 'c1', x: c[0], y: c[1] }], entities: [{ id: 'e1', type: 'circle', c: 'c1', r: num(prof.r) }] };
  }
  if (k === 'halfdisc') {
    // the half of the disc on the +u side of the diameter parallel to v: arc from (cu, cv - r) to (cu, cv + r) counter-clockwise, then the diameter
    const c = prof.center ? [num(prof.center[0]), num(prof.center[1])] : [0, 0], r = num(prof.r);
    return {
      points: [{ id: 'c1', x: c[0], y: c[1] }, { id: 'p1', x: c[0], y: c[1] - r }, { id: 'p2', x: c[0], y: c[1] + r }],
      entities: [{ id: 'e1', type: 'arc', c: 'c1', p1: 'p1', p2: 'p2' }, { id: 'e2', type: 'line', p1: 'p2', p2: 'p1' }],
    };
  }
  throw new Unsupported(`profile kind ${k}`);
}

const opOf = (mode) => {
  switch (mode ?? 'new') {
    case 'new': return 'newBody';
    case 'join': return 'add';
    case 'cut': return 'cut';
    case 'intersect': return 'intersect';
    default: throw new Unsupported(`mode ${mode}`);
  }
};
/** the op/body/target fields a solid-making recipe step shares */
function combineFields(b, st) {
  const op = opOf(st.mode);
  const f = { op };
  if (op === 'newBody') { if (typeof st.name === 'string' && st.name) { f.body = st.name; b.bodyNames.add(st.name); } }
  else if (typeof st.target === 'string' && st.target) f.target = [{ body: st.target }];
  return { op, fields: f, cut: op === 'cut' || op === 'intersect' };
}
const isCut = (st) => (st.mode ?? 'new') === 'cut' || st.mode === 'intersect';
/** extrude `flip` to send the tool along +normal (wantPlus) or -normal given the cut convention */
const extrudeFlip = (st, wantPlus) => (wantPlus ? isCut(st) : !isCut(st));

async function stepBox(b, st) {
  const min = v3(st.min), size = v3(st.size);
  const center = [min[0] + size[0] / 2, min[1] + size[1] / 2, min[2] + size[2] / 2];
  const { fields } = combineFields(b, st);
  b.add({ type: 'box', name: st.name ?? 'Box', ...fields, center, size }, st);
  await b.regen();
}
async function stepSphere(b, st) {
  const { fields } = combineFields(b, st);
  b.add({ type: 'sphere', name: st.name ?? 'Sphere', ...fields, center: v3(st.center), radius: num(st.r) }, st);
  await b.regen();
}
async function stepTorus(b, st) {
  const { fields } = combineFields(b, st);
  b.add({ type: 'torus', name: st.name ?? 'Torus', ...fields, center: v3(st.center), axis: axisVec(st.axis ?? '+z'), majorRadius: num(st.R), minorRadius: num(st.r) }, st);
  await b.regen();
}
async function stepCylinder(b, st) {
  const a = axisVec(st.axis), base = v3(st.base), h = num(st.h), r = num(st.r);
  const u = perp(a);
  const pl = b.framePlane(base, u, cross(a, u));   // z = u × (a × u) = a: the circle plane is square to the axis, extruded along it
  const geo = profileGeometry({ kind: 'circle', r });
  const sk = b.addSketch({ kind: 'feature', id: pl }, geo.points, geo.entities, st.name ?? 'Cylinder');
  const { fields } = combineFields(b, st);
  b.add({ type: 'extrude', name: st.name ?? 'Cylinder', ...fields, sketch: sk, end: 'blind', depth: h, ...(extrudeFlip(st, true) ? { flip: true } : {}) }, st);
  await b.regen();
}
async function stepCone(b, st) {
  const a = axisVec(st.axis), base = v3(st.base), h = num(st.h), r0 = num(st.r0), r1 = num(st.r1);
  const u = perp(a);
  // sketch plane: x = u (radial), y = a (along the axis); the profile sits at u >= 0, the axis line at u = 0
  const pf = b.framePlane(base, u, a);   // frames give z = x × y; here z = u × a is not needed by the revolve
  const pts = [[0, 0], [r0, 0], ...(r1 > 0 ? [[r1, h]] : []), [0, h]];
  const r = sketchPoly(pts, 'p');
  r.points.push({ id: 'a1', x: 0, y: 0, fixed: true }, { id: 'a2', x: 0, y: h });
  r.entities.push({ id: 'ax', type: 'line', p1: 'a1', p2: 'a2', construction: true });
  const sk = b.addSketch({ kind: 'feature', id: pf }, r.points, r.entities, st.name ?? 'Cone');
  const { fields } = combineFields(b, st);
  b.add({ type: 'revolve', name: st.name ?? 'Cone', ...fields, sketch: sk, axis: 'ax', end: 'blind', angle: 360 }, st);
  await b.regen();
}
function sketchPoly(pts, prefix = 'p', entPrefix = 'e') {
  const points = pts.map((p, i) => ({ id: `${prefix}${i + 1}`, x: p[0], y: p[1] }));
  const entities = pts.map((_, i) => ({ id: `${entPrefix}${i + 1}`, type: 'line', p1: `${prefix}${i + 1}`, p2: `${prefix}${((i + 1) % pts.length) + 1}` }));
  return { points, entities };
}

function draftField(taper) {
  if (taper === undefined || taper === null || num(taper) === 0) return {};
  const t = num(taper), deg = Math.abs(Math.atan(t)) * 180 / Math.PI;
  return t > 0 ? { draft: deg, draftOut: true } : { draft: deg };
}

async function stepExtrude(b, st) {
  const plane = b.recipePlane(st.plane);
  const geo = profileGeometry(st.profile);
  const sk = b.addSketch(plane.ref, geo.points, geo.entities, st.name ?? 'Sketch', geo.constraints);
  const d1 = num(st.d1 ?? 0), d2 = num(st.d2 ?? 0);
  const { fields } = combineFields(b, st);
  const df = draftField(st.taper);
  if (d1 > 0) {
    b.add({ type: 'extrude', name: st.name ?? 'Extrude', ...fields, sketch: sk, end: 'blind', depth: d1, ...(extrudeFlip(st, true) ? { flip: true } : {}), ...df }, st);
  }
  if (d2 > 0) {
    const fields2 = d1 > 0 ? { op: fields.op === 'newBody' ? 'add' : fields.op, ...(fields.target ? { target: fields.target } : {}) } : fields;
    b.add({ type: 'extrude', name: st.name ?? 'Extrude', ...fields2, sketch: sk, end: 'blind', depth: d2, ...(extrudeFlip(st, false) ? { flip: true } : {}), ...df }, d1 > 0 ? null : st);
  }
  if (!(d1 > 0) && !(d2 > 0)) throw new Unsupported('extrude with no depth');
  await b.regen();
}

async function stepRevolve(b, st) {
  const plane = b.recipePlane(st.plane);
  const geo = profileGeometry(st.profile);
  // the axis line in sketch coordinates: the recipe axis {point, dir} lies in the sketch plane
  const origin = v3(st.plane.point), x = norm(v3(st.plane.x)), n = norm(v3(st.plane.normal)), y = cross(n, x);
  const ap = sub(v3(st.axis.point), origin), ad = v3(st.axis.dir);
  const p0 = [dot(ap, x), dot(ap, y)];
  const d2 = [dot(ad, x), dot(ad, y)];
  const dl = Math.hypot(d2[0], d2[1]);
  if (!(dl > 1e-12)) throw new Unsupported('revolve axis square to the sketch plane');
  const span = bestSpan(geo.points, p0);
  const p1 = [p0[0] - d2[0] / dl * span, p0[1] - d2[1] / dl * span], p2 = [p0[0] + d2[0] / dl * span, p0[1] + d2[1] / dl * span];
  geo.points.push({ id: 'a1', x: p1[0], y: p1[1] }, { id: 'a2', x: p2[0], y: p2[1] });
  geo.entities.push({ id: 'ax', type: 'line', p1: 'a1', p2: 'a2', construction: true });
  const sk = b.addSketch(plane.ref, geo.points, geo.entities, st.name ?? 'Sketch', geo.constraints);
  const { fields } = combineFields(b, st);
  b.add({ type: 'revolve', name: st.name ?? 'Revolve', ...fields, sketch: sk, axis: 'ax', end: 'blind', angle: num(st.angle ?? 360) }, st);
  await b.regen();
}
function bestSpan(points, p0) {
  let m = 1;
  for (const p of points) m = Math.max(m, Math.hypot(p.x - p0[0], p.y - p0[1]));
  return m * 4 + 10;
}

async function stepFillet(b, st) {
  const edges = (st.edges || []).map((pk) => b.pickEdge(pk));
  if (!edges.length) throw new Refusal('fillet with no edges');
  b.add({ type: 'fillet', name: st.name ?? 'Fillet', radius: num(st.r), edges }, st);
  await b.regen();
}
async function stepChamfer(b, st) {
  const edges = (st.edges || []).map((pk) => b.pickEdge(pk));
  if (!edges.length) throw new Refusal('chamfer with no edges');
  const d1 = num(st.d1), d2 = st.d2 === undefined ? d1 : num(st.d2);
  const f = { type: 'chamfer', name: st.name ?? 'Chamfer', edges };
  if (st.d1_face) {
    const face = await b.pickFace(st.d1_face, st.body);
    Object.assign(f, { chamferType: 'distances', distance: d1, distance2: d2, face });
  } else if (d1 !== d2) {
    Object.assign(f, { chamferType: 'distances', distance: d1, distance2: d2 });
  } else {
    Object.assign(f, { chamferType: 'equal', distance: d1 });
  }
  b.add(f, st);
  await b.regen();
}
async function stepShell(b, st) {
  const picks = Array.isArray(st.open) ? st.open : [];
  const faces = await b.pickFaces(picks, st.body);
  b.add({ type: 'shell', name: st.name ?? 'Shell', faces, thickness: num(st.t) }, st);
  await b.regen();
}
async function stepHole(b, st) {
  const at = v3(st.at.point), dir = norm(v3(st.dir));
  // the hole drills along the sketch plane's -z: the plane's normal is -dir
  const n = mul(dir, -1), x = perp(n), y = cross(n, x);
  const pl = b.framePlane(at, x, y);
  const sk = b.addSketch({ kind: 'feature', id: pl }, [{ id: 'h1', x: 0, y: 0, fixed: true }], [{ id: 'e1', type: 'point', p: 'h1' }], st.name ?? 'Hole');
  const kind = st.kind ?? 'simple';
  const f = { type: 'hole', name: st.name ?? 'Hole', sketch: sk, end: st.depth === null || st.depth === undefined ? 'through' : 'blind', ...(st.depth !== null && st.depth !== undefined ? { depth: num(st.depth) } : {}) };
  if (st.body && b.bodyNames.size > 1) f.target = [{ body: st.body }];
  if (kind === 'simple') { f.kind = 'simple'; f.diameter = num(st.d); }
  else if (kind === 'counterbore') { f.kind = 'cbore'; f.diameter = num(st.d); if (st.cb_d !== undefined) f.cboreDiameter = num(st.cb_d); if (st.cb_depth !== undefined) f.cboreDepth = num(st.cb_depth); }
  else if (kind === 'countersink') { f.kind = 'csink'; f.diameter = num(st.d); if (st.cs_d !== undefined) f.cskDiameter = num(st.cs_d); }
  else throw new Unsupported(`hole kind ${kind}`);
  if (st.tip === 'cone') f.tip = true; else f.tip = false;
  b.add(f, st);
  await b.regen();
}
async function stepDraft(b, st) {
  const faces = await b.pickFaces(st.faces || [], st.body);
  if (!faces.length) throw new Refusal('draft with no faces');
  const neutral = st.neutral;
  const pl = b.normalPlane(v3(neutral.point), v3(neutral.normal));
  const angle = Math.atan(num(st.slope)) * 180 / Math.PI;
  b.add({ type: 'draft', name: st.name ?? 'Draft', faces, neutral: { kind: 'feature', id: pl }, angle }, st);
  await b.regen();
}
function seedOf(b, st) {
  const fid = b.stepName.get(st.feature);
  if (!fid) throw new Unsupported(`pattern seed ${st.feature} not found`);
  return fid;
}
async function stepPatternCircular(b, st) {
  const seed = seedOf(b, st);
  const ax = st.axis;
  const axis = typeof ax === 'string' ? { kind: 'axis', axis: ax.replace('+', '') } : { kind: 'axis', point: v3(ax.point), dir: norm(v3(ax.dir)) };
  b.add({ type: 'cpattern', name: st.name ?? 'Pattern', seeds: [seed], axis, count: num(st.count), angle: 360, equal: true }, st);
  await b.regen();
}
async function stepPatternLinear(b, st) {
  const seed = seedOf(b, st);
  const f = { type: 'lpattern', name: st.name ?? 'Pattern', seeds: [seed], dir: { kind: 'vector', dir: norm(v3(st.dir)) }, spacing: num(st.pitch), count: num(st.count) };
  if (st.dir2) { f.dir2 = { kind: 'vector', dir: norm(v3(st.dir2)) }; f.count2 = num(st.count2); f.spacing2 = num(st.pitch2); }
  b.add(f, st);
  await b.regen();
}
async function stepMirror(b, st) {
  if (st.join === false) throw new Unsupported('mirror without join');
  const pl = b.normalPlane(v3(st.plane.point), v3(st.plane.normal));
  b.add({ type: 'mirror', name: st.name ?? 'Mirror', seeds: [], plane: { kind: 'feature', id: pl }, body: true }, st);
  await b.regen();
}
async function stepMove(b, st) {
  const f = { type: 'moveBody', name: 'Move' };
  const R = st.rotation;
  if (R) {
    const m = R.map((row) => row.map(num));
    const tr = m[0][0] + m[1][1] + m[2][2];
    const c = Math.max(-1, Math.min(1, (tr - 1) / 2));
    const angle = Math.acos(c) * 180 / Math.PI;
    if (angle > 1e-9) {
      const ax = [m[2][1] - m[1][2], m[0][2] - m[2][0], m[1][0] - m[0][1]];
      const s = Math.hypot(...ax);
      if (s > 1e-9) f.rotate = { axis: norm(ax), origin: [0, 0, 0], angle };
      else throw new Unsupported('move: a 180-degree rotation matrix is not decomposed');
    }
  }
  const t = st.translation ? v3(st.translation) : [0, 0, 0];
  if (t.some((x) => Math.abs(x) > 0)) f.translate = t;
  if (!f.rotate && !f.translate) return;   // identity move
  b.add(f, st);
  await b.regen();
}
async function stepScale(b, st) {
  const factors = v3(st.factors);
  const uniform = Math.abs(factors[0] - factors[1]) <= 1e-12 && Math.abs(factors[1] - factors[2]) <= 1e-12;
  const about = v3(st.about?.point ?? [0, 0, 0]);
  const bodies = Array.isArray(st.bodies) ? st.bodies.map((n) => ({ body: n })) : undefined;
  b.add({ type: 'scale', name: 'Scale', factor: uniform ? factors[0] : factors, at: about, ...(bodies && bodies.length ? { bodies } : {}) }, st);
  await b.regen();
}
async function stepCombine(b, st) {
  const op = st.mode === 'cut' ? 'cut' : st.mode === 'join' ? 'union' : st.mode === 'intersect' ? 'intersect' : null;
  if (!op) throw new Unsupported(`combine ${st.mode}`);
  b.add({ type: 'combine', name: st.name ?? 'Combine', op, target: { body: st.target }, tools: [{ body: st.tool }] }, st);
  await b.regen();
}
async function stepOffsetFace(b, st) {
  const face = await b.pickFace(st.face, st.body);
  b.add({ type: 'moveFace', name: st.name ?? 'Move face', faces: [face], mode: 'offset', distance: num(st.d) }, st);
  await b.regen();
}
async function stepMoveFace(b, st) {
  const faces = await b.pickFaces(st.faces || [], st.body);
  if (!faces.length) throw new Refusal('move_face with no faces');
  b.add({ type: 'moveFace', name: st.name ?? 'Move face', faces, mode: 'translate', translate: v3(st.by) }, st);
  await b.regen();
}


// ---- more solid steps: chamfer angle, variable fillet, split, delete face, sweep, loft, roundtrip

/** the recipe's [x, y, z] distances reordered into the kernel's incident-edge arena order at the vertex nearest `at` */
function mapVertexDistances(body, at, d) {
  const edges = body?.edges;
  if (!Array.isArray(edges)) return d;
  let vp = null, bd = Infinity;
  for (const e of edges) {
    for (const p of [e.pts?.[0], e.pts?.[e.pts.length - 1]]) {
      if (!Array.isArray(p) || p.length !== 3) continue;
      const dd = len(sub(p, at));
      if (dd < bd) { bd = dd; vp = p; }
    }
  }
  if (!vp || bd > Math.max(1e-4, 1e-6 * Math.max(1, len(at)))) return d;
  const others = [];
  for (const e of edges) {
    const p0 = e.pts?.[0], p1 = e.pts?.[e.pts.length - 1];
    if (!Array.isArray(p0) || !Array.isArray(p1) || p0.length !== 3 || p1.length !== 3) continue;
    let other = null;
    if (len(sub(p0, vp)) < 1e-5 * Math.max(1, len(vp))) other = p1;
    else if (len(sub(p1, vp)) < 1e-5 * Math.max(1, len(vp))) other = p0;
    if (!other) continue;
    if (len(sub(other, vp)) < 1e-12) continue;
    others.push(other);
  }
  if (others.length !== 3) return d;
  const out = [], used = new Set();
  for (const other of others) {
    const v = sub(other, vp);
    const al = [Math.abs(v[0]), Math.abs(v[1]), Math.abs(v[2])];
    const ax = al.indexOf(Math.max(...al));
    if (used.has(ax)) return d;
    used.add(ax);
    out.push(d[ax]);
  }
  return out;
}
async function stepVertexChamfer(b, st) {
  const at = v3(st.vertex.point);
  const d = (st.d || []).map(num);
  if (d.length !== 3) throw new Unsupported('vertex_chamfer needs three distances');
  // the kernel takes distance / distance2 / distance3 along the three edges at the corner in arena order
  const kd = mapVertexDistances(b.body, at, d);
  b.add({ type: 'chamfer', name: st.name ?? 'Vertex chamfer', chamferType: 'vertex', at, distance: kd[0], distance2: kd[1], distance3: kd[2], edges: [] }, st);
  await b.regen();
}
async function stepFullRound(b, st) {
  const center = await b.pickFace(st.middle, st.body);
  const sides = st.sides || [];
  if (sides.length !== 2) throw new Unsupported('full_round needs two side faces');
  const side1 = await b.pickFace(sides[0], st.body);
  const side2 = await b.pickFace(sides[1], st.body);
  b.add({ type: 'fillet', name: st.name ?? 'Full round', filletType: 'fullRound', side1, center, side2 }, st);
  await b.regen();
}
async function stepStdHole(b, st) {
  const std = String(st.standard ?? '');
  let fit;
  if (std === 'ISO 2306') {
    if (st.fit && st.fit !== 'tap') throw new Unsupported(`std_hole ${std} fit ${st.fit}`);
    fit = 'tap';
  } else if (std === 'ISO 273') {
    fit = { fine: 'close', medium: 'normal', coarse: 'loose' }[st.fit];
    if (!fit) throw new Unsupported(`std_hole ${std} fit ${st.fit}`);
  } else throw new Unsupported(`std_hole standard ${std}`);
  const at = v3(st.at.point), dir = norm(v3(st.dir));
  const n = mul(dir, -1), x = perp(n), y = cross(n, x);
  const pl = b.framePlane(at, x, y);
  const sk = b.addSketch({ kind: 'feature', id: pl }, [{ id: 'h1', x: 0, y: 0, fixed: true }], [{ id: 'e1', type: 'point', p: 'h1' }], st.name ?? 'Hole');
  const blind = st.depth !== null && st.depth !== undefined;
  const f = { type: 'hole', name: st.name ?? 'Hole', sketch: sk, standard: std, size: String(st.size), fit, kind: 'simple', tip: false, end: blind ? 'blind' : 'through', ...(blind ? { depth: num(st.depth) } : {}) };
  if (st.body && b.bodyNames.size > 1) f.target = [{ body: st.body }];
  b.add(f, st);
  await b.regen();
}
async function stepSheetBase(b, st) {
  const plane = b.recipePlane(st.plane);
  const geo = profileGeometry(st.profile);
  const sk = b.addSketch(plane.ref, geo.points, geo.entities, st.name ?? 'Sheet', geo.constraints);
  b.add({ type: 'sheetRules', name: 'Rule', thickness: num(st.t), kFactor: num(st.k ?? 0.44), bendRadius: num(st.R ?? st.t) });
  b.add({ type: 'baseFlange', name: st.name ?? 'Base flange', sketch: sk }, st);
  await b.regen();
}
async function stepSheetFlange(b, st) {
  const th = num(st.tan_half);
  const angle = 2 * Math.atan(th) * 180 / Math.PI;
  b.add({ type: 'edgeFlange', name: st.name ?? 'Flange', edges: [{ at: v3(st.edge.point) }], height: num(st.H), angle, heightFrom: 'outer', position: 'inside' }, st);
  await b.regen();
}
async function stepSubdiv(b, st) {
  const verts = (st.vertices || []).map(v3);
  const faces = (st.faces || []).map((f) => f.map((i) => { const v = num(i); if (!Number.isInteger(v) || v < 0) throw new Unsupported('subd face index'); return v; }));
  if (!verts.length || !faces.length) throw new Unsupported('subd needs a cage');
  const creases = [], seen = new Set();
  const addCrease = (a, c) => { const k = a < c ? `${a},${c}` : `${c},${a}`; if (!seen.has(k)) { seen.add(k); creases.push([Math.min(a, c), Math.max(a, c)]); } };
  if (st.crease === 'all') {
    for (const f of faces) for (let i = 0; i < f.length; i++) addCrease(f[i], f[(i + 1) % f.length]);
  } else if (st.crease === undefined || st.crease === null) {
    // no creases
  } else if (Array.isArray(st.crease)) {
    for (const c of st.crease) { if (!Array.isArray(c)) throw new Unsupported('subd crease entry'); addCrease(num(c[0]), num(c[1])); }
  } else throw new Unsupported(`subd crease ${st.crease}`);
  if ((st.mode ?? 'new') !== 'new') throw new Unsupported(`subd mode ${st.mode}`);
  const f = { type: 'subd', name: st.name ?? 'Subd', op: 'newBody', cage: { points: verts, faces }, creases, level: 1 };
  if (typeof st.name === 'string' && st.name) { f.body = st.name; b.bodyNames.add(st.name); }
  b.add(f, st);
  await b.regen();
}
async function stepUndo(b, st) {
  const count = Math.trunc(num(st.count ?? 1));
  if (count < 0) throw new Unsupported('undo count is negative');
  for (let k = 0; k < count; k++) {
    const e = b.history.pop();
    if (!e) throw new Refusal('undo: there is no step left to undo');
    b.restore(e.snap);
    b.redo.push(e);
  }
  await b.regen();
}
async function stepRedo(b, st) {
  const count = Math.trunc(num(st.count ?? 1));
  if (count < 0) throw new Unsupported('redo count is negative');
  for (let k = 0; k < count; k++) {
    const e = b.redo.pop();
    if (!e) throw new Refusal('redo: there is nothing left to redo');
    b.restore(e.snap);
    await e.fn(b, e.st);
    b.history.push(e);
  }
}
async function stepSaveReopen(b, st) {
  // save the document in the kernel's own format and open it again: regenerate from the saved file
  const doc = JSON.parse(JSON.stringify(b.doc()));
  b.features = doc.features;
  b.seq = doc.seq ?? b.seq;
  b.body = null;
  b.surfaces = [];
  b.lastResult = null;
  await b.regen();
}
async function stepSplitFace(b, st) {
  throw new Unsupported('split_face: the kernel splitLine cuts a planar face only along straight chords between boundary points (closed projected profiles and curved faces unsupported)');
}

async function stepChamferAngle(b, st) {
  const edges = (st.edges || []).map((pk) => b.pickEdge(pk));
  const face = await b.pickFace(st.d_face, st.body);
  const angle = Math.atan(num(st.tan)) * 180 / Math.PI;
  b.add({ type: 'chamfer', name: st.name ?? 'Chamfer', chamferType: 'angle', distance: num(st.d), angle, face, edges }, st);
  await b.regen();
}
async function stepFilletVariable(b, st) {
  const e = b.pickEdge(st.edge);
  const at = st.start?.point ? v3(st.start.point) : e.at;   // the end of the edge the first radius starts from
  b.add({ type: 'fillet', name: st.name ?? 'Fillet', filletType: 'variable', radii: [num(st.r0), num(st.r1)], edges: [{ faces: e.faces, at }] }, st);
  await b.regen();
}
async function stepSplit(b, st) {
  const pl = b.normalPlane(v3(st.plane.point), v3(st.plane.normal));
  const f = { type: 'split', name: st.name ?? 'Split', plane: { kind: 'feature', id: pl }, keep: 'both' };
  if (typeof st.body === 'string' && st.body) f.target = { body: st.body };
  b.add(f, st);
  await b.regen();
}
async function stepDeleteFace(b, st) {
  const faces = await b.pickFaces(st.faces || [], st.body);
  if (!faces.length) throw new Refusal('delete_face with no faces');
  b.add({ type: 'deleteFace', name: st.name ?? 'Delete face', faces, mode: 'heal', edges: [] }, st);
  await b.regen();
}

/** sketch entities for a recipe curve: a closed profile, or an open path {kind:'path', start, segments} */
function curveGeometry(curve) {
  if (!curve || typeof curve !== 'object') throw new Unsupported('missing curve');
  if (curve.kind === 'path') return pathGeometry(curve);
  return profileGeometry(curve);
}
function pathGeometry(path) {
  const pts = [], entities = [];
  const addPt = (p) => { const id = `p${pts.length + 1}`; pts.push({ id, x: p[0], y: p[1] }); return id; };
  let prevId = addPt([num(path.start[0]), num(path.start[1])]);
  for (const seg of path.segments || []) {
    if (seg.kind === 'line') {
      const toId = addPt([num(seg.to[0]), num(seg.to[1])]);
      entities.push({ id: `e${entities.length + 1}`, type: 'line', p1: prevId, p2: toId });
      prevId = toId;
    } else if (seg.kind === 'arc') {
      const cid = addPt([num(seg.center[0]), num(seg.center[1])]);
      const toId = addPt([num(seg.to[0]), num(seg.to[1])]);
      const left = (seg.turn ?? 'left') === 'left';
      // the kernel's sketch arc runs counter-clockwise from p1 to p2: swap the ends for a right turn
      entities.push({ id: `e${entities.length + 1}`, type: 'arc', c: cid, p1: left ? prevId : toId, p2: left ? toId : prevId });
      prevId = toId;
    } else throw new Unsupported(`path segment ${seg.kind}`);
  }
  return { points: pts, entities };
}
function pathStartTangent(path) {
  const s = [num(path.start[0]), num(path.start[1])];
  const seg = (path.segments || [])[0];
  if (!seg) throw new Unsupported('a path with no segment');
  if (seg.kind === 'line') {
    const to = [num(seg.to[0]), num(seg.to[1])]; const d = [to[0] - s[0], to[1] - s[1]]; const l = Math.hypot(d[0], d[1]);
    if (!(l > 1e-12)) throw new Unsupported('a zero-length first path segment'); return { start: s, dir: [d[0] / l, d[1] / l] };
  }
  if (seg.kind === 'arc') {
    const c = [num(seg.center[0]), num(seg.center[1])]; const r = [s[0] - c[0], s[1] - c[1]]; const l = Math.hypot(r[0], r[1]);
    if (!(l > 1e-12)) throw new Unsupported('an arc whose start is its centre');
    const left = (seg.turn ?? 'left') === 'left';
    return { start: s, dir: left ? [-r[1] / l, r[0] / l] : [r[1] / l, -r[0] / l] };
  }
  throw new Unsupported(`path segment ${seg.kind}`);
}

async function sweepLike(b, st, surfaceMode) {
  const pl = st.path.plane;
  const origin = v3(pl.point), x = norm(v3(pl.x)), n = norm(v3(pl.normal)), y = cross(n, x);
  const { start, dir } = pathStartTangent(st.path);
  const startWorld = add(add(origin, mul(x, start[0])), mul(y, start[1]));
  const tanWorld = norm(add(mul(x, dir[0]), mul(y, dir[1])));
  const pgeo = pathGeometry(st.path);
  const pPlane = b.framePlane(origin, x, y);
  const pathSk = b.addSketch({ kind: 'feature', id: pPlane }, pgeo.points, pgeo.entities, 'Path');
  // profile plane at the path start, its normal the path tangent; sketch u runs along the path plane's normal
  const profPlane = b.framePlane(startWorld, n, cross(tanWorld, n));
  const sec = st.section || {};
  let prof;
  if (sec.kind === 'disc' || sec.kind === 'circle') prof = profileGeometry({ kind: 'circle', r: sec.r });
  else if (sec.kind === 'ring') {
    const ro = num(sec.r), ri = ro - num(sec.t);
    if (!(ri > 0)) throw new Refusal('a ring section whose wall is not thinner than its radius');
    prof = { points: [{ id: 'c1', x: 0, y: 0 }, { id: 'c2', x: 0, y: 0 }], entities: [{ id: 'e1', type: 'circle', c: 'c1', r: ro }, { id: 'e2', type: 'circle', c: 'c2', r: ri }] };
  } else if (sec.kind === 'rect') {
    const w = num(sec.w), h = num(sec.h);   // w in the path's plane, h along its normal
    prof = sketchPoly([[-h / 2, -w / 2], [h / 2, -w / 2], [h / 2, w / 2], [-h / 2, w / 2]]);
  } else if (sec.kind === 'segment') {
    const h = num(sec.h);   // along the path plane's normal
    prof = { points: [{ id: 'p1', x: -h / 2, y: 0 }, { id: 'p2', x: h / 2, y: 0 }], entities: [{ id: 'e1', type: 'line', p1: 'p1', p2: 'p2' }] };
  } else throw new Unsupported(`sweep section ${sec.kind}`);
  const profSk = b.addSketch({ kind: 'feature', id: profPlane }, prof.points, prof.entities, st.name ?? 'Profile');
  if (surfaceMode) {
    const round = (sec.kind === 'circle' || sec.kind === 'disc') ? num(sec.r) : null;
    const fid = b.add({ type: 'sweepSurface', name: st.name ?? 'Sweep', profile: profSk, path: pathSk, frame: 'tangent', up: n }, st);
    try { await b.regen(); } catch (e) {
      // a composite path whose B-spline conversion is refused: when the very next step is thicken, the
      // thickened solid is built exactly by `pipe` from the path sketch, so the unconvertible sheet is not needed
      if (round !== null && e instanceof Refusal && /sweepSurfaceFailed/.test(e.message) && b.nextOp === 'thicken') {
        if (b.features.length && b.features[b.features.length - 1].id === fid) { b.features.pop(); b.seq--; }
        b.stepName.delete(st.name);
        b.pendingSweeps.set(st.name, { r: round, path: st.path, pathSketch: pathSk });
        return;
      }
      throw e;
    }
    // a round section swept along the path: remember it so a following thicken can use the exact pipe solid
    // (the kernel's thicken of an open Surface::Sweep tube sheet does not close across the profile seam)
    if (round !== null) b.sweepSheets.set(fid, { r: round, path: st.path, pathSketch: pathSk });
  } else { const { fields } = combineFields(b, st); b.add({ type: 'sweep', name: st.name ?? 'Sweep', ...fields, sketch: profSk, path: { kind: 'sketch', id: pathSk } }, st); await b.regen(); }
}
const stepSweep = (b, st) => sweepLike(b, st, false);
const stepSheetSweep = (b, st) => sweepLike(b, st, true);

async function loftLike(b, st, surfaceMode) {
  const sketches = [];
  for (const sec of st.sections || []) {
    if (sec.apex && !sec.profile && !sec.curve) {
      const apex = v3(sec.apex.point);
      const z = [0, 0, 1], x = perp(z), y = cross(z, x);
      const pl = b.framePlane(apex, x, y);
      sketches.push(b.addSketch({ kind: 'feature', id: pl }, [{ id: 'p1', x: 0, y: 0, fixed: true }], [{ id: 'e1', type: 'point', p: 'p1' }], 'Apex'));
    } else {
      const geo = sec.curve ? curveGeometry(sec.curve) : profileGeometry(sec.profile);
      const plane = b.recipePlane(sec.plane);
      sketches.push(b.addSketch(plane.ref, geo.points, geo.entities, 'Section'));
    }
  }
  if (sketches.length < 2) throw new Unsupported('loft with fewer than two sections');
  if (surfaceMode) b.add({ type: 'loft', name: st.name ?? 'Loft', op: 'add', sketches, surface: true }, st);
  else { const { fields } = combineFields(b, st); b.add({ type: 'loft', name: st.name ?? 'Loft', ...fields, sketches }, st); }
  await b.regen();
}
const stepLoft = (b, st) => loftLike(b, st, false);
const stepSheetLoft = (b, st) => loftLike(b, st, true);

async function stepRoundtrip(b, st) {
  const fmt = st.format ?? 'step';
  if (fmt !== 'step') throw new Unsupported(`roundtrip ${fmt}`);
  if (st.unit && st.unit !== 'mm') throw new Unsupported(`roundtrip unit ${st.unit}`);
  const text = await b.req({ type: 'step', name: 'part' });
  if (typeof text !== 'string' || !text.length) throw new Refusal('the STEP export returned no text');
  const names = [...(b.body?.bodyNames || [])];
  const bodyName = names.length === 1 ? names[0] : (names[0] ?? 'A');
  b.reset();
  if (bodyName) b.bodyNames.add(bodyName);
  b.add({ type: 'importStep', name: 'Import', step: text, ...(bodyName ? { body: bodyName } : {}) });
  await b.regen();
}

// ---- sheet and surface steps

async function stepSheetPatch(b, st) {
  const plane = b.recipePlane(st.plane);
  const geo = profileGeometry(st.profile);
  const sk = b.addSketch(plane.ref, geo.points, geo.entities, st.name ?? 'Patch');
  b.add({ type: 'surfacePlanar', name: st.name ?? 'Patch', sketch: sk }, st);
  await b.regen();
}
async function stepSheetExtrude(b, st) {
  const plane = b.recipePlane(st.plane);
  const geo = curveGeometry(st.curve);
  const sk = b.addSketch(plane.ref, geo.points, geo.entities, st.name ?? 'Sheet');
  const d1 = num(st.d1 ?? 0), d2 = num(st.d2 ?? 0);
  if (d1 > 0) b.add({ type: 'surfaceExtrude', name: st.name ?? 'Sheet', sketch: sk, end: 'blind', depth: d1 }, st);
  if (d2 > 0) b.add({ type: 'surfaceExtrude', name: st.name ?? 'Sheet', sketch: sk, end: 'blind', depth: d2, flip: true }, d1 > 0 ? null : st);
  if (!(d1 > 0) && !(d2 > 0)) throw new Unsupported('sheet_extrude with no depth');
  await b.regen();
}
async function stepSheetRevolve(b, st) {
  const plane = b.recipePlane(st.plane);
  const geo = curveGeometry(st.curve);
  const origin = v3(st.plane.point), x = norm(v3(st.plane.x)), n = norm(v3(st.plane.normal)), y = cross(n, x);
  const ap = sub(v3(st.axis.point), origin), ad = v3(st.axis.dir);
  const p0 = [dot(ap, x), dot(ap, y)];
  const d2 = [dot(ad, x), dot(ad, y)];
  const dl = Math.hypot(d2[0], d2[1]);
  if (!(dl > 1e-12)) throw new Unsupported('sheet_revolve axis square to the sketch plane');
  const span = bestSpan(geo.points, p0);
  geo.points.push({ id: 'a1', x: p0[0] - d2[0] / dl * span, y: p0[1] - d2[1] / dl * span }, { id: 'a2', x: p0[0] + d2[0] / dl * span, y: p0[1] + d2[1] / dl * span });
  geo.entities.push({ id: 'ax', type: 'line', p1: 'a1', p2: 'a2', construction: true });
  const sk = b.addSketch(plane.ref, geo.points, geo.entities, st.name ?? 'Sheet');
  b.add({ type: 'surfaceRevolve', name: st.name ?? 'Sheet', sketch: sk, axis: 'ax', end: 'blind', angle: num(st.angle ?? 360) }, st);
  await b.regen();
}
async function stepStitch(b, st) {
  const surfaces = [];
  for (const n of st.bodies || []) {
    const fid = b.stepName.get(n);
    if (!fid) throw new Unsupported(`stitch: no surface named ${n}`);
    surfaces.push(fid);
  }
  if (surfaces.length < 2) throw new NewUnsupportedHack();
  b.add({ type: 'knit', name: st.name ?? 'Stitch', surfaces, solid: true }, st);
  await b.regen();
}
function NewUnsupportedHack() { return new Unsupported('stitch with fewer than two sheets'); }
/** the face normal of a sheet at the triangle nearest a point (the sheet's own mesh winding) */
function surfaceNormalAt(sb, point) {
  try {
    const m = meshFromBody(sb);
    const P = m.positions; const tris = Math.floor(P.length / 9);
    let best = -1, bd = Infinity;
    for (let t = 0; t < tris; t++) {
      const cx = (P[t * 9] + P[t * 9 + 3] + P[t * 9 + 6]) / 3, cy = (P[t * 9 + 1] + P[t * 9 + 4] + P[t * 9 + 7]) / 3, cz = (P[t * 9 + 2] + P[t * 9 + 5] + P[t * 9 + 8]) / 3;
      const d = (cx - point[0]) ** 2 + (cy - point[1]) ** 2 + (cz - point[2]) ** 2;
      if (d < bd) { bd = d; best = t; }
    }
    if (best < 0) return null;
    const a = [P[best * 9], P[best * 9 + 1], P[best * 9 + 2]], c = [P[best * 9 + 3], P[best * 9 + 4], P[best * 9 + 5]], e = [P[best * 9 + 6], P[best * 9 + 7], P[best * 9 + 8]];
    const nn = cross(sub(c, a), sub(e, a)); const l = len(nn);
    return l > 1e-14 ? mul(nn, 1 / l) : null;
  } catch { return null; }
}
function surfaceBody(b, name) {
  const fid = b.stepName.get(name);
  if (!fid) throw new Unsupported(`no sheet named ${name}`);
  // a surface rebuilt by a later feature (extend, offset, ...) is stored under that feature's id while its faces
  // keep the names of the feature that made them (`F2.P`): find it the same way the kernel's own surface_ref does
  let found = (b.surfaces || []).find(([id]) => id === fid);
  if (!found) {
    const pre = fid + '.';
    found = (b.surfaces || []).find(([, sb]) => (sb?.faces || []).some((f) => typeof f?.id === 'string' && f.id.startsWith(pre)));
  }
  if (!found) throw new Unsupported(`the sheet ${name} is not a surface body`);
  return { fid, sb: found[1] };
}
const mod2pi = (a) => { const t = a % (2 * Math.PI); return t < 0 ? t + 2 * Math.PI : t; };
/** the point of a recipe path (in its plane) nearest a 2D point of that plane */
function pathNearest2D(path, p2) {
  const start = [num(path.start[0]), num(path.start[1])];
  let cur = start, best = cur, bd = Infinity;
  const consider = (q) => { const d = Math.hypot(q[0] - p2[0], q[1] - p2[1]); if (d < bd) { bd = d; best = q; } };
  consider(start);
  for (const seg of path.segments || []) {
    if (seg.kind === 'line') {
      const to = [num(seg.to[0]), num(seg.to[1])];
      const ab = [to[0] - cur[0], to[1] - cur[1]], ap = [p2[0] - cur[0], p2[1] - cur[1]];
      const l2 = ab[0] * ab[0] + ab[1] * ab[1];
      const t = l2 > 0 ? Math.max(0, Math.min(1, (ap[0] * ab[0] + ap[1] * ab[1]) / l2)) : 0;
      consider([cur[0] + ab[0] * t, cur[1] + ab[1] * t]);
      cur = to;
    } else if (seg.kind === 'arc') {
      const c = [num(seg.center[0]), num(seg.center[1])], to = [num(seg.to[0]), num(seg.to[1])];
      const rad = Math.hypot(cur[0] - c[0], cur[1] - c[1]);
      const a0 = Math.atan2(cur[1] - c[1], cur[0] - c[0]);
      const a1 = Math.atan2(to[1] - c[1], to[0] - c[0]);
      const left = (seg.turn ?? 'left') === 'left';
      const delta = left ? mod2pi(a1 - a0) : mod2pi(a0 - a1);
      const ap = Math.atan2(p2[1] - c[1], p2[0] - c[0]);
      const rel = left ? mod2pi(ap - a0) : mod2pi(a0 - ap);
      consider(cur); consider(to);
      if (rel <= delta + 1e-12) consider([c[0] + rad * Math.cos(ap), c[1] + rad * Math.sin(ap)]);
      cur = to;
    } else throw new Unsupported(`path segment ${seg.kind}`);
  }
  return best;
}
/** is the direction `dir` at `point` on the path's swept tube pointing away from the path (outward)? */
function sweepOutwardAt(path, point, dir) {
  const pl = path.plane;
  const origin = v3(pl.point), x = norm(v3(pl.x)), n = norm(v3(pl.normal)), y = cross(n, x);
  const rel = sub(point, origin);
  const p2 = [dot(rel, x), dot(rel, y)];
  const q2 = pathNearest2D(path, p2);
  const centre = add(origin, add(mul(x, q2[0]), mul(y, q2[1])));
  const radial = sub(point, centre);
  return dot(dir, radial) >= 0;
}
function thickenSweepPipe(b, st, meta) {
  // a round section swept along the path, thickened: the exact pipe solid (outer radius r + t outward,
  // or r with the inner face at r - t inward)
  const r = meta.r, t = num(st.t);
  let radius; const wall = t;
  if (st.both === true) { radius = r + 0.5 * t; }
  else if (st.toward) {
    const point = v3(st.toward.point), dir = norm(v3(st.toward.dir));
    const outward = sweepOutwardAt(meta.path, point, dir);
    radius = outward ? r + t : r;
  } else throw new Unsupported('thicken: a swept sheet with no side');
  b.add({ type: 'pipe', name: st.name ?? 'Thicken', op: 'newBody', ...(typeof st.name === 'string' && st.name ? { body: st.name } : {}), path: { kind: 'sketch', id: meta.pathSketch }, radius, wall }, st);
  return b.regen();
}
async function stepThicken(b, st) {
  const pending = b.pendingSweeps?.get(st.body);
  if (pending) { await thickenSweepPipe(b, st, pending); return; }
  const { fid, sb } = surfaceBody(b, st.body);
  const meta = b.sweepSheets?.get(fid);
  if (meta) { await thickenSweepPipe(b, st, meta); return; }
  let side;
  if (st.both === true) side = 'both';
  else if (st.toward) {
    const nn = surfaceNormalAt(sb, v3(st.toward.point));
    side = nn ? (dot(v3(st.toward.dir), nn) > 0 ? 'front' : 'back') : 'front';
  }
  b.add({ type: 'thicken', name: st.name ?? 'Thicken', surface: fid, thickness: num(st.t), ...(side ? { side } : {}) }, st);
  await b.regen();
}
async function stepSheetOffset(b, st) {
  const { fid, sb } = surfaceBody(b, st.body);
  let flip = false;
  if (st.toward) {
    const nn = surfaceNormalAt(sb, v3(st.toward.point));
    if (!nn) throw new Unsupported('sheet_offset: the sheet normal at the point was not found');
    flip = dot(v3(st.toward.dir), nn) < 0;
  }
  b.add({ type: 'surfaceOffset', name: st.name ?? 'Offset sheet', surface: fid, distance: num(st.d), ...(flip ? { flip: true } : {}) }, st);
  await b.regen();
}
function surfaceBodyById(b, fid) {
  const found = (b.surfaces || []).find(([id]) => id === fid);
  return found ? found[1] : null;
}
/** area of a sheet's display mesh (triangulation), or null */
function meshArea(sb) {
  try {
    const m = meshFromBody(sb);
    const P = m.positions; let a = 0;
    for (let t = 0; t < Math.floor(P.length / 9); t++) {
      const i = t * 9;
      const u = [P[i + 3] - P[i], P[i + 4] - P[i + 1], P[i + 5] - P[i + 2]];
      const v = [P[i + 6] - P[i], P[i + 7] - P[i + 1], P[i + 8] - P[i + 2]];
      a += 0.5 * Math.hypot(u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]);
    }
    return a;
  } catch { return null; }
}
/** distance from a point to the nearest triangle of a sheet's display mesh */
function meshPointDistance(sb, point) {
  try {
    const m = meshFromBody(sb);
    const P = m.positions, tris = Math.floor(P.length / 9);
    if (!tris) return null;
    let best = Infinity;
    for (let t = 0; t < tris; t++) {
      const a = [P[t * 9], P[t * 9 + 1], P[t * 9 + 2]], c = [P[t * 9 + 3], P[t * 9 + 4], P[t * 9 + 5]], e = [P[t * 9 + 6], P[t * 9 + 7], P[t * 9 + 8]];
      const d = pointTriDist(point, a, c, e);
      if (d < best) best = d;
    }
    return best;
  } catch { return null; }
}
/** distance from p to triangle abc (closest point on the triangle) */
function pointTriDist(p, a, b, c) {
  const ab = sub(b, a), ac = sub(c, a), ap = sub(p, a);
  const d1 = dot(ab, ap), d2 = dot(ac, ap);
  if (d1 <= 0 && d2 <= 0) return len(ap);
  const bp = sub(p, b), d3 = dot(ab, bp), d4 = dot(ac, bp);
  if (d3 >= 0 && d4 <= d3) return len(bp);
  const vc = d1 * d4 - d3 * d2;
  if (vc <= 0 && d1 >= 0 && d3 <= 0) { const v = d1 / (d1 - d3); return len(sub(p, add(a, mul(ab, v)))); }
  const cp = sub(p, c), d5 = dot(ab, cp), d6 = dot(ac, cp);
  if (d6 >= 0 && d5 <= d6) return len(cp);
  const vb = d5 * d2 - d1 * d6;
  if (vb <= 0 && d2 >= 0 && d6 <= 0) { const w = d2 / (d2 - d6); return len(sub(p, add(a, mul(ac, w)))); }
  const va = d3 * d6 - d5 * d4;
  if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) {
    const w = (d4 - d3) / ((d4 - d3) + (d5 - d6));
    return len(sub(p, add(b, mul(sub(c, b), w))));
  }
  const denom = 1 / (va + vb + vc);
  const v = vb * denom, w = vc * denom;
  return len(sub(p, add(a, add(mul(ab, v), mul(ac, w)))));
}
async function stepSheetTrim(b, st) {
  let cur = b.stepName.get(st.body);
  if (!cur) throw new Unsupported(`sheet_trim: no sheet named ${st.body}`);
  const keepPt = st.keep && Array.isArray(st.keep.point) ? v3(st.keep.point) : null;
  const margin = st.keep && st.keep.margin !== undefined && st.keep.margin !== null ? Math.abs(num(st.keep.margin)) : null;
  const tools = Array.isArray(st.tools) ? st.tools : [];
  if (!tools.length) throw new Unsupported('sheet_trim with no tools');
  for (const tool of tools) {
    const tid = b.stepName.get(tool.body);
    if (!tid) throw new Unsupported(`sheet_trim: no sheet named ${tool.body}`);
    const beforeSb = surfaceBodyById(b, cur);
    const beforeArea = beforeSb ? meshArea(beforeSb) : null;
    const fid = b.add({ type: 'trimSurface', name: st.name ?? 'Trim', surface: cur, toolSurface: tid, mutual: false, flip: false, deleteTool: false }, null);
    await b.regen();
    if (keepPt) {
      const sb = surfaceBodyById(b, fid);
      const d = sb ? meshPointDistance(sb, keepPt) : null;
      if (d !== null) {
        // the keep point lies on the kept piece when its distance to the trimmed sheet is ~0; it sits on the
        // discarded side when the kept piece is at least `margin` away
        const near = margin !== null && margin > 0 ? 0.5 * margin : 1e-6 * (1 + Math.abs(keepPt[0]) + Math.abs(keepPt[1]) + Math.abs(keepPt[2]));
        if (d > near) {
          const feat = b.features.find((x) => x.id === fid);
          if (feat) { feat.flip = true; await b.regen(); }
        }
      }
    }
    if (beforeArea !== null) {
      const afterSb = surfaceBodyById(b, fid);
      const afterArea = afterSb ? meshArea(afterSb) : null;
      // a trim that removes less than half a percent of the sheet removed nothing usable: the kernel's
      // curved trimSurface ignores closed interior cuts and keeps the sheet (or a numerical sliver)
      if (afterArea !== null && Math.abs(afterArea - beforeArea) <= 5e-3 * Math.max(beforeArea, 1e-12)) {
        throw new Refusal('trimSurface left the sheet unchanged (the kernel cut nothing)');
      }
    }
    cur = fid;
    b.stepName.set(st.body, fid);
    if (typeof st.name === 'string' && st.name) b.stepName.set(st.name, fid);
  }
}
async function stepSheetExtend(b, st) {
  const { sb } = surfaceBody(b, st.body);
  const p = v3(st.edge.point);
  let best = null, bd = Infinity;
  for (const e of sb.edges || []) {
    if (!Array.isArray(e.pts) || e.pts.length < 2) continue;
    let d = Infinity;
    for (let i = 0; i + 1 < e.pts.length; i++) d = Math.min(d, segDist(p, e.pts[i], e.pts[i + 1]));
    if (d < bd) { bd = d; best = e; }
  }
  if (!best) throw new Unsupported('sheet_extend: no free edge near the pick');
  const faces = Array.isArray(best.faces) ? best.faces.slice(0, 2) : [];
  if (!faces.length) throw new Unsupported('sheet_extend: the edge names no face');
  b.add({ type: 'extend', name: st.name ?? 'Extend', edges: [{ faces, at: best.mid ?? best.pts[0] }], distance: num(st.d) }, st);
  await b.regen();
}

// ---- helix_sweep, frame, pipe, mesh_solid

/** a reference point of a closed profile in sketch coordinates (the circle center or the polygon centroid) */
function profileRefPoint(prof) {
  const k = profileKinds(prof);
  if (k === 'circle') return prof.center ? [num(prof.center[0]), num(prof.center[1])] : [0, 0];
  if (k === 'polygon') {
    let sx = 0, sy = 0;
    for (const p of prof.points) { sx += num(p[0]); sy += num(p[1]); }
    return [sx / prof.points.length, sy / prof.points.length];
  }
  throw new Unsupported(`helix profile kind ${k}`);
}

/** clip a polygon to one side of a horizontal line v = val (v is coordinate 1) */
function clipPolyV(poly, val, keepGreater) {
  const out = [];
  const n = poly.length;
  const inside = (p) => (keepGreater ? p[1] >= val - 1e-12 : p[1] <= val + 1e-12);
  for (let i = 0; i < n; i++) {
    const a = poly[i], c = poly[(i + 1) % n];
    const ia = inside(a), ic = inside(c);
    if (ia) out.push(a);
    if (ia !== ic) {
      const da = a[1] - val, dc = c[1] - val;
      const t = da / (da - dc);
      out.push([a[0] + (c[0] - a[0]) * t, val]);
    }
  }
  return out;
}
function cleanPoly(poly) {
  const out = [];
  for (const p of poly) {
    const q = out[out.length - 1];
    if (!q || Math.hypot(p[0] - q[0], p[1] - q[1]) > 1e-9) out.push(p);
  }
  if (out.length > 1 && Math.hypot(out[0][0] - out[out.length - 1][0], out[0][1] - out[out.length - 1][1]) <= 1e-9) out.pop();
  return out;
}
function polyArea(poly) {
  let a = 0;
  for (let i = 0; i < poly.length; i++) { const p = poly[i], q = poly[(i + 1) % poly.length]; a += p[0] * q[1] - q[0] * p[1]; }
  return a / 2;
}
/** a convex polygon in CCW or CW order (crossings of successive edges keep one sign) */
function polyConvex(poly) {
  const n = poly.length;
  if (n < 3) return false;
  let sign = 0;
  for (let i = 0; i < n; i++) {
    const a = poly[i], c = poly[(i + 1) % n], d = poly[(i + 2) % n];
    const cr = (c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0]);
    if (Math.abs(cr) < 1e-12) continue;
    const s = cr > 0 ? 1 : -1;
    if (sign && s !== sign) return false;
    sign = s;
  }
  return sign !== 0;
}

function rotAbout(v, a, ang) {
  const c = Math.cos(ang), sn = Math.sin(ang);
  const axv = cross(a, v);
  const d = dot(a, v) * (1 - c);
  return [v[0] * c + axv[0] * sn + a[0] * d, v[1] * c + axv[1] * sn + a[1] * d, v[2] * c + axv[2] * sn + a[2] * d];
}
function screwPoint(p, ap, a, k, ang) {
  return add(add(ap, rotAbout(sub(p, ap), a, ang)), mul(a, k * ang));
}

async function stepHelixSweep(b, st) {
  const pl = st.plane;
  const origin = v3(pl.point), px0 = norm(v3(pl.x)), pn0 = norm(v3(pl.normal)), py0 = cross(pn0, px0);
  const axis = st.axis || {};
  const ap = v3(axis.point ?? [0, 0, 0]), ad = norm(v3(axis.dir));
  const pitch = num(st.pitch), turns = num(st.turns);
  const mode = st.mode ?? 'new';
  // the profile reference point in world coordinates, and its radial direction from the axis
  const [ru, rv] = profileRefPoint(st.profile);
  const worldRef = add(add(origin, mul(px0, ru)), mul(py0, rv));
  const rel = sub(worldRef, ap);
  const radial = sub(rel, mul(ad, dot(rel, ad)));
  const rh = len(radial);
  if (!(rh > 1e-9)) throw new Unsupported('helix_sweep: the profile sits on the axis');
  const xh0 = mul(radial, 1 / rh);

  const addOne = (planeOrigin, xDir, yDir, hOrigin, hX, dAngle, first) => {
    const plId = b.framePlane(planeOrigin, xDir, yDir);
    const geo = profileGeometry(st.profile);
    const sk = b.addSketch({ kind: 'feature', id: plId }, geo.points, geo.entities, st.name ?? 'Profile');
    const hpl = b.framePlane(hOrigin, hX, cross(ad, hX));
    const hsk = b.addSketch({ kind: 'feature', id: hpl }, [{ id: 'c1', x: 0, y: 0 }], [{ id: 'e1', type: 'circle', c: 'c1', r: rh }], 'Helix axis circle');
    const hid = b.add({ type: 'helix', name: 'Helix', sketch: hsk, definedBy: 'pitchRevs', pitch, revolutions: dAngle / TAU_NUM, startAngle: 0, ...(st.leftHand ? { leftHand: true } : {}) });
    if (first) {
      const { fields } = combineFields(b, st);
      b.add({ type: 'sweep', name: st.name ?? 'Helix sweep', ...fields, sketch: sk, path: { kind: 'curve', id: hid } }, st);
    } else {
      b.add({ type: 'sweep', name: st.name ?? 'Helix sweep', op: 'add', target: [{ body: st.name }], sketch: sk, path: { kind: 'curve', id: hid } });
    }
  };

  if (mode !== 'new') {
    addOne(origin, px0, py0, ap, xh0, TAU_NUM * turns, true);
    await b.regen();
    return;
  }
  // one full sweep; when its turns would overlap the kernel refuses, and the swept volume is built as a union
  const saved = { n: b.features.length, seq: b.seq, step: b.stepName.get(st.name), bodies: new Set(b.bodyNames), frames: b.frames };
  const rollback = () => {
    b.features.length = saved.n; b.seq = saved.seq; b.bodyNames = new Set(saved.bodies); b.frames = saved.frames;
    if (saved.step) b.stepName.set(st.name, saved.step); else if (st.name) b.stepName.delete(st.name);
  };
  addOne(origin, px0, py0, ap, xh0, TAU_NUM * turns, true);
  try { await b.regen(); return; }
  catch (e) {
    if (!(e instanceof Refusal) || !/would overlap/.test(e.message)) throw e;
  }
  rollback();
  const k = pitch / TAU_NUM;
  const total = TAU_NUM * turns;
  // (1) pieces shorter than a turn (each an ordinary sweep), overlapping a little and united
  let ok = false;
  try {
    const stepAng = 1.5 * Math.PI;
    const pieces = Math.max(1, Math.ceil(total / stepAng - 1e-12));
    const dAng = total / pieces;
    const ov = 1e-2;
    for (let j = 0; j < pieces; j++) {
      const th0 = j === 0 ? 0 : j * dAng - ov;
      const th1 = j === pieces - 1 ? total : (j + 1) * dAng;
      const span = th1 - th0;
      if (th0 <= 1e-12) addOne(origin, px0, py0, ap, xh0, span, true);
      else addOne(screwPoint(origin, ap, ad, k, th0), rotAbout(px0, ad, th0), rotAbout(py0, ad, th0), add(ap, mul(ad, k * th0)), rotAbout(xh0, ad, th0), span, false);
    }
    await b.regen();
    const val = await b.req({ type: 'validate' }).catch(() => null);
    ok = val?.ok === true;
  } catch (e) {
    if (!(e instanceof Refusal)) throw e;
    ok = false;
  }
  if (ok) return;
  rollback();
  // (2) axial bands of the profile (each shorter than the pitch, so its sweep never overlaps) united:
  // every turn of the profile lives in some band, and the union of the bands is the overlapped sweep
  if (!st.profile || st.profile.kind !== 'polygon') throw new Unsupported(`an overlapping helix_sweep of a ${st.profile?.kind} profile`);
  const pts = st.profile.points.map((p) => [num(p[0]), num(p[1])]);
  if (!polyConvex(pts)) throw new Unsupported('an overlapping helix_sweep of a non-convex profile');
  let vmin = Infinity, vmax = -Infinity;
  for (const p of pts) { vmin = Math.min(vmin, p[1]); vmax = Math.max(vmax, p[1]); }
  const height = vmax - vmin;
  if (!(height > 0) || !(pitch > 0)) throw new Unsupported('an overlapping helix_sweep of a flat profile');
  const bands = Math.max(2, Math.ceil(height / (0.9 * pitch)));
  let firstBand = true;
  for (let j = 0; j < bands; j++) {
    const lo = vmin + (height * j) / bands, hi = vmin + (height * (j + 1)) / bands;
    let poly = pts.map((p) => [p[0], p[1]]);
    if (j > 0) poly = clipPolyV(poly, lo, true);
    if (j < bands - 1) poly = clipPolyV(poly, hi, false);
    poly = cleanPoly(poly);
    if (poly.length < 3 || Math.abs(polyArea(poly)) < 1e-12) continue;
    const plId = b.framePlane(origin, px0, py0);
    const geo = sketchPoly(poly, 'p', 'e');
    const sk = b.addSketch({ kind: 'feature', id: plId }, geo.points, geo.entities, st.name ?? 'Profile');
    const hpl = b.framePlane(ap, xh0, cross(ad, xh0));
    const hsk = b.addSketch({ kind: 'feature', id: hpl }, [{ id: 'c1', x: 0, y: 0 }], [{ id: 'e1', type: 'circle', c: 'c1', r: rh }], 'Helix axis circle');
    const hid = b.add({ type: 'helix', name: 'Helix', sketch: hsk, definedBy: 'pitchRevs', pitch, revolutions: turns, startAngle: 0, ...(st.leftHand ? { leftHand: true } : {}) });
    if (firstBand) {
      const { fields } = combineFields(b, st);
      b.add({ type: 'sweep', name: st.name ?? 'Helix sweep', ...fields, sketch: sk, path: { kind: 'curve', id: hid } }, st);
      firstBand = false;
    } else {
      b.add({ type: 'sweep', name: st.name ?? 'Helix sweep', op: 'add', target: [{ body: st.name }], sketch: sk, path: { kind: 'curve', id: hid } });
    }
  }
  await b.regen();
}

function frameProfile(sec) {
  if (!sec || typeof sec !== 'object') throw new Unsupported('frame without a section');
  const k = sec.kind;
  if (k === 'rect' || k === 'rectTube') {
    const f = { kind: k, w: num(sec.w), h: sec.h !== undefined ? num(sec.h) : num(sec.w) };
    if (sec.t !== undefined) f.t = num(sec.t);
    if (sec.r !== undefined) f.r = num(sec.r);
    return f;
  }
  if (k === 'ring') return { kind: 'roundTube', d: 2 * num(sec.r), t: num(sec.t) };
  if (k === 'roundTube' || k === 'roundBar' || k === 'angle' || k === 'channel' || k === 'ibeam' || k === 'tslot') {
    const out = { kind: k };
    for (const [key, val] of Object.entries(sec)) {
      if (key === 'kind' || key === 'id' || key === 'label') continue;
      out[key] = (typeof val === 'string' || typeof val === 'number') ? num(val) : val;
    }
    return out;
  }
  throw new Unsupported(`frame section ${k}`);
}

async function stepFrame(b, st) {
  const plane = b.recipePlane(st.plane);
  const pts = (st.points || []).map((p) => [num(p[0]), num(p[1])]);
  if (pts.length < 2) throw new Unsupported('frame with fewer than two points');
  const closed = st.closed !== false;
  const skGeo = sketchPoly(pts, 'p', 'e');
  if (!closed) skGeo.entities = skGeo.entities.slice(0, pts.length - 1);
  const sk = b.addSketch(plane.ref, skGeo.points, skGeo.entities, st.name ?? 'Skeleton');
  const profile = frameProfile(st.section);
  const corner = st.corner ?? 'mitre';
  const f = { type: 'frame', name: st.name ?? 'Frame', sketch: sk, profile, corner };
  const through = Array.isArray(st.through) ? st.through.map((k) => Number(k)) : [];
  if (through.length) {
    const sideIds = skGeo.entities.map((e) => e.id);
    const n = sideIds.length;
    const joints = [];
    const pairs = closed ? n : n - 1;
    for (let k = 0; k < pairs; k++) {
      const a = k, c = (k + 1) % n;
      const ai = through.includes(a), ci = through.includes(c);
      if (ai && !ci) joints.push({ segments: [sideIds[a], sideIds[c]], corner, through: sideIds[a] });
      else if (ci && !ai) joints.push({ segments: [sideIds[a], sideIds[c]], corner, through: sideIds[c] });
    }
    if (joints.length) f.joints = joints;
  }
  b.add(f, st);
  await b.regen();
}

async function stepPipe(b, st) {
  const sec = st.section || {};
  if (sec.kind !== 'ring' && sec.kind !== 'circle' && sec.kind !== 'disc') throw new Unsupported(`pipe section ${sec.kind}`);
  const radius = num(sec.r);
  if (!(radius > 0)) throw new Refusal('a pipe radius must be above zero');
  let wall;
  if (sec.kind === 'ring') {
    wall = num(sec.t);
    if (!(wall > 0 && wall < radius)) throw new Refusal('a ring section whose wall is not thinner than its radius');
  }
  const pts = (st.points || []).map((p) => [num(p[0]), num(p[1])]);
  if (pts.length < 2) throw new Unsupported('pipe with fewer than two points');
  const R = st.bend_radius !== undefined ? num(st.bend_radius) : 0;
  const runs = [];
  for (let i = 0; i + 1 < pts.length; i++) {
    const dx = pts[i + 1][0] - pts[i][0], dy = pts[i + 1][1] - pts[i][1], L = Math.hypot(dx, dy);
    if (!(L > 1e-9)) throw new Unsupported('a zero-length pipe run');
    runs.push({ d: [dx / L, dy / L], L });
  }
  const bendAt = new Array(pts.length).fill(null);
  for (let i = 1; i < pts.length - 1; i++) {
    const d0 = runs[i - 1].d, d1 = runs[i].d;
    const cr = d0[0] * d1[1] - d0[1] * d1[0];
    const dp = d0[0] * d1[0] + d0[1] * d1[1];
    if (Math.abs(cr) < 1e-12 && dp > 0) continue;
    if (dp < -1 + 1e-12) throw new Unsupported('a pipe that doubles back on itself');
    const tanHalf = Math.abs(cr) / (1 + dp);
    const t = R * tanHalf;
    const P = pts[i];
    const A = [P[0] - d0[0] * t, P[1] - d0[1] * t];
    const B = [P[0] + d1[0] * t, P[1] + d1[1] * t];
    const left = cr > 0;
    const nrm = left ? [-d0[1], d0[0]] : [d0[1], -d0[0]];
    const C = [A[0] + nrm[0] * R, A[1] + nrm[1] * R];
    bendAt[i] = { A, B, C, left, t };
  }
  for (let i = 0; i < runs.length; i++) {
    const cutStart = (i > 0 && bendAt[i]) ? bendAt[i].t : 0;
    const cutEnd = (i + 1 < pts.length - 1 && bendAt[i + 1]) ? bendAt[i + 1].t : 0;
    if (cutStart + cutEnd > runs[i].L + 1e-9) throw new Refusal('a bend radius too large for the pipe runs');
  }
  const points = [], entities = [];
  const addPt = (p) => { const id = `p${points.length + 1}`; points.push({ id, x: p[0], y: p[1] }); return id; };
  const near = (a, c) => Math.hypot(a[0] - c[0], a[1] - c[1]) < 1e-9;
  let cur = pts[0];
  let prevId = addPt(cur);
  for (let i = 1; i < pts.length - 1; i++) {
    const bd = bendAt[i];
    const target = bd ? bd.A : pts[i];
    if (!near(cur, target)) {
      const to = addPt(target);
      entities.push({ id: `e${entities.length + 1}`, type: 'line', p1: prevId, p2: to });
      prevId = to; cur = target;
    }
    if (bd) {
      const cid = addPt(bd.C), bid = addPt(bd.B);
      // kernel sketch arcs run counter-clockwise from p1 to p2
      if (bd.left) entities.push({ id: `e${entities.length + 1}`, type: 'arc', c: cid, p1: prevId, p2: bid });
      else entities.push({ id: `e${entities.length + 1}`, type: 'arc', c: cid, p1: bid, p2: prevId });
      prevId = bid; cur = bd.B;
    }
  }
  const endPt = pts[pts.length - 1];
  if (!near(cur, endPt)) {
    const to = addPt(endPt);
    entities.push({ id: `e${entities.length + 1}`, type: 'line', p1: prevId, p2: to });
    prevId = to;
  }
  const plane = b.recipePlane(st.plane);
  const sk = b.addSketch(plane.ref, points, entities, st.name ?? 'Path');
  const { fields } = combineFields(b, st);
  b.add({ type: 'pipe', name: st.name ?? 'Pipe', ...fields, path: { kind: 'sketch', id: sk }, radius, ...(wall !== undefined ? { wall } : {}) }, st);
  await b.regen();
}

async function stepMeshSolid(b, st) {
  const mode = st.mode ?? 'new';
  if (mode !== 'new') throw new Unsupported(`mesh_solid ${mode} mode (the kernel's mesh import makes a separate body only)`);
  const verts = (st.vertices || []).map((v) => v3(v));
  const tris = (st.triangles || []).map((t) => {
    if (!Array.isArray(t) || t.length !== 3) throw new Unsupported('a triangle that is not three corners');
    return t.map((i) => {
      const n = Number(i);
      if (!Number.isInteger(n) || n < 0 || n >= verts.length) throw new Unsupported('a triangle corner out of range');
      return n;
    });
  });
  if (!verts.length || !tris.length) throw new Unsupported('mesh_solid with no triangles');
  // the kernel's raw mesh blob: u32 nVerts, u32 nTris, f32 xyz.., u32 indices..
  const buf = Buffer.alloc(8 + 12 * verts.length + 12 * tris.length);
  buf.writeUInt32LE(verts.length, 0);
  buf.writeUInt32LE(tris.length, 4);
  let off = 8;
  for (const v of verts) { buf.writeFloatLE(v[0], off); buf.writeFloatLE(v[1], off + 4); buf.writeFloatLE(v[2], off + 8); off += 12; }
  for (const t of tris) { buf.writeUInt32LE(t[0], off); buf.writeUInt32LE(t[1], off + 4); buf.writeUInt32LE(t[2], off + 8); off += 12; }
  const b64 = buf.toString('base64');
  const key = createHash('sha256').update(b64).digest('hex');
  b.blobs[key] = b64;
  const name = st.name ?? 'mesh';
  b.add({ type: 'meshToSolid', name, blob: key, opts: {}, body: name, source: { name: 'mesh.stl', format: 'stl' } }, st);
  await b.regen();
}

const STEPS = {
  box: stepBox, sphere: stepSphere, torus: stepTorus, cylinder: stepCylinder, cone: stepCone,
  extrude: stepExtrude, revolve: stepRevolve,
  fillet: stepFillet, chamfer: stepChamfer, shell: stepShell, hole: stepHole, draft: stepDraft,
  pattern_circular: stepPatternCircular, pattern_linear: stepPatternLinear, mirror: stepMirror,
  move: stepMove, scale: stepScale, combine: stepCombine, offset_face: stepOffsetFace, move_face: stepMoveFace,
  chamfer_angle: stepChamferAngle, fillet_variable: stepFilletVariable, split: stepSplit, delete_face: stepDeleteFace,
  vertex_chamfer: stepVertexChamfer, full_round: stepFullRound, std_hole: stepStdHole,
  sheet_base: stepSheetBase, sheet_flange: stepSheetFlange, subdiv: stepSubdiv,
  split_face: stepSplitFace, undo: stepUndo, redo: stepRedo, save_reopen: stepSaveReopen,
  sweep: stepSweep, loft: stepLoft, roundtrip: stepRoundtrip,
  sheet_patch: stepSheetPatch, sheet_extrude: stepSheetExtrude, sheet_revolve: stepSheetRevolve,
  sheet_loft: stepSheetLoft, sheet_sweep: stepSheetSweep, sheet_trim: stepSheetTrim, stitch: stepStitch, thicken: stepThicken,
  sheet_offset: stepSheetOffset, sheet_extend: stepSheetExtend,
  helix_sweep: stepHelixSweep, frame: stepFrame, pipe: stepPipe, mesh_solid: stepMeshSolid,
};

// ---------------------------------------------------------------- measures (a recipe's last step)

const MEASURE_KINDS = ['inertia', 'contains', 'distance', 'section', 'face_area', 'flat_area', 'volume_at', 'interference', 'clearance', 'edge_length',
  'mesh', 'short_edges', 'curvature', 'min_thickness', 'topology', 'cut_length'];
const UNSUPPORTED_MEASURES = {
  undercut: 'the kernel has no undercut or draft analysis request',
};
const TAU_NUM = 2 * Math.PI;
/** Euler characteristic and connected shells of a closed triangle mesh (welded by exact position): {V,E,F,chi,shells,open,nonmanifold,degenerate} */
function meshTopology(P, ntri) {
  const vmap = new Map(), edges = new Map(), parent = [];
  const find = (x) => { while (parent[x] !== x) { parent[x] = parent[parent[x]]; x = parent[x]; } return x; };
  const union = (a, c) => { a = find(a); c = find(c); if (a !== c) parent[a] = c; };
  let degenerate = 0;
  for (let t = 0; t < ntri; t++) {
    parent.push(t);
    const vs = [];
    for (let k = 0; k < 3; k++) {
      const i = t * 9 + k * 3;
      const key = `${P[i]},${P[i + 1]},${P[i + 2]}`;
      let id = vmap.get(key);
      if (id === undefined) { id = vmap.size; vmap.set(key, id); }
      vs.push(id);
    }
    if (vs[0] === vs[1] || vs[1] === vs[2] || vs[0] === vs[2]) { degenerate++; continue; }
    for (const [a, c] of [[vs[0], vs[1]], [vs[1], vs[2]], [vs[2], vs[0]]]) {
      const e = a < c ? `${a},${c}` : `${c},${a}`;
      let rec = edges.get(e);
      if (!rec) { rec = { n: 0, t }; edges.set(e, rec); }
      rec.n++;
      if (rec.t !== t) union(rec.t, t);
    }
  }
  let open = 0, nonmanifold = 0;
  for (const rec of edges.values()) { if (rec.n === 1) open++; else if (rec.n !== 2) nonmanifold++; }
  const roots = new Set();
  for (let t = 0; t < ntri; t++) roots.add(find(t));
  const V = vmap.size, E = edges.size, F = ntri;
  return { V, E, F, chi: V - E + F, shells: roots.size, open, nonmanifold, degenerate };
}

/** an ASCII STL of the triangles exportMesh returned */
function trianglesToStl(P, ntri) {
  const lines = ['solid civilkit'];
  const f = (x) => String(x);
  for (let t = 0; t < ntri; t++) {
    const o = t * 9;
    const a = [P[o], P[o + 1], P[o + 2]], b = [P[o + 3], P[o + 4], P[o + 5]], c = [P[o + 6], P[o + 7], P[o + 8]];
    const n = norm(cross(sub(b, a), sub(c, a)));
    lines.push(`facet normal ${f(n[0])} ${f(n[1])} ${f(n[2])}`, ' outer loop');
    lines.push(`  vertex ${f(a[0])} ${f(a[1])} ${f(a[2])}`);
    lines.push(`  vertex ${f(b[0])} ${f(b[1])} ${f(b[2])}`);
    lines.push(`  vertex ${f(c[0])} ${f(c[1])} ${f(c[2])}`);
    lines.push(' endloop', 'endfacet');
  }
  lines.push('endsolid civilkit');
  return lines.join('\n') + '\n';
}

/** the float array of an exportMesh positions buffer */
function bufferFloats(pos) {
  if (!pos) return null;
  if (pos.data && typeof pos.data.length === 'number') return pos.data;
  if (Array.isArray(pos)) return pos;
  if (pos.data && typeof pos.data === 'object') {
    const out = new Float32Array(pos.len ?? Object.keys(pos.data).length);
    for (let i = 0; i < out.length; i++) out[i] = pos.data[i] ?? pos.data[String(i)];
    return out;
  }
  return null;
}



const featNum = (id) => { const m = /(\d+)$/.exec(String(id ?? '')); return m ? Number(m[1]) : 0; };

async function runMeasures(b, measureSteps) {
  const out = {};
  for (const st of measureSteps) {
    for (const w of st.what || []) {
      if (UNSUPPORTED_MEASURES[w]) throw new Unsupported(`measure ${w}: ${UNSUPPORTED_MEASURES[w]}`);
      if (!MEASURE_KINDS.includes(w)) throw new Unsupported(`measure ${w}`);
      if (w === 'inertia') {
        if ((b.body?.bodyNames?.length ?? 1) > 1) throw new Unsupported('inertia of one body among several');
        const mp = await b.req({ type: 'massProps', bodies: false });
        const I = mp.inertia;
        if (!I) throw new Refusal('massProps gave no inertia tensor');
        Object.assign(out, { ixx: I[0][0], iyy: I[1][1], izz: I[2][2], pxy: -I[0][1], pyz: -I[1][2], pzx: -I[2][0] });
      } else if (w === 'contains') {
        const pts = (st.points || []).map(v3);
        const res = await b.req({ type: 'probe', points: pts });
        (res.points || []).forEach((pt, i) => { out[`contains.${i}`] = pt.inside === true ? 'inside' : pt.inside === 'boundary' ? 'on' : 'outside'; });
      } else if (w === 'distance') {
        const p = v3(st.point);
        const res = await b.req({ type: 'distance', a: p, b: 'body' });
        out.distance = res.distance;
      } else if (w === 'section') {
        const pl = st.plane;
        const res = await b.req({ type: 'section', plane: { origin: v3(pl.point), normal: norm(v3(pl.normal)) } });
        out.section = res.area;
      } else if (w === 'face_area') {
        const names = await b.pickFaces(st.faces || [], st.body);
        const res = await b.req({ type: 'describe', names });
        const items = res.items || [];
        names.forEach((n, i) => { const it = items.find((x) => x.name === n) || items[i]; if (it && typeof it.area === 'number') out[`face_area.${i}`] = it.area; });
      } else if (w === 'flat_area') {
        const entries = (b.lastResult?.sheetMetal || []).filter((e) => e && e.flatPattern);
        if (!entries.length) throw new Refusal('flat_area: the kernel gave no flat pattern');
        const last = entries.slice().sort((a, c) => featNum(c.id) - featNum(a.id))[0];
        const loops = last.flatPattern.outline || [];
        let area = 0;
        for (const loop of loops) {
          let s = 0;
          for (let i = 0; i < loop.length; i++) { const a = loop[i], c = loop[(i + 1) % loop.length]; s += a[0] * c[1] - c[0] * a[1]; }
          area += s / 2;
        }
        out.flat_area = Math.abs(area);
      } else if (w === 'volume_at') {
        const pts = (st.points || []).map(v3);
        const res = await b.req({ type: 'probe', points: pts });
        const mp = await b.req({ type: 'massProps', bodies: true });
        const bodies = mp.bodies || [];
        const lumps = b.faceLumps();
        if (!lumps) throw new Unsupported('volume_at: the body lists no lumps');
        (res.points || []).forEach((pt, i) => {
          const idx = lumps.get(pt.face);
          if (idx === undefined) throw new Unsupported('volume_at: body of the point not resolved');
          const bd = bodies.find((x) => x.index === idx) ?? bodies[idx];
          if (!bd) throw new Unsupported('volume_at: body of the point not resolved');
          out[`volume_at.${i}`] = bd.volume;
        });
      } else if (w === 'interference') {
        const res = await b.req({ type: 'interference' });
        const names = st.bodies;
        const pairs = res.pairs || [];
        let vol = 0;
        for (const p of pairs) {
          const ok = !names || names.length < 2 || (names.includes(p.aName) && names.includes(p.bName));
          if (ok && typeof p.volume === 'number') vol += p.volume;
        }
        out.interference = vol;
      } else if (w === 'edge_length') {
        const e = b.pickEdge(st.edge);
        const res = await b.req({ type: 'measure', refs: [{ kind: 'edge', faces: e.faces, at: e.at }] });
        const it = (res.items || [])[0];
        if (!it || typeof it.length !== 'number') throw new Refusal('measure edge_length gave no length');
        out.edge_length = it.length;
      } else if (w === 'clearance') {
        const names = st.bodies;
        let i = 0, j = 1;
        if (Array.isArray(names) && names.length >= 2) {
          i = b.bodyIndex(names[0]); j = b.bodyIndex(names[1]);
          if (i < 0 || j < 0) throw new Unsupported('clearance: the named bodies are not found');
        } else if (!Array.isArray(b.body?.bodyNames) || b.body.bodyNames.length < 2) throw new Unsupported('clearance: fewer than two bodies');
        const res = await b.req({ type: 'distance', a: `lump:${i}`, b: `lump:${j}` });
        out.clearance = res.intersects ? 0 : res.distance;
      } else if (w === 'mesh') {
        if (st.format && st.format !== 'stl') throw new Unsupported(`a ${st.format} mesh`);
        const chord = st.chord !== undefined && st.chord !== null ? num(st.chord) : undefined;
        const res = await b.req({ type: 'exportMesh', ...(chord !== undefined ? { chord_mm: chord } : {}) });
        const P = bufferFloats(res?.positions);
        const ntri = Number(res?.triangles ?? 0);
        if (!P || !(ntri > 0)) throw new Refusal('exportMesh gave no triangles');
        if (Array.isArray(res.failed) && res.failed.length) throw new Refusal('exportMesh could not mesh faces: ' + res.failed.slice(0, 4).join(', '));
        if (P.length < ntri * 9) throw new Refusal('exportMesh gave a short triangle buffer');
        out.mesh_stl = Buffer.from(trianglesToStl(P, ntri), 'ascii').toString('base64');
        out.mesh_chord = res.chord;
      } else if (w === 'min_thickness') {
        const res = await b.req({ type: 'thickness' });
        if (!res || typeof res.minThickness !== 'number' || !Number.isFinite(res.minThickness)) throw new Refusal('thickness gave no minimum thickness');
        out.min_thickness = res.minThickness;
      } else if (w === 'curvature') {
        if (!st.face || !st.face.point) throw new Unsupported('curvature without a picked face point');
        const face = await b.pickFace(st.face, st.body);
        const p = v3(st.face.point);
        const res = await b.req({ type: 'curvatureAt', points: [{ face, p }] });
        const rec = Array.isArray(res) ? res[0] : null;
        if (!rec || rec.error || typeof rec.k1 !== 'number' || typeof rec.k2 !== 'number') throw new Refusal('curvatureAt gave no curvature at the face' + (rec && rec.error ? ` (${rec.error})` : ''));
        out.curvature = Math.max(Math.abs(rec.k1), Math.abs(rec.k2));
      } else if (w === 'short_edges') {
        const lim = num(st.length);
        const edges = Array.isArray(b.body?.edges) ? b.body.edges : [];
        if (!edges.length) throw new Unsupported('short_edges: the body lists no edges');
        const lumps = b.faceLumps();
        const wantLump = typeof st.body === 'string' && b.bodyIndex(st.body) >= 0 && (b.body?.bodyNames?.length ?? 0) > 1 ? b.bodyIndex(st.body) : -1;
        const refs = [];
        for (const e of edges) {
          let fs = Array.isArray(e.faces) ? [...new Set(e.faces)] : [];
          if (wantLump >= 0 && fs.length && lumps) {
            const li = lumps.get(fs[0]);
            if (li !== undefined && li !== wantLump) continue;
          }
          if (fs.length < 2) throw new Unsupported('short_edges: an edge without two faces');
          refs.push({ kind: 'edge', faces: fs.slice(0, 2), at: e.mid ?? e.pts?.[0] });
        }
        let count = 0;
        for (let off = 0; off < refs.length; off += 200) {
          const chunk = refs.slice(off, off + 200);
          const res = await b.req({ type: 'measure', refs: chunk });
          const items = res?.items;
          if (!Array.isArray(items) || items.length !== chunk.length) throw new Refusal('measure did not resolve the body edges');
          for (const it of items) {
            if (!it || typeof it.length !== 'number') throw new Refusal('measure gave no edge length');
            if (it.length < lim) count++;
          }
        }
        out.short_edges = count;
      } else if (w === 'topology') {
        // solids from the kernel's own check counts; voids and genus by Euler-Poincare on the kernel's own exported
        // tessellation (a closed triangle mesh: V - E + F = 2 (shells - genus), voids = shells - solids)
        const ck = await b.req({ type: 'check' });
        const m = ck?.measured;
        if (!m || typeof m.solids !== 'number') throw new Refusal('check gave no body counts');
        const em = await b.req({ type: 'exportMesh' });
        const P = bufferFloats(em?.positions);
        const ntri = Number(em?.triangles ?? 0);
        if (!P || !(ntri > 0) || P.length < ntri * 9) throw new Unsupported('topology: the kernel mesh export gave no triangles');
        if (Array.isArray(em.failed) && em.failed.length) throw new Unsupported('topology: the kernel could not mesh every face');
        const topo = meshTopology(P, ntri);
        if (topo.open || topo.nonmanifold || topo.degenerate) throw new Unsupported(`topology: the kernel mesh is not a closed manifold (${topo.open} open, ${topo.nonmanifold} non-manifold, ${topo.degenerate} degenerate edges)`);
        const solids = Math.round(m.solids);
        const shells = topo.shells;
        if (topo.chi % 2 !== 0) throw new Refusal('topology: the mesh Euler characteristic is odd');
        const genus = shells - topo.chi / 2;
        const voids = shells - solids;
        if (voids < 0 || !Number.isInteger(genus) || genus < 0) throw new Refusal('topology: the counts do not give whole voids and genus');
        Object.assign(out, { solids, voids, genus });
      } else if (w === 'cut_length') {
        const fid = typeof st.body === 'string' ? b.stepName.get(st.body) : undefined;
        const frames = Array.isArray(b.frames) ? b.frames : [];
        let frame = fid ? frames.find((f) => f && f.id === fid) : null;
        if (!frame && typeof st.body === 'string') frame = frames.find((f) => f && Array.isArray(f.members) && f.members.some((mm) => mm.body === st.body));
        if (!frame || !Array.isArray(frame.members) || !frame.members.length) throw new Refusal('cut_length: the kernel cut list has no members for this body');
        const lens = frame.members.map((mm) => { if (typeof mm.length !== 'number') throw new Refusal('cut_length: a member has no length'); return mm.length; }).sort((a, c) => c - a);
        lens.forEach((x, i) => { out[`cut_length.${i}`] = x; });
      }
    }
  }
  return out;
}

// ---------------------------------------------------------------- one item
function r3(x) { return Math.round(x * 1000) / 1000; }

/** the exact bounding box: the kernel's extrema along each world axis (the display box is a tessellation's box); null when refused */
async function exactBBox(b) {
  // the kernel's extrema search can take very long on free-form faces (a many-turn screw patch):
  // leave those to the display box
  const simple = new Set(['plane', 'cylinder', 'cone', 'sphere', 'torus', 'extrusion', 'revolution']);
  const faces = Array.isArray(b.body?.faces) ? b.body.faces : [];
  if (faces.some((f) => f && f.kind && !simple.has(f.kind))) return null;
  try {
    const mn = [], mx = [];
    for (const dir of [[1, 0, 0], [0, 1, 0], [0, 0, 1]]) {
      const e = await b.req({ type: 'extrema', dir });
      if (!e || typeof e.min?.value !== 'number' || typeof e.max?.value !== 'number') return null;
      mn.push(e.min.value); mx.push(e.max.value);
    }
    return { min: mn, max: mx };
  } catch { return null; }
}

async function observe(item) {
  const build = Array.isArray(item.build) ? item.build : [];
  const measureSteps = build.filter((s) => s.op === 'measure');
  const steps = build.filter((s) => s.op !== 'measure');
  const b = new Builder();
  try {
    const NO_HISTORY = new Set(['undo', 'redo', 'save_reopen']);
    for (let i = 0; i < steps.length; i++) {
      const st = steps[i];
      const fn = STEPS[st.op];
      if (!fn) throw new Unsupported(`the adapter has no step for ${st.op}`);
      b.nextOp = steps[i + 1]?.op ?? null;
      if (NO_HISTORY.has(st.op)) { await fn(b, st); continue; }
      const snap = b.snapshot();
      try { await fn(b, st); } catch (e) { b.restore(snap); throw e; }
      b.history.push({ snap, st, fn });
      b.redo = [];    }
    const measures = measureSteps.length ? await runMeasures(b, measureSteps) : null;
    const obs = { id: item.id, adapter: ADAPTER, status: 'built' };
    const body = b.body;
    if (!body) { obs.bodies = 0; obs.volume = 0; obs.area = 0; obs.valid = true; return obs; }
    let mp;
    try { mp = await b.req({ type: 'massProps', bodies: true }); } catch (e) {
      if (e instanceof Crash) throw e;
      const v = await b.req({ type: 'validate' }).catch(() => ({ ok: null }));
      return { id: item.id, adapter: ADAPTER, status: 'unmeasured', message: String(e.message || e), bodies: body.faces?.length ? (body.faceBody ? new Set(Object.values(body.faceBody)).size : 1) : 0 };
    }
    const bodies = Array.isArray(mp.bodies) && mp.bodies.length ? mp.bodies.length : (body && body.box ? 1 : 0);
    const vals = mp.volume;
    if (bodies === 0 || vals === undefined || vals === null || !Number.isFinite(vals)) {
      obs.bodies = 0; obs.volume = 0; obs.area = 0; obs.valid = true;
      return obs;
    }
    const v = await b.req({ type: 'validate' }).catch(() => ({ ok: null }));
    const bbox = (await exactBBox(b)) ?? (body.box ? { min: body.box.min, max: body.box.max } : undefined);
    Object.assign(obs, { bodies, volume: vals, area: mp.area, centroid: mp.com, valid: v.ok === true, ...(bbox ? { bbox } : {}) });
    if (measures) {
      if (measures.mesh_stl !== undefined) { obs.mesh_stl = measures.mesh_stl; obs.mesh_chord = measures.mesh_chord; delete measures.mesh_stl; delete measures.mesh_chord; }
      if (Object.keys(measures).length) obs.measures = measures;
    }
    if (b.notes?.length) obs.note = [...new Set(b.notes)].join('; ');
    return obs;
  } catch (e) {
    if (e instanceof Unsupported) return { id: item.id, adapter: ADAPTER, status: 'unsupported', message: e.message, ...(e.message ? {} : {}) };
    if (e instanceof Refusal) return { id: item.id, adapter: ADAPTER, status: 'refused', message: e.message };
    return { id: item.id, adapter: ADAPTER, status: 'crash', message: String(e?.message ?? e).slice(0, 400) };
  }
}

const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
for await (const line of rl) {
  if (!line.trim()) continue;
  let item;
  try { item = JSON.parse(line); } catch { continue; }
  const t0 = performance.now();
  const obs = await observe(item);
  obs.seconds = r3((performance.now() - t0) / 1000);
  if (obs.status === 'built' && !obs.valid && obs.valid !== undefined) { /* invalid flag is judged as invalid-body */ }
  process.stdout.write(JSON.stringify(obs) + '\n');
}
await kernel.close();
