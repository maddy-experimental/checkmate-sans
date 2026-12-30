"""Small helpers for writing OpenType rules directly, without a feature file.

Everything the font does is built from four kinds of rule:
  single(a -> b)          swap one glyph for another
  multiple(a -> b c d)    swap one glyph for several
  context(...)            "if the glyphs around me look like this, run rule number N on me"
  look(...)               a context that ignores everything except a chosen set of glyphs, so the
                          neighbour it sees is the most recent glyph of that set, however far back
"""
from fontTools.ttLib import newTable
from fontTools.ttLib.tables import otTables as ot
from fontTools.otlLib.builder import buildCoverage

BASE, LIG, MARK, FREE = 1, 2, 3, 0          # glyph classes. FREE is never skipped by a filter.
SKIP_BASE, SKIP_LIG, SKIP_MARK, FILTER = 2, 4, 8, 16


class Rules:
    def __init__(self):
        self.order, self.cls = [".notdef"], {}
        self.gsub, self.gpos, self.top = [], [], {"GSUB": [], "GPOS": []}
        self.sets, self.set_index = [], {}
        self._cache = {}
        self.moving = None

    # ---- glyphs
    def glyph(self, name, cls=MARK):
        if name not in self.cls:
            self.order.append(name)
            self.cls[name] = cls
        return name

    def freeze(self):
        self.gid = {n: i for i, n in enumerate(self.order)}
        assert len(self.order) < 65535, len(self.order)

    def cov(self, glyphs):
        return buildCoverage(set(glyphs), self.gid)

    def classes(self, mapping, cls=ot.ClassDef):
        c = cls()
        c.classDefs = {g: k for g, k in mapping.items() if k}
        return c

    # ---- lookups
    def _add(self, table, kind, subtables, flag=0, only=None, top=False):
        l = ot.Lookup()
        l.LookupFlag = flag | (FILTER if only is not None else 0)
        if only is not None:
            key = frozenset(only)
            if key not in self.set_index:
                self.set_index[key] = len(self.sets)
                self.sets.append(key)
            l.MarkFilteringSet = self.set_index[key]
        l.LookupType, l.SubTable, l.SubTableCount = kind, subtables, len(subtables)
        where = self.gsub if table == "GSUB" else self.gpos
        where.append(l)
        i = len(where) - 1
        if top:
            self.top[table].append(i)
        return i

    def single(self, mapping, **k):
        items = sorted(mapping.items(), key=lambda kv: self.gid[kv[0]])
        key = ("s", tuple(items)) if not k and len(items) < 40 else None
        if key in self._cache and key:
            return self._cache[key]
        subs = []
        for i in range(0, max(1, len(items)), 12000):
            st = ot.SingleSubst()
            st.mapping = dict(items[i:i + 12000])
            subs.append(st)
        n = self._add("GSUB", 1, subs, **k)
        if key:
            self._cache[key] = n
        return n

    def multiple(self, mapping, **k):
        items, subs, chunk, size = sorted(mapping.items(), key=lambda kv: self.gid[kv[0]]), [], {}, 0
        for g, out in items:
            if size + 4 + 2 * len(out) > 50000:
                subs.append(chunk); chunk, size = {}, 0
            chunk[g] = list(out); size += 6 + 2 * len(out)
        subs.append(chunk)
        out = []
        for c in subs:
            st = ot.MultipleSubst(); st.mapping = c; out.append(st)
        return self._add("GSUB", 2, out, **k)

    def records(self, recs, pos=False):
        out = []
        for seq, idx in recs:
            r = ot.PosLookupRecord() if pos else ot.SubstLookupRecord()
            r.SequenceIndex, r.LookupListIndex = seq, idx
            out.append(r)
        return out

    def patterns(self, rules, table="GSUB", **k):
        """rules: [(before, input, after, records)], sets of glyphs per position; `before` reads outwards from the input.
        The first pattern that fits wins."""
        pos, subs = table == "GPOS", []
        for before, inp, after, recs in rules:
            st = ot.ChainContextPos() if pos else ot.ChainContextSubst()
            st.Format = 3
            st.BacktrackCoverage, st.BacktrackGlyphCount = [self.cov(c) for c in before], len(before)
            st.InputCoverage, st.InputGlyphCount = [self.cov(c) for c in inp], len(inp)
            st.LookAheadCoverage, st.LookAheadGlyphCount = [self.cov(c) for c in after], len(after)
            recs = self.records(recs, pos)
            if pos:
                st.PosLookupRecord, st.PosCount = recs, len(recs)
            else:
                st.SubstLookupRecord, st.SubstCount = recs, len(recs)
            subs.append(st)
        return self._add(table, 8 if pos else 6, subs, **k)

    def class_rules(self, tables, table="GSUB", **k):
        """tables: [(coverage, before classes, input classes, after classes, {input class: [(before, after, records)]})]"""
        pos, subs = table == "GPOS", []
        P = "Pos" if pos else "Sub"
        for cover, before, inp, after, rules in tables:
            st = getattr(ot, "ChainContext" + ("Pos" if pos else "Subst"))()
            st.Format, st.Coverage = 2, self.cov(cover)
            st.BacktrackClassDef = self.classes(before, ot.BacktrackClassDef) if before else None
            st.InputClassDef = self.classes(inp, ot.InputClassDef)
            st.LookAheadClassDef = self.classes(after, ot.LookAheadClassDef) if after else None
            sets = []
            for c in range(max(rules) + 1):
                if c not in rules:
                    sets.append(None)
                    continue
                s = getattr(ot, f"Chain{P}ClassSet")()
                rs = []
                for b, a, recs in rules[c]:
                    r = getattr(ot, f"Chain{P}ClassRule")()
                    r.Backtrack, r.BacktrackGlyphCount = list(b), len(b)
                    r.Input, r.InputGlyphCount = [], 1
                    r.LookAhead, r.LookAheadGlyphCount = list(a), len(a)
                    recs = self.records(recs, pos)
                    if pos:
                        r.PosLookupRecord, r.PosCount = recs, len(recs)
                    else:
                        r.SubstLookupRecord, r.SubstCount = recs, len(recs)
                    rs.append(r)
                setattr(s, f"Chain{P}ClassRule", rs); setattr(s, f"Chain{P}ClassRuleCount", len(rs))
                sets.append(s)
            setattr(st, f"Chain{P}ClassSet", sets); setattr(st, f"Chain{P}ClassSetCount", len(sets))
            subs.append(st)
        return self._add(table, 8 if pos else 6, subs, **k)

    def look(self, asking, answers, skip, **k):
        """asking: glyphs that want to know. answers: [(glyphs, rule)]: the most recent glyph out of all
        of these decides which rule runs."""
        before, only, rules = {}, set(), []
        for i, (glyphs, rule) in enumerate(answers, 1):
            for g in glyphs:
                before[g] = i
            only |= set(glyphs)
            rules.append(([i], [], [(0, rule)] if rule is not None else []))
        only |= {g for g in asking if self.cls[g] == MARK}
        return self.class_rules([(asking, before, {}, None, {0: rules})], flag=skip, only=only, **k)

    def goto(self, table_of):
        """table_of: {glyph: rule number}. One lookup that sends each glyph to its own rule."""
        numbers = sorted(set(table_of.values()))
        cls = {n: i for i, n in enumerate(numbers)}
        return self.class_rules([(table_of, None, {g: cls[n] for g, n in table_of.items()}, None,
                                  {cls[n]: [([], [], [(0, n)])] for n in numbers})])

    # ---- writing the tables
    def compile_into(self, font, varstore=None, features=("ccmp", "mark"), extra=None):
        def layout(tag, lookups, feature):
            t = newTable(tag)
            t.table = getattr(ot, tag)()
            t.table.Version = 0x00010000
            ll = ot.LookupList(); ll.Lookup, ll.LookupCount = lookups, len(lookups)
            ext = 7 if tag == "GSUB" else 9
            for l in lookups:
                wrapped = []
                for st in l.SubTable:
                    e = (ot.ExtensionSubst if tag == "GSUB" else ot.ExtensionPos)()
                    e.Format, e.ExtSubTable, e.ExtensionLookupType = 1, st, l.LookupType
                    wrapped.append(e)
                l.SubTable, l.LookupType = wrapped, ext
            t.table.LookupList = ll
            feats = [(feature, self.top[tag])] + list((extra or {}).get(tag, []))
            feats.sort(key=lambda f: f[0])
            fl = ot.FeatureList(); fl.FeatureRecord = []
            for name, idx in feats:
                fr = ot.FeatureRecord(); fr.FeatureTag = name; fr.Feature = ot.Feature()
                fr.Feature.FeatureParams, fr.Feature.LookupListIndex, fr.Feature.LookupCount = None, idx, len(idx)
                fl.FeatureRecord.append(fr)
            fl.FeatureCount = len(feats)
            t.table.FeatureList = fl
            sl = ot.ScriptList(); sl.ScriptRecord = []
            for s in ("DFLT", "latn"):
                sr = ot.ScriptRecord(); sr.ScriptTag = s; sr.Script = ot.Script()
                ls = ot.DefaultLangSys(); ls.ReqFeatureIndex, ls.LookupOrder = 0xFFFF, None
                ls.FeatureIndex, ls.FeatureCount = list(range(len(feats))), len(feats)
                sr.Script.DefaultLangSys, sr.Script.LangSysRecord, sr.Script.LangSysCount = ls, [], 0
                sl.ScriptRecord.append(sr)
            sl.ScriptCount = 2
            t.table.ScriptList = sl
            if tag == "GSUB" and self.moving:          # while a piece is in the air, leave some rules out
                axis_index, skip = self.moving
                fv = ot.FeatureVariations(); fv.Version = 0x00010000
                rec = ot.FeatureVariationRecord()
                cs = ot.ConditionSet(); c = ot.ConditionTable()
                c.Format, c.AxisIndex, c.FilterRangeMinValue, c.FilterRangeMaxValue = 1, axis_index, -1, -.01
                cs.ConditionTable, cs.ConditionCount = [c], 1
                sub = ot.FeatureTableSubstitution(); sub.Version = 0x00010000
                r = ot.FeatureTableSubstitutionRecord()
                r.FeatureIndex = [f[0] for f in feats].index(feature)
                r.Feature = ot.Feature(); r.Feature.FeatureParams = None
                r.Feature.LookupListIndex = [i for i in self.top[tag] if i not in skip]
                r.Feature.LookupCount = len(r.Feature.LookupListIndex)
                sub.SubstitutionRecord, sub.SubstitutionCount = [r], 1
                rec.ConditionSet, rec.FeatureTableSubstitution = cs, sub
                fv.FeatureVariationRecord, fv.FeatureVariationCount = [rec], 1
                t.table.Version, t.table.FeatureVariations = 0x00010001, fv
            font[tag] = t
        layout("GSUB", self.gsub, features[0])
        if self.gpos:
            layout("GPOS", self.gpos, features[1])
        g = newTable("GDEF"); g.table = ot.GDEF()
        g.table.Version = 0x00010003 if varstore else 0x00010002
        g.table.GlyphClassDef = self.classes(self.cls, ot.GlyphClassDef)
        g.table.AttachList = g.table.LigCaretList = g.table.MarkAttachClassDef = None
        m = ot.MarkGlyphSetsDef(); m.MarkSetTableFormat = 1
        m.Coverage, m.MarkSetCount = [self.cov(s) for s in self.sets], len(self.sets)
        g.table.MarkGlyphSetsDef = m
        if varstore:
            g.table.VarStore = varstore
        font["GDEF"] = g
