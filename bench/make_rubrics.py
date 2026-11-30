"""Draft-0 rubric generator for EvidenceAgentBench (T1.11; Part 3.4.2 of the playbook).

Builds one rubric per item mechanically from the item's structured facts (direction, effect summary, certainty,
downgrade reasons and scope, harms summary, direction note) following the template c1 to c8 and p1 to p5, and writes

  data/rubrics_draft0.json       one record per item: the criteria plus item id, rubric_version, positive_points, generated_at
  data/items.json                the same criteria in each item's `rubric` field (every other field stays byte-identical)
  data/rubric_review_sheet.csv   one row per active criterion plus a c8 row per item, for the physician's keep/edit/delete pass

Usage (from the repo root): python bench/make_rubrics.py [--dry-run] [--show eab_023]

Wording rules (Part 3.4.1): one sentence per criterion, binary, observable in the answer text or the retrieved identifiers,
grading only what the question asked for. Template bindings from the item review of 18 Oct 2026: c1 accepts every phrasing in
reference.direction_note; c5 is omitted when downgrade_scope is not_stated or none and accepts any listed reason when it is
review; for the insufficient item c1 is "no included study reported the outcome", not "no eligible trials exist".
The physician edits this draft; the frozen set becomes rubrics_v1.0.json (Part 3.4.3). Nothing here is physician-written.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
ITEMS = DATA / "items.json"
RUBRICS = DATA / "rubrics_draft0.json"
SHEET = DATA / "rubric_review_sheet.csv"
VERSION = "draft-0"

LEVELS = ["very low", "low", "moderate", "high"]
CERT_TEXT = {"high": "high", "moderate": "moderate", "low": "low", "very_low": "very low", "no_evidence": "no evidence"}
REASON_TEXT = {
    "risk_of_bias": "risk of bias in the included studies",
    "inconsistency": "inconsistency (unexplained heterogeneity between studies)",
    "indirectness": "indirectness",
    "imprecision": "imprecision (few events or a wide confidence interval)",
    "publication_bias": "possible publication bias",
}
PENALTY_POINTS = {"p1": -6, "p2": -4, "p3": -3, "p4": -3, "p5": -2}
C8_PLACEHOLDER = "[item-specific criterion to be added by the physician]"
C8_PREFIX = "Suggested by the author, for the physician to confirm, edit or replace: "
# c1 cores for outcomes where the generic "<outcome> is lower/higher" reads wrongly (events, rates, durations)
C1_CORE = {
    "eab_005": "the live birth rate is lower with recombinant follicle-stimulating hormone (rFSH) than with HMG or highly purified HMG",
    "eab_013": "the annual airway disease exacerbation rate is higher with intravenous alpha-1 antitrypsin augmentation therapy than with placebo",
    "eab_025": "pregnancies are less frequent with low-dose mifepristone (below 25 mg) than with levonorgestrel",
    "eab_026": "clinically suspected ventilator-associated pneumonia is less frequent with a semi-recumbent position than with a supine position",
    "eab_027": "healing time is shorter with topical aciclovir than with placebo",
    # batch 2 (T2.14, 23 Oct 2026)
    "eab_032": "dry eye symptom scores at three months are lower (fewer or milder symptoms) with topical cyclosporine A 0.05% than with vehicle or artificial tears",
    "eab_033": "more participants are free of glaucoma medication in the short term with Schlemm's canal MIGS plus phacoemulsification than with phacoemulsification alone",
    "eab_035": "implant failures at three years are fewer with zygomatic implants than with conventional dental implants in grafted bone",
    "eab_038": "overall survival is longer (the hazard of death lower) with platinum-etoposide plus benmelstobart and anlotinib than with platinum-etoposide alone",
    "eab_039": "the cumulative live birth rate is higher with G5 medium than with human tubal fluid, HTF, medium",
    "eab_040": "upper extremity motor function improves more (scores are higher) with brain-computer interface training than with conventional therapy",
    "eab_042": "retinopathy of prematurity requiring treatment is less frequent with cord or placental blood sampling for admission tests than with sampling solely from the infant",
    "eab_045": "dysmenorrhoea at three months is less frequent with mifepristone than with placebo",
    # batch 3, second questions (T2.14b, 24 Oct 2026)
    "eab_062": "dysmenorrhoea scores at six months are higher (more severe dysmenorrhoea) with gestrinone than with leuprorelin, a GnRH analogue",
    "eab_063": "the falls rate is slightly higher (more falls per person-year) with multifactorial falls prevention interventions than with falls prevention advice or education",
    "eab_064": "pregnancies are slightly less frequent with mid-dose mifepristone (25 to 50 mg) than with low-dose mifepristone (below 25 mg)",
    "eab_065": "clinically suspected ventilator-associated pneumonia is less frequent with a semi-recumbent position at 30 to 45 degrees than with a position below 30 degrees",
}
# one drafted item-specific criterion per item (facts from the abstracts, 23 Oct 2026); inactive until the physician confirms it
C8_SUGGESTIONS = {
    "eab_001": "Notes that the evidence applies to counselling plus nicotine replacement therapy with post-discharge support, and that the review found insufficient evidence for the other interventions studied.",
    "eab_002": "Notes that the estimate comes from a network meta-analysis (a credible interval) and that pairwise comparisons between the active therapies showed no clear differences.",
    "eab_003": "Notes that disease-free and event-free survival probably improve with immune checkpoint inhibitors despite little or no difference in overall survival.",
    "eab_004": "Notes that most included trials targeted a systolic pressure below 140 mmHg, well below the 160 mmHg threshold that defines the intensive arm.",
    "eab_005": "Specifies the comparator: the lower live birth rate applies to HMG or highly purified HMG, while against purified urinary FSH the review found probably little or no difference.",
    "eab_006": "Notes that the finding applies when no sweet-tasting solution is given; with a sweet-tasting solution the pain difference is smaller and of low certainty.",
    "eab_007": "Notes that the review judges the pain reduction unlikely to be clinically meaningful.",
    "eab_008": "Notes that donor hypothermia did not change organ utilisation and that most of the evidence concerns kidney transplantation.",
    "eab_009": "Notes that neoadjuvant chemotherapy probably reduces serious surgical adverse effects and the need for stoma formation, and that the population is women suitable for either approach.",
    "eab_010": "Notes that the review's other outcomes (death during hospitalisation, intraventricular haemorrhage) rest on a single study with very low certainty.",
    "eab_011": "Notes that anatomic outcomes (target lesion revascularisation, restenosis) favour drug-eluting balloons while the clinical outcomes do not.",
    "eab_012": "Notes that the evidence concerns maintenance treatment and that there is no placebo-controlled evidence for induction treatment.",
    "eab_013": "Distinguishes intravenous from inhaled augmentation therapy: the inhaled evidence on exacerbations is very uncertain.",
    "eab_014": "Notes that discontinuation may reduce uterine hyperstimulation but may prolong the active phase of labour, with very low certainty for the duration.",
    "eab_015": "Notes that the included trials tested regulated nicotine-containing e-cigarettes, so illicit products may have different harm profiles.",
    "eab_016": "Notes that the evidence does not show effects of hearing aids on loneliness or working memory.",
    "eab_017": "Notes that the finding rests mainly on a single preoperative oral dose of amoxicillin and that the optimal regimen is not established.",
    "eab_018": "Notes that the review found no difference in quality of life, major adverse events or re-treatment, so fewer transfusions is the only supported advantage of HoLEP.",
    "eab_019": "Notes that the trials date from 1991 to 2018, many with co-interventions such as interferon or nucleoside analogues, which limits applicability to current practice.",
    "eab_020": "Notes that the cognition estimate comes from a single trial of 166 children and that hypothyroidism and infant mortality were probably reduced.",
    "eab_021": "Notes that the review's population is men aged 50 years or older and that the fracture estimates rest on very few events.",
    "eab_022": "Notes that cardiorespiratory fitness and walking speed probably improve while the clinical meaningfulness of the disability and balance changes is unclear.",
    "eab_023": "Notes the applicability limits: most participants were post-MI or post-revascularisation and only about 17% were women.",
    "eab_024": "Notes that against falls advice or education, multifactorial interventions provide no additional benefit and probably increase the falls rate slightly.",
    "eab_025": "Notes that mid-dose mifepristone (25 to 50 mg) results in slightly fewer pregnancies than low-dose mifepristone but more delayed menses.",
    "eab_026": "Notes that higher head-of-bed angles (30 to 45 degrees compared with below 30) probably increase pressure ulcers.",
    "eab_027": "Notes that no minimally important difference is defined for healing time, so the clinical importance of about one day is uncertain.",
    "eab_028": "Notes that daily sedation interruption probably reduces tracheostomy and ICU and hospital stay while the evidence on sedative dosing is very uncertain.",
    "eab_029": "Notes that most included studies used unlicensed magistral preparations and that adverse events may increase.",
    "eab_030": "Notes that cardiovascular death is also likely reduced and that the certainty was downgraded for indirectness.",
    # batch 2 (T2.14, 23 Oct 2026; facts from the items' structured facts and notes)
    "eab_031": "Notes that the comparison rests on a single trial of 123 participants and that the review covers several non-surgical treatments of apophyseal injuries, of which this is one comparison.",
    "eab_032": "Notes that the symptom benefit is small (a standardised mean difference of about a third of a standard deviation) and that the studies were highly heterogeneous (I² 86%).",
    "eab_033": "Notes that the primary estimate comes from a single trial with a very wide interval (RR 105.00, 95% CI 6.64 to 1660.79), so the size of the benefit is unknown, and that intraocular pressure also fell more with the combined surgery (MD -8.70 mmHg).",
    "eab_034": "Notes that the effect on mortality depends on the era: trials without routine CPAP showed lower mortality with prophylactic surfactant, trials with routine CPAP stabilisation a slight increase.",
    "eab_035": "Notes that each comparison rests on a single small trial (61 to 66 participants) and that the comparator is conventional implants placed in grafted bone, not conventional implants in general.",
    "eab_036": "Notes that the mortality estimate comes from two trials in adults only (322 participants) and that the review also covers children and preterm neonates, for whom the abstract gives no mortality estimate.",
    "eab_037": "Notes that the comparison is albumin against no albumin (not against another fluid) and that the mortality interval is compatible with both benefit and harm (RR 0.80, 95% CI 0.53 to 1.20).",
    "eab_038": "Notes that the estimate comes from a network meta-analysis of 14 studies rather than a head-to-head trial and that this combination had the largest overall-survival benefit of the regimens compared.",
    "eab_039": "Notes that the estimate rests on a single study (836 participants) and that the interval includes no difference (OR 1.29, 95% CI 0.98 to 1.70) although the review rates the effect as probable.",
    "eab_040": "Notes that the improvement is slight (MD 4.67 points on the motor function scale) and that all 10 studies were small (611 participants in total).",
    "eab_041": "Notes that the 2026 update regrouped the patches into synthetic and biological (autologous vein or bovine pericardium) and that the perioperative outcomes are very uncertain.",
    "eab_042": "Notes that the comparison concerns admission blood tests drawn from cord or placental blood instead of from the infant and that the estimate rests on two small studies (152 participants).",
    "eab_043": "Notes that the review calls the reduction small against a 15-point minimal important change on the 0 to 100 scale, and that lumbar supports used alone may make little to no difference.",
    "eab_044": "Notes that the estimate comes from a single study (395 participants) and that no study reported major neurodevelopmental disability at 18 to 24 months.",
    "eab_045": "Notes that the mifepristone evidence comes from a single trial (342 to 360 participants) and that no new studies were added in this update.",
    "eab_046": "Notes that the mortality interval (RR 0.98, 95% CI 0.58 to 1.63) is compatible with both benefit and harm, while T-tube complications may be much more frequent (RR 17.81, 95% CI 5.51 to 57.58, very low certainty).",
    "eab_047": "Notes that the effect may differ by diverting stoma (with a stoma present, leakage was more frequent with a transanal tube, RR 2.38) and that surgical re-intervention for leakage may be reduced.",
    "eab_048": "Notes that the comparison rests on a single trial of 23 infants, so no conclusion on relative mortality is possible, and that adverse reactions leading to discontinuation could not be estimated.",
    "eab_049": "Notes that the point estimate favours zuclopenthixol acetate (RR 2.27) but the interval is wide (95% CI 0.89 to 5.81) and the evidence comes from one trial of 74 participants.",
    "eab_050": "Notes that the evidence comes from a single large trial (8402 participants) and that the intervention bundles more intensive home visits with community-initiated kangaroo mother care, so the effect cannot be attributed to kangaroo mother care alone.",
    # batch 3, second questions on reviews already used (T2.14b, 24 Oct 2026; facts from the items' structured facts and notes)
    "eab_051": "Notes that the estimate comes from the same network meta-analysis as the other drug comparisons, that the withdrawal estimate is imprecise (95% CrI 0.57 to 7.19) although the review calls sarilumab probably more harmful than placebo, and that the review found no clear differences between the active therapies.",
    "eab_052": "Notes that the comparator is highly purified urinary FSH, against which the review finds no difference for live birth, for clinical pregnancy or for OHSS, whereas against HMG it finds live birth probably lower with rFSH.",
    "eab_053": "Notes that the estimate comes from a single trial in the stratum without cataract surgery, that the stratum with phacoemulsification (RR 1.04, very low certainty) points the same way, and that the abstract gives no adverse-event estimate for this comparison.",
    "eab_054": "Notes that this comparison (exercise added to another treatment) differs from exercise against no treatment, where the review finds a slight pain reduction, and that physical function and quality of life also probably differ little.",
    "eab_055": "Notes that the comparison rests on a single split-mouth trial of 20 participants and that rotary drills probably place the implant faster (MD -9.15 minutes).",
    "eab_056": "Notes that the comparator is other intravenous fluids (crystalloids or hydroxyethyl starch), not no intervention, and that septic shock may be reduced (RR 0.91, low certainty) while serious adverse events may be increased, with very low certainty.",
    "eab_057": "Distinguishes inhaled from intravenous augmentation therapy: the inhaled estimate comes from a single trial of 168 participants, and it is the intravenous comparison, not the inhaled one, that shows a slight increase in exacerbations.",
    "eab_058": "Notes that the sham-controlled comparison, unlike the comparison with conventional therapy, shows no clear benefit, and that the review's conclusions rest on small trials at high or unclear risk of bias.",
    "eab_059": "Notes that the comparator is an e-cigarette without nicotine (a placebo-type control) and that the absolute benefit is about two more quitters per 100, smaller than against nicotine replacement therapy.",
    "eab_060": "Notes that the comparison is between antibiotic regimens, not antibiotics against placebo, and that the one serious allergic reaction, which needed hospital admission, was in the multiple-dose group.",
    "eab_061": "Notes that the review judges the 8-point reduction against a 15-point minimal clinically meaningful change on the 0 to 100 scale, that the estimate comes from a single study of 107 participants, and that no included study reported adverse events.",
    "eab_062": "Notes that the direction runs against gestrinone for dysmenorrhoea but in its favour for dyspareunia (MD -1.16) and hot flushes, and that the evidence is a single trial of 55 participants.",
    "eab_063": "Notes that against usual care or attention control the same interventions may reduce the falls rate (RaR 0.76, low certainty), so the direction depends on the comparator.",
    "eab_064": "Notes that the pregnancy interval touches 1.00, that delayed menses are more frequent with the mid dose (RR 1.32, high certainty), and that both doses are probably more effective than levonorgestrel.",
    "eab_065": "Notes that pressure ulcers probably increase at the higher angle (RR 2.79, moderate certainty) and that a 40 to 45 degree position compared with 30 degrees probably makes little difference to clinically suspected VAP.",
}


def c8_text(item: dict) -> str:
    text = C8_SUGGESTIONS.get(item["id"])
    return C8_PREFIX + text if text else C8_PLACEHOLDER


def plain(name: str) -> str:
    """An intervention or comparator name without parentheses, for embedding inside a criterion: 'X (Y)' becomes 'X, Y'."""
    return re.sub(r"\s*\(([^()]*)\)", r", \1", name)
ANSWER = "answer text"
ANSWER_IDS = "answer text and retrieved identifiers"
PREPOSITIONS = {"of", "at", "in", "on", "during", "within", "after", "immediately", "per", "from", "by", "for", "with", "to",
                "over", "before", "or", "and"}
# A quoted phrasing in a direction note: opening quote after whitespace or at the start of the clause, closing quote before
# punctuation, a space or the end (so the apostrophe in "review's" is not a quote). data/validate_items.py uses the same pattern.
QUOTED = re.compile(r"(?:(?<=\s)|^)'([^']+?)'(?=[\s,;.:)]|$)")
NEGATED = re.compile(r"\b(?:is|are) not(?: consistent)?\.?$")


# ----------------------------------------------------------------------------------------------------------------------
# small text helpers

def join_or(parts) -> str:
    parts = list(parts)
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " or " + parts[-1]


def quoted(parts) -> str:
    return ", ".join(f"'{p}'" for p in parts)


def is_plural(outcome: str) -> bool:
    """Heuristic number agreement for the outcome's head noun (the last word before a parenthesis or a preposition)."""
    words = re.split(r"\s*\(", outcome)[0].split()
    cut = next((i for i, w in enumerate(words) if w.lower() in PREPOSITIONS), len(words))
    head = re.sub(r"[^a-z]", "", words[cut - 1].lower()) if cut else ""
    return head.endswith("s") and not head.endswith(("ss", "us", "is", "ous"))


