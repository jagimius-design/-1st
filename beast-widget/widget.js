// Beast Mode: the next session of the 4-day plan, this program week's 4 sessions as plates, the 9-week cycle,
// and today's checklist: weigh-in, creatine, protein (from 20:00, anything not ticked turns orange). It keeps its own count: tap Done after a session, Undo takes the last one back.
const SESSIONS = [
  { name: "Lower A", lift: "Squat", c: ["#C2453E", "#F0716B"] },
  { name: "Upper A", lift: "Bench", c: ["#2F6FD0", "#5E9DF5"] },
  { name: "Lower B", lift: "Deadlift", c: ["#9A7A12", "#F1C24F"] },
  { name: "Upper B", lift: "Overhead press", c: ["#178A55", "#39D98A"] },
];
const HABITS = [{ k: "w", name: "Weigh-in", icon: "scale" }, { k: "c", name: "Creatine", icon: "beaker" }, { k: "p", name: "Protein", icon: "concierge" }];
const WEEKS = 9;
const M = Modifier, P = ColorProvider, { Normal, SemiBold } = FontWeight, middle = Alignment.CenterVertically, gap = Arrangement.spacedBy;
const K = { ground: P("#F1F3F5", "#0E1216"), ink: P("#111418", "#ECEFF3"), soft: P("#4B5560", "#A9B1BC"), line: P("#9AA3AD", "#4A535E"), accent: P("#0F7A47", "#39D98A"), onAccent: P("#FFFFFF", "#06200F"), track: P("#D9DEE3", "#232A31"), box: P("#E3E7EB", "#181D23"), warn: P("#A84E00", "#FF9F43") };
const tone = s => P(s.c[0], s.c[1]);
const hourIn = (ms, tz) => +new Intl.DateTimeFormat("en-GB", { timeZone: tz, hour: "2-digit", hourCycle: "h23" }).format(new Date(ms));
const EVENING = 20;
const key = (ms, tz) => new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(new Date(ms));

// SYSTEM, from parts.js, as it is
const edge = ctx => (ctx.width < 150 || ctx.height < 130 ? 16 : 20);
const say = (text, size, weight, color, m = M, more) => Text(String(text), m, { fontSize: size, fontWeight: weight, color, letterSpacing: 0, maxLines: 1, overflow: TextOverflow.Ellipsis, ...(more?.maxLines > 1 && size < 20 ? { lineHeight: size * 1.3 } : {}), ...more });
const heroSize = (value, room, most = 34) => [48, 34, 28].find(s => s <= most && [...String(value)].reduce((w, c) => w + (/[a-z .,:]/.test(c) ? 0.52 : c > '⹿' ? 1 : 0.6), 0) * s <= room * 0.92) ?? 20;
const hero = (K, value, room, m = M, most = 34) => say(value, heroSize(value, room, most), FontWeight.Bold, K.ink, m, { maxLines: 2 });
const midnights = (now, n = 3) => Array.from({ length: n }, (_, i) => { const d = new Date(now); return { at: new Date(d.getFullYear(), d.getMonth(), d.getDate() + i + 1).getTime() + 1000, state: {} }; });
const pill = (text, onClick, fill, ink, m = M, high = 40, icon, enabled = true) => Button(m.height(high), { onClick, enabled, shape: CircleShape, colors: ButtonDefaults.buttonColors({ containerColor: fill, contentColor: ink }), contentPadding: PaddingValues({ start: icon ? 12 : 14, end: icon ? 16 : 14 }) }, icon ? [Icon(icon, M.size(20), { bold: true }), Spacer(M.width(6))] : null, say(text, 15, FontWeight.SemiBold));
const tick = (done, ring, fill, mark, says) => Box((done ? M.size(22).background(fill, CircleShape) : M.size(22).border(2, ring, CircleShape)).semantics({ contentDescription: says }), { contentAlignment: Alignment.Center }, done ? Icon("check", M.size(14), { tint: mark, bold: true }) : null);

