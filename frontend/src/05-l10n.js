// Localisation: the locale and the labels come from Python with each mount; `UI.fmt` gives the same text as Python's
// `ardor.l10n.format_*` (numbers round half away from zero on the shortest decimal form, like Python's `Decimal`).
// Intl is used only to round digits (en-US, pinned) and to read the fields of an instant in a time zone.

UI.locale = null;
UI.labels = {};

/** Takes what Python sent: `{ locale, labels }`. */
UI.l10n = (data) => {
  UI.locale = data.locale;
  UI.labels = data.labels;
};

const L10N_HOLE = /\{(\w+)\}/g;
const L10N_FLOAT_DIGITS = 2; // a non-integer with no `digits`
const L10N_MONEY_DIGITS = 2;
const L10N_ZERO_DECIMALS = ["JPY", "KRW", "CLP", "VND", "ISK", "PYG", "UGX", "XAF", "XOF", "XPF"];
const L10N_ISO = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$/;
const L10N_ROUNDERS = new Map();
const L10N_ZONES = new Map();

/** The text of a label: `UI.t("common.cancel")`, `UI.t("grid.delete_rows", { count: 3 })` (`count` picks one/other). */
UI.t = (key, params = {}) => {
  let entry = UI.labels[key];
  if (entry === undefined) return key;
  if (typeof entry === "object") {
    const one = params.count === 1 || (params.count === 0 && UI.locale.zero_is_one);
    entry = one ? entry.one : entry.other;
  }
  return entry.replace(L10N_HOLE, (_, name) => params[name] ?? "");
};

function l10nRound(abs, digits) {
  let nf = L10N_ROUNDERS.get(digits);
  if (!nf) {
    const o = { useGrouping: false, minimumFractionDigits: digits, maximumFractionDigits: digits };
    L10N_ROUNDERS.set(digits, (nf = new Intl.NumberFormat("en-US", o)));
  }
  return nf.format(abs);
}

function l10nGroup(digits, sep) {
  const head = digits.length % 3 || 3;
  const parts = [digits.slice(0, head)];
  for (let i = head; i < digits.length; i += 3) parts.push(digits.slice(i, i + 3));
  return parts.join(sep);
}

function l10nBounds(value, digits) {
  if (digits == null) return Number.isInteger(value) ? [0, 0] : [L10N_FLOAT_DIGITS, L10N_FLOAT_DIGITS];
  return typeof digits === "number" ? [digits, digits] : digits;
}

function l10nNumber(value, digits) {
  const [low, high] = l10nBounds(value, digits);
  const [whole, frac = ""] = l10nRound(Math.abs(value), high).split(".");
  const kept = frac.replace(/0+$/, "").padEnd(low, "0");
  const text = l10nGroup(whole, UI.locale.group) + (kept ? UI.locale.decimal + kept : "");
  return /[1-9]/.test(whole + kept) && value < 0 ? `-${text}` : text;
}

function l10nFill(pattern, fields) {
  return pattern.replace(L10N_HOLE, (_, name) => fields[name]);
}