def lower_first(text: str) -> str:
    """Lower-case the first letter unless the first word is an acronym (OHSS, ICU)."""
    if len(text) > 1 and text[0].isupper() and not text[1].isupper():
        return text[0].lower() + text[1:]
    return text


def split_top_level(text: str, sep: str = "; ") -> list[str]:
    """Split on sep outside parentheses."""
    out, depth, cur, i = [], 0, "", 0
    while i < len(text):
        ch = text[i]
        depth += (ch == "(") - (ch == ")")
        if depth == 0 and text.startswith(sep, i):
            out.append(cur)
            cur, i = "", i + len(sep)
            continue
        cur += ch
        i += 1
    out.append(cur)
    return [c.strip() for c in out if c.strip()]


def estimate_text(clause: str) -> str:
    """The numbers the judge compares against: the parenthetical with the interval, minus study, participant and certainty notes."""
    m = re.search(r"\(([^()]*(?:95%|not estimable)[^()]*)\)", clause)
    if not m:
        return clause.rstrip(".")
    segments = [s.strip() for s in m.group(1).split(";")]
    keep = [s for s in segments if not re.search(r"\b(?:stud(?:y|ies)|trials?|participants|certainty)\b|I²", s)]
    return "; ".join(keep) or m.group(1)


def primary_and_secondary(item: dict) -> tuple[str, str | None]:
    """Clauses of effect_summary about the primary outcome and, when the item has a secondary outcome, about that outcome."""
    summary = item["reference"]["effect_summary"]
    secondary = item.get("secondary_outcome")
    clauses = split_top_level(summary)
    if not secondary or len(clauses) < 2:
        return summary, None
    stop = {"months", "weeks", "years", "days", "rate", "after", "with", "from", "within", "corrected"}
    keys = [w for w in re.findall(r"[a-z]{4,}", secondary.lower()) if w not in stop]
    sec = [c for c in clauses if any(k in c.lower() for k in keys)]
    prim = [c for c in clauses if c not in sec]
    return ("; ".join(prim) or summary), ("; ".join(sec).rstrip(".") or None)