widget = {
  // the plan as it stands in the app: week 7, 2 of 4 sessions done, Lower B next
  initialState: { pw: 7, idx: 2, cycle: 1, log: {}, last: null, hab: { day: "" }, hlog: {} },
  refreshMinutes: 720,
  // the 4-week dots move on and the checklist empties at midnight; at 20:00 what is still open turns orange
  timeline(ctx) {
    const d = new Date(ctx.now), eve = new Date(d.getFullYear(), d.getMonth(), d.getDate(), EVENING).getTime() + 1000;
    return [...(eve > ctx.now ? [{ at: eve, state: {} }] : []), ...midnights(ctx.now)];
  },
  leftOut: { small: ["habit"] },
  actions: {
    done(ctx) {
      const s = ctx.state, k = key(ctx.now, ctx.timeZone);
      s.last = { pw: s.pw, idx: s.idx, cycle: s.cycle, day: k };
      s.log = Object.fromEntries([...Object.entries(s.log).filter(([d]) => d !== k).slice(-60), [k, (s.log[k] ?? 0) + 1]]);
      s.idx += 1;
      if (s.idx >= SESSIONS.length) { s.idx = 0; if (s.pw >= WEEKS) { s.pw = 1; s.cycle += 1; } else s.pw += 1; }
    },
    undo(ctx) {
      const s = ctx.state, l = s.last; if (!l) return;
      s.pw = l.pw; s.idx = l.idx; s.cycle = l.cycle;
      const n = (s.log[l.day] ?? 1) - 1; s.log = { ...s.log }; if (n > 0) s.log[l.day] = n; else delete s.log[l.day];
      s.last = null;
    },
    // today's checklist: a new day starts empty
    habit(ctx, a) {
      const s = ctx.state, k = key(ctx.now, ctx.timeZone);
      if (!s.hab || s.hab.day !== k) s.hab = { day: k };
      s.hab[a.k] = typeof a.value === "boolean" ? a.value : !s.hab[a.k];
      const n = HABITS.filter(h => s.hab[h.k]).length;
      s.hlog = Object.fromEntries([...Object.entries(s.hlog ?? {}).filter(([d]) => d !== k).slice(-60), [k, n]]);
    },
  },
  render(ctx) {
    const W = ctx.width, H = ctx.height, E = edge(ctx), f = ctx.size, s = ctx.state, next = SESSIONS[s.idx];
    const today = s.hab && s.hab.day === key(ctx.now, ctx.timeZone) ? s.hab : {};
    const weekWords = "Week " + s.pw + " of " + WEEKS;
    const late = hourIn(ctx.now, ctx.timeZone) >= EVENING, ring = h => (late && !today[h.k] ? K.warn : K.line), open = h => today[h.k] ? "Done" : late ? "Not done yet" : "Not done";
    // the head: which program week, then the next session in large type, its main lift under it
    const head = (withLift, m = M, room = W - 2 * E) => Column(m, { verticalArrangement: gap(4) },
      say(weekWords, 15, Normal, K.soft),
      hero(K, next.name, room, M, 34),
      withLift ? say(next.lift, 15, Normal, K.soft, M, { maxLines: 2 }) : null);
    // the plates: this week's 4 sessions, done ones filled in their colour with a check, the next one ringed in its colour
    const plate = (i, m, mark) => {
      const ss = SESSIONS[i], done = i < s.idx, now = i === s.idx;
      const says = ss.name + (done ? ", done" : now ? ", next" : ", to do");
      return Box((done ? m.background(tone(ss), RoundedCornerShape(10)) : now ? m.border(2, tone(ss), RoundedCornerShape(10)).background(K.box, RoundedCornerShape(10)) : m.background(K.track, RoundedCornerShape(10))).semantics({ contentDescription: says }),
        { contentAlignment: Alignment.Center }, done && mark ? Icon("check", M.size(20), { tint: P("#FFFFFF", "#0E1216"), bold: true }) : null);
    };
    const plates = (h, grow, mark = h >= 28) => Row((grow ? M.weight(1) : M.height(h)).fillMaxWidth(), { horizontalArrangement: gap(6) }, SESSIONS.map((_, i) => plate(i, M.weight(1).fillMaxHeight(), mark)));
    // the cycle: 9 short bars, weeks behind in the accent, this week ringed
    const lane = () => Column(M.fillMaxWidth(), { verticalArrangement: gap(6) },
      Row(M.fillMaxWidth().height(8).semantics({ contentDescription: weekWords }), { horizontalArrangement: gap(4) },
        Array.from({ length: WEEKS }, (_, i) => Box(M.weight(1).fillMaxHeight().background(i < s.pw - 1 ? K.accent : i === s.pw - 1 ? K.line : K.track, CircleShape)))),
      Row(M.fillMaxWidth(), say("Week 1", 13, Normal, K.soft, M.weight(1)), say(s.cycle > 1 ? "Cycle " + s.cycle : "Deload 9", 13, Normal, K.soft)));
    // today's checklist, 3 ways: rows (tick + word), cells (tick over word) and discs (icon, a check when done)
    const hRow = h => Row(M.fillMaxWidth().heightIn({ min: 32 }).toggleable(!!today[h.k], action("habit", { k: h.k }), { role: Role.Checkbox }), { verticalAlignment: middle, horizontalArrangement: gap(10) },
      tick(!!today[h.k], ring(h), K.accent, K.onAccent, open(h)), say(h.name, 15, today[h.k] ? SemiBold : Normal, late && !today[h.k] ? K.warn : K.ink, M.weight(1)));
    const hRows = (g = 4) => Column(M.fillMaxWidth(), { verticalArrangement: gap(g) }, HABITS.map(hRow));
    const hCells = () => Row(M.fillMaxWidth(), { horizontalArrangement: gap(8) }, HABITS.map(h => Column(M.weight(1).clip(RoundedCornerShape(12)).toggleable(!!today[h.k], action("habit", { k: h.k }), { role: Role.Checkbox }).background(K.track).padding({ vertical: 8 }), { horizontalAlignment: Alignment.CenterHorizontally, verticalArrangement: gap(4) },
      tick(!!today[h.k], ring(h), K.accent, K.onAccent, open(h)), say(h.name, 13, today[h.k] ? SemiBold : Normal, late && !today[h.k] ? K.warn : K.ink))));
    const hDiscs = () => Row(M.fillMaxWidth(), { horizontalArrangement: Arrangement.SpaceBetween }, HABITS.map(h => Box((m => (late && !today[h.k] ? m.border(2, K.warn, CircleShape) : m))(M.size(32).clip(CircleShape).toggleable(!!today[h.k], action("habit", { k: h.k }), { role: Role.Checkbox }).background(today[h.k] ? K.accent : K.track)), { contentAlignment: Alignment.Center },
      Icon(today[h.k] ? "check" : h.icon, M.size(20), { tint: today[h.k] ? K.onAccent : late ? K.warn : K.ink, bold: !!today[h.k], contentDescription: h.name + (today[h.k] ? ", done" : ", not done") }))));
    const doneBtn = (m, h = 40, icon = W >= 180) => pill("Done", action("done"), K.accent, K.onAccent, m, h, icon ? "check" : null);
    const undoBtn = (h = 40) => OutlinedButton(M.size(W < 150 ? 32 : h), { onClick: action("undo"), enabled: !!s.last, shape: CircleShape, border: BorderStroke(1, K.line), colors: ButtonDefaults.outlinedButtonColors({ contentColor: K.ink }), contentPadding: PaddingValues(0) }, Icon("arrowBendUpLeft", M.size(20), { bold: true, contentDescription: "Undo" }));
    const keys = (h = 40) => Row(M.fillMaxWidth().padding({ horizontal: W < 150 ? 12 : 16, bottom: W < 150 || H < 180 ? 12 : 16 }), { horizontalArrangement: gap(W < 150 ? 6 : 8), verticalAlignment: middle }, doneBtn(M.weight(1), h), undoBtn(h));
    const root = (...c) => Surface({ color: K.ground, contentColor: K.ink }, Column(c));
    const low = H < 180, body = (...c) => Column(M.weight(1).fillMaxWidth().padding({ horizontal: E, top: low ? 14 : E, bottom: low ? 8 : 12 }), { verticalArrangement: gap(low ? 8 : 12) }, c);

    if (f === "small") return root(body(head(H >= 200 && W >= 150), H < 180 ? plates(10) : plates(28, true, H >= 230)), keys(H < 180 ? 36 : 40));
    if (f === "wide" && H < 160) return root(Row(M.fillMaxSize().padding({ start: E, end: 16 }), { verticalAlignment: middle, horizontalArrangement: gap(12) },
      head(false, M.weight(1), W / 2 - E), Column(M.width(120), { verticalArrangement: gap(8) }, hDiscs(), Row(M.fillMaxWidth(), { horizontalArrangement: gap(8) }, doneBtn(M.weight(1), 36, false), undoBtn(36)))));
    if (f === "wide") return root(Row(M.weight(1).fillMaxWidth().padding({ horizontal: E, top: low ? 14 : E, bottom: low ? 8 : 12 }), { horizontalArrangement: gap(16) },
      Column(M.weight(1), { verticalArrangement: gap(8) }, head(H >= 200, M, W / 2 - E), plates(12)), Column(M.weight(1), H >= 190 ? hRows() : [Spacer(M.weight(1)), hDiscs()])), keys(low ? 36 : 40));
    // large adds the last 4 weeks: a dot a day, lit on a training day
    const days = Array.from({ length: 28 }, (_, i) => key(ctx.now - (27 - i) * 86400000, ctx.timeZone));
    const trained = days.reduce((n, d) => n + (s.log[d] ?? 0), 0);
    const history = () => Column(M.fillMaxWidth(), { verticalArrangement: gap(6) },
      Row(M.fillMaxWidth(), say("Last 4 weeks", 13, Normal, K.soft, M.weight(1)), say(trained + (trained === 1 ? " session" : " sessions"), 13, SemiBold, K.ink)),
      Dots(M.fillMaxWidth().semantics({ contentDescription: trained + " sessions in the last 4 weeks" }), { data: days.map(d => (s.log[d] ? 1 : 0)), columns: 14, gap: 0.3, shape: "rounded", color: K.accent, today: 27 }));
    if (f === "tall") return H < 340 ? root(body(head(false), plates(10), hRows(0)), keys())
      : root(body(head(true), lane(), plates(28, true, H >= 380), hRows()), keys());
    const more = H >= 340;
    return more ? root(body(head(true), lane(), plates(28, true, true), hCells(), history()), keys(44))
      : root(body(head(true), plates(10), hCells()), keys());
  },
};