function l10nZoneFields(ms, zone) {
  let dtf = L10N_ZONES.get(zone);
  if (!dtf) {
    const o = { timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric" };
    L10N_ZONES.set(
      zone,
      (dtf = new Intl.DateTimeFormat("en-US", { ...o, hour: "numeric", minute: "numeric", second: "numeric" })),
    );
  }
  const p = Object.fromEntries(dtf.formatToParts(ms).map((x) => [x.type, Number(x.value)]));
  return { y: p.year, m: p.month, d: p.day, H: p.hour, M: p.minute, S: p.second };
}

/** Year, month, day, hour, minute, second of a date. An ISO text keeps its own fields, unless it has an offset and the
 *  locale has a time zone; a number is an instant (ms). */
function l10nParts(x) {
  let ms = null;
  if (x instanceof Date)
    return {
      y: x.getFullYear(),
      m: x.getMonth() + 1,
      d: x.getDate(),
      H: x.getHours(),
      M: x.getMinutes(),
      S: x.getSeconds(),
    };
  if (typeof x === "number") ms = x;
  else {
    const m = L10N_ISO.exec(x);
    if (!m) return null;
    const own = { y: +m[1], m: +m[2], d: +m[3], H: +(m[4] || 0), M: +(m[5] || 0), S: +(m[6] || 0) };
    if (!m[7] || !UI.locale.time_zone) return own;
    ms = Date.parse(x);
  }
  if (UI.locale.time_zone) return l10nZoneFields(ms, UI.locale.time_zone);
  const u = new Date(ms);
  return {
    y: u.getUTCFullYear(),
    m: u.getUTCMonth() + 1,
    d: u.getUTCDate(),
    H: u.getUTCHours(),
    M: u.getUTCMinutes(),
    S: u.getUTCSeconds(),
  };
}

const l10nPad = (n, size = 2) => String(n).padStart(size, "0");

function l10nDateFields(p) {
  const L = UI.locale;
  const wd = (new Date(Date.UTC(p.y, p.m - 1, p.d)).getUTCDay() + 6) % 7; // Monday first
  return {
    d: String(p.d),
    dd: l10nPad(p.d),
    m: String(p.m),
    mm: l10nPad(p.m),
    mmm: L.months_short[p.m - 1],
    mmmm: L.months[p.m - 1],
    yyyy: l10nPad(p.y, 4),
    wd: L.weekdays_short[wd],
    wwd: L.weekdays[wd],
  };
}

function l10nTimeFields(p) {
  return {
    H: String(p.H),
    HH: l10nPad(p.H),
    h: String(p.H % 12 || 12),
    mi: l10nPad(p.M),
    ss: l10nPad(p.S),
    ap: p.H < 12 ? "AM" : "PM",
  };
}

UI.fmt = {
  number: (value, digits) => l10nNumber(value, digits),
  money(value, currency) {
    const L = UI.locale;
    const code = currency || L.currency;
    const shown = l10nNumber(value, L10N_ZERO_DECIMALS.includes(code) ? 0 : L10N_MONEY_DIGITS);
    const negative = shown.startsWith("-");
    const text = negative ? shown.slice(1) : shown;
    const sym = L.symbols[code] ?? code;
    const body = L.money_after ? `${text}${L.money_gap}${sym}` : `${sym}${L.money_gap}${text}`;
    return negative ? `-${body}` : body;
  },
  percent: (value, digits = 1) => `${l10nNumber(value, digits)}${UI.locale.percent_gap}%`,
  /** `style`: short, medium, long, month_year, day_month, full. `x`: ISO text, Date or ms. */
  date(x, style = "short") {
    const p = l10nParts(x);
    return p ? l10nFill(UI.locale.patterns[style], l10nDateFields(p)) : String(x);
  },
  time(x, seconds = false) {
    const p = l10nParts(x);
    return p ? l10nFill(UI.locale.patterns[seconds ? "time_seconds" : "time"], l10nTimeFields(p)) : String(x);
  },
  datetime(x, style = "short", seconds = false) {
    const p = l10nParts(x);
    if (!p) return String(x);
    return `${l10nFill(UI.locale.patterns[style], l10nDateFields(p))} ${l10nFill(UI.locale.patterns[seconds ? "time_seconds" : "time"], l10nTimeFields(p))}`;
  },
  /** The number a person typed, by the locale's separators; `null` when it is not one. */
  parse(text) {
    const L = UI.locale;
    let clean = String(text).trim().replace(/[   ]/g, "");
    for (const junk of [L.symbol, L.currency, "%"]) clean = clean.split(junk).join("");
    if (L.group.trim()) clean = clean.split(L.group).join("");
    clean = clean.split(L.decimal).join(".");
    return /^[+-]?(\d+\.?\d*|\.\d+)$/.test(clean) ? Number(clean) : null;
  },
};

/** A table of label keys that reads as text: `LABELS.paragraph` is `UI.t(keys.paragraph)` at the moment it is read,
 *  so a module-level table follows the app's language. */
UI.tmap = (keys) =>
  new Proxy(keys, { get: (target, name) => (typeof target[name] === "string" ? UI.t(target[name]) : target[name]) });

// ---- typed dates: the order and separator of the locale's short date (`dd/mm/yyyy`, `mm/dd/yyyy`, `yyyy-mm-dd`...)

const L10N_TOKEN = /\{(dd|mm|yyyy)\}/g;
const L10N_ESCAPE = /[.*+?^$()|[\]\\]/g;
const L10N_DATE_RE = new Map();

/** `{ re, order }` of the short pattern: the regexp that reads a typed date and the fields it captures in order. */
function l10nDateRe() {
  const pattern = UI.locale.patterns.short;
  let hit = L10N_DATE_RE.get(pattern);
  if (!hit) {
    const order = [...pattern.matchAll(L10N_TOKEN)].map((m) => m[1]);
    const body = pattern.replace(/\{\w+\}|[^{]+/g, (part) => {
      if (!part.startsWith("{")) return part.replace(L10N_ESCAPE, "\\$&");
      return part === "{yyyy}" ? "(\\d{4})" : "(\\d{1,2})";
    });
    L10N_DATE_RE.set(pattern, (hit = { re: new RegExp(`^${body}$`), order }));
  }
  return hit;
}

function l10nReal(y, m, d) {
  const real = new Date(Date.UTC(y, m - 1, d));
  if (real.getUTCFullYear() !== y || real.getUTCMonth() !== m - 1 || real.getUTCDate() !== d) return "";
  return `${l10nPad(y, 4)}-${l10nPad(m)}-${l10nPad(d)}`;
}

Object.assign(UI.fmt, {
  /** An ISO date as the person types it: `21/12/2026`; "" when it is not one. */
  dateInput: (iso) => (L10N_ISO.test(iso || "") ? UI.fmt.date(iso, "short") : ""),
  /** What a person typed → ISO date, or "" if it is not a real date in the locale's order. */
  dateParse(text) {
    const { re, order } = l10nDateRe();
    const m = re.exec(String(text).trim());
    if (!m) return "";
    const f = Object.fromEntries(order.map((name, i) => [name, Number(m[i + 1])]));
    return l10nReal(f.yyyy, f.mm, f.dd);
  },
  /** `2026-12-21` typed → itself, or "" when it is not a real date. */
  isoParse(text) {
    const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(text).trim());
    return m ? l10nReal(+m[1], +m[2], +m[3]) : "";
  },
  /** `dd/mm/yyyy` in the app's words (`dd/mm/aaaa`): what the field shows while empty. */
  datePlaceholder: () =>
    l10nFill(UI.locale.patterns.short, { dd: UI.t("date.dd"), mm: UI.t("date.mm"), yyyy: UI.t("date.yyyy") }),
  /** Digits typed → the date with the locale's separator and field sizes; `range` allows two dates joined by " - ". */
  dateMask(text, range) {
    const { order } = l10nDateRe();
    const sep = UI.locale.patterns.short.replace(L10N_TOKEN, "").slice(0, 1) || "/";
    const sizes = order.map((name) => (name === "yyyy" ? 4 : 2));
    const full = sizes.reduce((a, b) => a + b, 0);
    const one = (digits) => {
      const parts = [];
      let at = 0;
      for (const size of sizes) {
        if (digits.length > at) parts.push(digits.slice(at, at + size));
        at += size;
      }
      return parts.join(sep);
    };
    const digits = text.replace(/\D/g, "").slice(0, range ? full * 2 : full);
    return range && digits.length > full ? `${one(digits.slice(0, full))} - ${one(digits.slice(full))}` : one(digits);
  },
});