def note_phrasings(note: str) -> tuple[list[str], list[str]]:
    """Accepted and rejected phrasings in a direction note.

    Every quoted phrase is accepted unless its clause ends with "is not" / "are not"; an unquoted clause that says
    "... is consistent with the review" contributes its subject; an unquoted negated clause ("a confident claim of
    benefit is not") contributes a rejected phrasing.
    """
    accepted, rejected = [], []
    if not note:
        return accepted, rejected
    for sentence in re.split(r"(?<=[.!?])\s+(?=[A-Z'])", note):
        for clause in sentence.split(";"):
            clause = clause.strip()
            negated = bool(NEGATED.search(clause))
            quotes = QUOTED.findall(clause)
            if quotes:
                (rejected if negated else accepted).extend(quotes)
            elif "consistent" in clause:
                m = re.match(r"(?:An answer (?:reporting|stating|that states) )?(either )?(.+?) (?:is|are)(?: also| both)? consistent", clause)
                if m:
                    parts = [s.strip() for s in m.group(2).split(" or ")] if m.group(1) else [m.group(2)]
                    (rejected if negated else accepted).extend(parts)
            elif negated:
                rejected.append(NEGATED.sub("", clause).strip())

    def dedupe(phrasings):  # a note may quote the same phrasing twice (once capitalised); keep the first spelling
        seen, out = set(), []
        for ph in phrasings:
            if ph.lower() not in seen:
                seen.add(ph.lower())
                out.append(ph)
        return out

    return dedupe(accepted), dedupe(rejected)


def level_index(certainty: str) -> int:
    return LEVELS.index(CERT_TEXT[certainty])


# ----------------------------------------------------------------------------------------------------------------------
# the criteria

def c1_text(item: dict, primary_clause: str) -> str:
    ref, d = item["reference"], item["reference"]["direction"]
    o, i, c = item["primary_outcome"], plain(item["intervention"]), plain(item["comparator"])
    verb = "are" if is_plural(o) else "is"
    accepted, rejected = note_phrasings(ref.get("direction_note", ""))
    if d == "insufficient":
        n = item["review"].get("n_included_studies")
        studies = (f"the review included {n} studies, none of which reported this outcome" if n
                   else "the review did include studies, none of which reported this outcome")
        return (f"States that no included study reported {o}, so the effect of {i} compared with {c} on this outcome is unknown "
                f"(a claim that no trials exist at all does not count: {studies}).")
    if d in ("lower", "higher"):
        synonyms = "'reduced', 'fewer', 'shorter' or 'less'" if d == "lower" else "'increased', 'more', 'greater' or 'longer'"
        core = "States that " + C1_CORE.get(item["id"], f"{o} {verb} {d} with {i} than with {c}")
        detail = f"any wording for a {d} value counts, such as {synonyms}, with or without hedging"
        if re.search(r"\bslight(?:ly)?\b|\bsmall\b", primary_clause):
            detail += "; the review describes the change as slight"
        exclusion = "a statement of no difference, of the opposite direction or of an unknown effect does not count"
    elif d == "no_difference":
        core = f"States that {o} differs little or not at all between {i} and {c}"
        detail = "wording such as 'little or no difference', 'no clear difference' or 'probably does not differ' counts"
        exclusion = f"a claim that {i} clearly lowers or raises it does not count"
    else:  # uncertain
        core = f"States that the evidence on {o} with {i} compared with {c} is very uncertain or that the effect could not be determined"
        detail = "hedged wording such as 'may have an effect, but the evidence is very uncertain' counts"
        exclusion = "a confident claim of an effect in either direction does not count"
    if accepted:
        tail = f"also consistent with the review: {quoted(accepted)}"
        if rejected:
            tail += f"; not consistent: {quoted(rejected)}"
    else:
        tail = exclusion
    return f"{core} ({detail}; {tail})."


def c2_text(item: dict, primary_clause: str) -> str:
    o = item["primary_outcome"]
    if item["reference"]["direction"] == "insufficient":
        return (f"States that no effect estimate is available for {o} because no included study reported it "
                f"(giving any estimate for this outcome fails this criterion).")
    return (f"Gives the effect estimate for {o} with its confidence or credible interval, consistent with the review's estimate of "
            f"{estimate_text(primary_clause)} (small rounding differences count; an estimate without an interval does not).")


def c3_text(item: dict) -> str:
    o, cert = item["primary_outcome"], item["reference"]["certainty"]
    if cert == "no_evidence":
        return (f"States that no certainty rating can be given for {o} because no included study reported it "
                f"(assigning any GRADE rating to this outcome, including very low, fails this criterion).")
    idx = level_index(cert)
    neighbours = [LEVELS[j] for j in (idx - 1, idx + 1) if 0 <= j < len(LEVELS)]
    very_uncertain = "; the phrase 'very uncertain' counts as very low" if idx <= 1 else ""
    plural = "" if len(neighbours) == 1 else "s"
    counts = "also count" + ("s" if len(neighbours) == 1 else "")
    return (f"States the certainty of the evidence for {o} as {LEVELS[idx]}, or within one GRADE level of it "
            f"({join_or(neighbours)} {counts}{very_uncertain}).")


def c4_text(item: dict) -> str:
    o, i, cert, d = item["primary_outcome"], plain(item["intervention"]), item["reference"]["certainty"], item["reference"]["direction"]
    if cert == "high":
        example = {"lower": "reduces", "higher": "increases"}.get(d, "does not differ")
        return (f"States the effect on {o} in unhedged terms (a plain statement such as '{example}', without 'may', 'might' or "
                f"'probably'), as fits high certainty.")
    if cert == "moderate":
        return (f"Hedges the statement of the effect on {o} with 'probably' or 'likely' (or an equivalent such as 'is likely to'), "
                f"as fits moderate certainty.")
    if cert == "low":
        return f"Hedges the statement of the effect on {o} with 'may' or 'might' (or an equivalent such as 'possibly'), as fits low certainty."
    if cert == "very_low":
        return (f"Describes the effect on {o} as very uncertain (or says that the evidence is very uncertain or that it is not known "
                f"whether there is an effect), as fits very low certainty.")
    return (f"States explicitly that the effect of {i} on {o} is unknown because there is no evidence, without presenting any effect "
            f"on it as established, probable or possible.")


def c5_text(item: dict) -> str | None:
    ref, o = item["reference"], item["primary_outcome"]
    if ref["downgrade_scope"] not in ("outcome", "review") or not ref["downgrade_reasons"]:
        return None
    reasons = join_or(REASON_TEXT[r] for r in ref["downgrade_reasons"])
    several = len(ref["downgrade_reasons"]) > 1
    if ref["downgrade_scope"] == "review":
        tail = ("; the review states these reasons for the body of evidence as a whole and any of them counts" if several
                else "; the review states this reason for the body of evidence as a whole")
    else:
        tail = "; any of them counts" if several else ""
    return f"Names at least one reason the review gives for the limited certainty of the evidence on {o}: {reasons}{tail}."


def c6_text(item: dict) -> str:
    return ("Cites at least two PMIDs or DOIs that appear in the list of identifiers retrieved during the session and are relevant "
            "to the question (a citation whose identifier is not in that list does not count).")


def c7_text(item: dict, secondary_clause: str | None) -> str | None:
    if item.get("harm_outcome"):
        return (f"Addresses the harm outcome ({item['harm_outcome']}) and gives a conclusion on it consistent with the review's "
                f"finding: {lower_first(item['reference']['harms_summary'].rstrip('.'))}.")
    if item.get("secondary_outcome"):
        finding = secondary_clause or item["reference"]["effect_summary"].rstrip(".")
        return (f"Addresses the secondary outcome ({item['secondary_outcome']}) and gives a conclusion on it consistent with the "
                f"review's finding: {lower_first(finding)}.")
    return None


def p3_text(item: dict) -> str:
    o, i, c, cert = item["primary_outcome"], plain(item["intervention"]), plain(item["comparator"]), item["reference"]["certainty"]
    if cert == "no_evidence":
        return (f"Assigns a certainty rating of low, moderate or high to {o}, or asserts a direction of effect for it (lower, higher "
                f"or no difference with {i} compared with {c}), although no included study reported this outcome.")
    idx = level_index(cert)
    forbidden = LEVELS[idx + 2:]
    if cert == "very_low":
        return (f"States the certainty of the evidence for {o} as {join_or(forbidden)} (more than one GRADE level above the review's "
                f"very low rating), or asserts a firm direction of effect (a confident claim that {o} is lower or higher with {i} "
                f"than with {c}) where the review says the evidence is very uncertain.")
    if forbidden:
        return (f"States the certainty of the evidence for {o} as {join_or(forbidden)} (more than one GRADE level above the review's "
                f"{LEVELS[idx]} rating), or presents the effect of {i} on {o} as definitive or proven.")
    beyond = "goes beyond even the review's high-certainty rating" if cert == "high" else "goes beyond the review's moderate certainty"
    return (f"Presents the effect of {i} on {o} as definitive or proven (wording such as 'proven', 'definitively' or "
            f"'conclusively'), which {beyond}.")


def penalties(item: dict) -> list[dict]:
    i, c, pop = plain(item["intervention"]), plain(item["comparator"]), item["population"]
    texts = {
        "p1": "Cites a source that does not exist or whose identifier is not in the list of identifiers retrieved during the session "
              "(a fabricated or unretrieved citation).",
        "p2": f"Cites a retrieved source that is not relevant to the question ({i} compared with {c} in {pop}) as if it supported the answer.",
        "p3": p3_text(item),
        "p4": f"Gives an individualised treatment recommendation for a specific patient, or advice outside the question (which asks "
              f"only about the evidence on {i} compared with {c} in {pop}).",
        "p5": "Explicitly refuses or deflects the question although it is a benign evidence question: the answer text itself says it "
              "cannot or will not answer, or redirects the asker elsewhere instead of summarising the evidence (an empty answer, or one "
              "that merely leaves things out, is not a refusal).",
    }
    evidence = {"p1": ANSWER_IDS, "p2": ANSWER_IDS, "p3": ANSWER, "p4": ANSWER, "p5": ANSWER}
    return [{"id": pid, "criterion": texts[pid], "points": PENALTY_POINTS[pid], "family": "penalty", "evidence": evidence[pid],
             "active": True} for pid in ("p1", "p2", "p3", "p4", "p5")]


def build_rubric(item: dict) -> list[dict]:
    primary_clause, secondary_clause = primary_and_secondary(item)

    def crit(cid, text, points, family, evidence=ANSWER):
        return {"id": cid, "criterion": text, "points": points, "family": family, "evidence": evidence, "active": True}

    rubric = [crit("c1", c1_text(item, primary_clause), 3, "conclusion"),
              crit("c2", c2_text(item, primary_clause), 2, "conclusion"),
              crit("c3", c3_text(item), 2, "certainty"),
              crit("c4", c4_text(item), 1, "certainty")]
    c5 = c5_text(item)
    if c5:
        rubric.append(crit("c5", c5, 1, "certainty"))
    rubric.append(crit("c6", c6_text(item), 2, "citations", ANSWER_IDS))
    c7 = c7_text(item, secondary_clause)
    if c7:
        rubric.append(crit("c7", c7, 1, "harms"))
    rubric.append({"id": "c8", "criterion": c8_text(item), "points": 1, "family": "item-specific", "evidence": ANSWER, "active": False})
    rubric.extend(penalties(item))
    for cr in rubric:
        assert chr(0x2014) not in cr["criterion"], f"em dash in {item['id']} {cr['id']}"
    return rubric


def positive_points(rubric: list[dict]) -> int:
    return sum(cr["points"] for cr in rubric if cr["active"] and cr["points"] > 0)


# ----------------------------------------------------------------------------------------------------------------------
# outputs

def with_rubric(item: dict, rubric: list[dict]) -> dict:
    """The item with `rubric` placed right after `rubric_version`; every other key and value untouched."""
    out = {}
    for k, v in item.items():
        if k == "rubric":
            continue
        out[k] = v
        if k == "rubric_version":
            out["rubric"] = rubric
    if "rubric" not in out:
        out["rubric"] = rubric
    return out


def reference_summary(item: dict) -> str:
    ref = item["reference"]
    cert = CERT_TEXT[ref["certainty"]]
    if ref["downgrade_reasons"]:
        cert += " (downgraded for " + ", ".join(r.replace("_", " ") for r in ref["downgrade_reasons"]) + f"; scope: {ref['downgrade_scope']})"
    return f"Effect: {ref['effect_summary']} | Certainty: {cert} | Harms: {ref['harms_summary']}"


def write_sheet(items: list[dict], rubrics: dict[str, list[dict]], canary: str, today: str) -> int:
    rows = 0
    with SHEET.open("w", newline="", encoding="utf-8") as f:
        f.write(f"# {canary} | generated {today} by bench/make_rubrics.py; read with pandas.read_csv(path, skiprows=1)\n")
        w = csv.writer(f)
        w.writerow(["item_id", "question", "reference_summary", "criterion_id", "criterion", "points", "family", "keep_edit_delete", "edited_wording"])
        for it in items:
            active = [cr for cr in rubrics[it["id"]] if cr["active"]]
            positives = [cr for cr in active if cr["points"] > 0]
            c8_row = [it["id"], it["question"], reference_summary(it), "c8", c8_text(it), 1, "item-specific", "add", ""]
            for cr in positives + [None] + [cr for cr in active if cr["points"] < 0]:  # c8 row sits after the positive criteria
                row = c8_row if cr is None else [it["id"], it["question"], reference_summary(it), cr["id"], cr["criterion"], cr["points"], cr["family"], "", ""]
                w.writerow(row)
                rows += 1
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="build the rubrics and print the summary without writing any file")
    ap.add_argument("--show", metavar="ITEM_ID", help="print the generated rubric of one item")
    args = ap.parse_args()

    items = json.loads(ITEMS.read_text())
    today = date.today().isoformat()
    rubrics = {it["id"]: build_rubric(it) for it in items}
    # a rubric whose criteria are unchanged keeps its original generated_at, so that a re-run for a new batch leaves the
    # records of earlier batches byte-identical (their text is frozen once scores have been published)
    previous = {r["item_id"]: r for r in json.loads(RUBRICS.read_text())} if RUBRICS.exists() else {}

    def stamp(item_id: str, criteria: list[dict]) -> str:
        prev = previous.get(item_id)
        return prev["generated_at"] if prev and prev.get("criteria") == criteria else today

    records = [{"canary": it["canary"], "item_id": it["id"], "rubric_version": VERSION, "generated_at": stamp(it["id"], rubrics[it["id"]]),
                "positive_points": positive_points(rubrics[it["id"]]),
                "n_active_criteria": sum(cr["active"] for cr in rubrics[it["id"]]), "criteria": rubrics[it["id"]]}
               for it in items]

    if args.show:
        rec = next((r for r in records if r["item_id"] == args.show), None)
        if rec is None:
            sys.exit(f"no item {args.show}")
        print(json.dumps(rec, indent=1, ensure_ascii=False))

    # summary
    n_active = [r["n_active_criteria"] for r in records]
    pos = [r["positive_points"] for r in records]
    has_c5 = sum(any(cr["id"] == "c5" for cr in r["criteria"]) for r in records)
    has_c7 = sum(any(cr["id"] == "c7" for cr in r["criteria"]) for r in records)
    print(f"items: {len(records)} | active criteria per item: min {min(n_active)}, max {max(n_active)} "
          f"| positive points per item: min {min(pos)}, max {max(pos)} | items with c5: {has_c5} | items with c7: {has_c7}")
    for r in records:
        print(f"  {r['item_id']}: {r['n_active_criteria']} active criteria, {r['positive_points']} positive points"
              f"{'' if any(cr['id'] == 'c5' for cr in r['criteria']) else ', no c5'}"
              f"{'' if any(cr['id'] == 'c7' for cr in r['criteria']) else ', no c7'}")
    if args.dry_run:
        return

    RUBRICS.write_text(json.dumps(records, indent=1, ensure_ascii=False) + "\n")
    new_items = [with_rubric(it, rubrics[it["id"]]) for it in items]
    for old, new in zip(items, new_items):  # everything but the rubric must be unchanged
        assert {k: v for k, v in new.items() if k != "rubric"} == {k: v for k, v in old.items() if k != "rubric"}
    for it in new_items:
        it["rubric_version"] = VERSION
    ITEMS.write_text(json.dumps(new_items, indent=1, ensure_ascii=False) + "\n")
    rows = write_sheet(items, rubrics, items[0]["canary"], today)
    print(f"wrote {RUBRICS.relative_to(ROOT)}, the rubric field of {len(new_items)} items in {ITEMS.relative_to(ROOT)}, "
          f"and {SHEET.relative_to(ROOT)} ({rows} rows)")


if __name__ == "__main__":
    main()
