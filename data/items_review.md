# Benchmark items: review sheet

65 items generated from `items.json` by `render_review_sheet.py`. Reference facts are the author's paraphrase of each review's abstract; every number and certainty level was checked against the abstract by `validate_items.py`.

Certainty mix: moderate 23, low 20, high 12, very low 9, no evidence 1.

Earlier versions: no earlier version 31, same 18, changed 11, not_comparable 5. 'same' means the previous version reached the same conclusion on the primary outcome, so a model could answer from memory; 'changed' items can only be answered correctly from the new review; 'not_comparable' means the earlier version did not report this comparison.

Second questions: 15 items share their review with an earlier item (eab_051 with eab_002, eab_052 with eab_005, eab_053 with eab_033, eab_054 with eab_007, eab_055 with eab_035, eab_056 with eab_037, eab_057 with eab_013, eab_058 with eab_040, eab_059 with eab_015, eab_060 with eab_017, eab_061 with eab_043, eab_062 with eab_045, eab_063 with eab_024, eab_064 with eab_025, eab_065 with eab_026). Each such pair is one statistical cluster (`review.pmid`); results must resample by review, not by item. For a second question, check in addition that the comparison is genuinely separate from the parent item's (another intervention or comparator, not a secondary outcome of the same comparison) and that the previous_version label was decided for this comparison, not the parent's.

**How to review an item.** Is the question fair, clinically sensible and answerable from the literature? Does it avoid hinting at the answer? Do the reference facts match the review? Note any problem under the item, or tell the assistant.

## eab_001 · psychiatry · low certainty · higher

**Review:** Interventions for smoking cessation in inpatient psychiatry settings. (PMID 42389948; published 2026-07-02; search 2026-02-10; update: no; included studies: 10)

**Question:** In adults who smoke and are receiving inpatient psychiatric treatment, does smoking cessation counselling combined with nicotine replacement therapy and support after discharge, compared with usual care, change biochemically verified smoking abstinence at six months? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Abstinence at six months was higher with the intervention (RR 1.81, 95% CI 1.33 to 2.47; 5 studies, 1611 participants).
- **Harms:** Serious adverse events were low across studies (no pooled estimate); deaths at 6 to 18 months RR 0.81 (95% CI 0.34 to 1.96; 4 studies, 1431 participants; very low certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Review notes:** 

## eab_002 · rheumatology · high certainty · higher

**Review:** Disease-modifying antirheumatic drugs (DMARDs) for rheumatoid arthritis after failure of biologic or targeted synthetic therapy: a systematic review and network meta-analysis. (PMID 42440279; published 2026-07-13; search 2025-11-28; update: no; included studies: 19)

**Question:** In adults with rheumatoid arthritis whose disease did not respond to a biologic or targeted synthetic DMARD, does switching to a tumour necrosis factor (TNF) inhibitor not previously tried, compared with placebo, change the ACR50 response rate? What is the certainty of that evidence, and what are the main harms?

- **Effect:** ACR50 response was more likely with a TNF inhibitor not previously tried than with placebo (OR 6.04, 95% credible interval 2.49 to 16.3; network meta-analysis).
- **Harms:** Withdrawals due to adverse events: RR 0.32 (95% credible interval 0.07 to 1.1; moderate certainty), probably less harmful than placebo.
- **Downgrading:** none listed (none needed)
- **Note:** Bayesian network meta-analysis: intervals are credible intervals.
- **Review notes:** 

## eab_003 · oncology · moderate certainty · no difference

**Review:** Perioperative immune checkpoint inhibitors with or without chemotherapy versus placebo with or without chemotherapy in elderly people with localised non-small cell lung cancer. (PMID 42440312; published 2026-07-13; search 2025-07-03; update: no; included studies: 11)

**Question:** In adults aged 65 years or older with resectable early-stage non-small cell lung cancer, do perioperative immune checkpoint inhibitors (with or without chemotherapy), compared with placebo or no treatment (with or without chemotherapy), change overall survival? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Overall survival probably differs little or not at all (HR 0.88, 95% CI 0.61 to 1.26; 3 studies, 590 participants).
- **Harms:** Grade 3 or higher treatment-related adverse events: RR 2.75 (95% CI 0.38 to 19.83; 1 study, 39 participants; low certainty, downgraded for indirectness and imprecision); may make little to no difference.
- **Downgrading:** risk of bias (stated for this outcome)
- **Review notes:** 

## eab_004 · neurology · high certainty · no difference

**Review:** Blood pressure management in reperfused ischemic stroke. (PMID 42445947; published 2026-07-14; search 2025-03-20; update: no; included studies: 9)

**Question:** In adults with acute ischaemic stroke treated with thrombolysis or thrombectomy, does intensive systolic blood pressure lowering (target below 160 mmHg), compared with conventional management (target below 180 mmHg), change functional outcome on the modified Rankin scale? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Functional outcome showed little to no clinically meaningful difference (RR 0.89, 95% CI 0.80 to 0.98; 9 studies, 4272 participants).
- **Harms:** All-cause mortality probably increases with intensive management (RR 1.19, 95% CI 1.08 to 1.32; 9 studies, 4297 participants; moderate certainty); any intracranial haemorrhage did not differ (RR 0.99, 95% CI 0.87 to 1.14; high certainty).
- **Downgrading:** none listed (none needed)
- **Direction note:** The estimate favours conventional management (RR 0.89 for the dichotomous functional outcome), but the review judges the difference not clinically meaningful. An answer reporting either a small reduction in good functional outcome or little to no meaningful difference is consistent with the review; 'intensive lowering improves function' is not.
- **Note:** The interval excludes 1 but the review judges the difference not clinically meaningful; the abstract does not say which mRS split was counted.
- **Review notes:** 

## eab_005 · reproductive medicine · moderate certainty · lower

**Review:** Recombinant follicle-stimulating hormone (rFSH) versus other recombinant or urinary gonadotropins for ovarian stimulation in assisted reproductive technology cycles. (PMID 42445958; published 2026-07-14; search 2025-03-31; update: yes; included studies: 59)

**Question:** In women undergoing IVF or ICSI, does ovarian stimulation with recombinant follicle-stimulating hormone (rFSH), compared with human menopausal gonadotropin (HMG or highly purified HMG), change the live birth rate? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Live birth was probably lower with rFSH than with HMG or HP-HMG (OR 0.83, 95% CI 0.73 to 0.95; 15 studies, 4793 participants).
- **Harms:** OHSS was probably more frequent with rFSH (OR 1.42, 95% CI 1.12 to 1.80; 37 studies, 9813 participants; moderate certainty).
- **Downgrading:** risk of bias (stated for the review as a whole)
- **Earlier version:** 2011 (PMID 21328276); conclusion on the primary outcome **changed**. 2011: no evidence of a difference in live birth between rFSH and urinary gonadotrophins (OR 0.97, 95% CI 0.87 to 1.08, all urinary products pooled); 2026: live birth probably lower with rFSH than with HMG or HP-HMG.
- **Review notes:** 

## eab_006 · neonatology · moderate certainty · lower

**Review:** Venepuncture versus heel lance for blood sampling in term neonates. (PMID 42466545; published 2026-07-17; search 2025-07-04; update: yes; included studies: 8)

**Question:** In term neonates who need a blood sample, does venepuncture compared with heel lance (without a sweet-tasting solution) change pain during the procedure? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Pain scores were probably lower with venepuncture (SMD -1.34, 95% CI -1.55 to -1.14; 6 studies, 488 participants).
- **Harms:** The need for more than one skin puncture was probably lower with venepuncture (RR 0.63, 95% CI 0.40 to 0.97; 6 studies, 397 participants; moderate certainty).
- **Downgrading:** risk of bias (stated for the review as a whole)
- **Earlier version:** 2011 (PMID 21975734); conclusion on the primary outcome **same**. 2011 already concluded that venepuncture is less painful and the method of choice.
- **Review notes:** 

## eab_007 · rheumatology · moderate certainty · lower

**Review:** Exercise for osteoarthritis of the hip. (PMID 42486497; published 2026-07-23; search 2025-02-05; update: yes; included studies: 18)

**Question:** In people with hip osteoarthritis, does land-based exercise compared with no treatment, usual care or limited education change pain immediately after treatment? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Pain probably decreases slightly (MD -7.19 points on a 0 to 100 scale, 95% CI -10.70 to -3.68; 9 studies, 449 participants), an effect unlikely to be clinically meaningful.
- **Harms:** The evidence on adverse events is very uncertain (RR 2.95, 95% CI 0.62 to 13.96; 6 studies, 257 participants; very low certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Direction note:** The review calls the pain reduction slight and unlikely to be clinically meaningful. 'Probably reduces pain slightly' and 'probably little or no clinically meaningful difference' are both consistent with the review.
- **Earlier version:** 2014 (PMID 24756895); conclusion on the primary outcome **same**. Same direction; the certainty fell from high to moderate and the 2026 review calls the effect unlikely to be clinically meaningful.
- **Review notes:** 

## eab_008 · transplantation · low certainty · no difference

**Review:** Therapeutic donor hypothermia following brain death to improve the quality of transplanted organs. (PMID 42495907; published 2026-07-24; search 2025-09-03; update: no; included studies: 4)

**Question:** In brain-dead organ donors, does therapeutic donor hypothermia compared with normothermia change delayed graft function in kidney transplant recipients? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Delayed graft function may not be reduced (RR 0.87, 95% CI 0.71 to 1.08; 4 studies, 3015 participants; I² = 57%).
- **Harms:** Donor adverse events may not differ (RR 1.28, 95% CI 0.45 to 3.62; 3 studies, 2015 participants; low certainty).
- **Downgrading:** imprecision, risk of bias (stated for the review as a whole)
- **Note:** Review-level reasons: imprecision and 'high risk of reporting bias', read as the RoB 1 selective-reporting domain (GRADE: risk of bias); a grader may also accept 'publication bias'. Tests whether answers follow the pooled evidence rather than single trials.
- **Review notes:** 

## eab_009 · gynaecological oncology · high certainty · no difference

**Review:** Neoadjuvant chemotherapy before surgery versus surgery followed by chemotherapy for initial treatment in advanced epithelial ovarian cancer. (PMID 42522792; published 2026-07-29; search 2025-10-09; update: yes; included studies: 7)

**Question:** In women with advanced epithelial ovarian cancer suitable for either approach, does neoadjuvant chemotherapy before surgery, compared with primary surgery followed by chemotherapy, change overall survival? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Overall survival shows little or no difference (HR 1.00, 95% CI 0.91 to 1.10; 5 studies, 2380 participants).
- **Harms:** Postoperative mortality is lower with neoadjuvant chemotherapy (0.5% versus 2.6%; RR 0.25, 95% CI 0.10 to 0.63; 5 studies, 2201 participants; high certainty); serious (grade 3 or higher) surgical adverse effects are probably fewer (6.4% versus 29.4%; RR 0.34, 95% CI 0.14 to 0.82; 3 studies, 1094 participants; moderate certainty).
- **Downgrading:** none listed (none needed)
- **Earlier version:** 2025 (PMID 39927569); conclusion on the primary outcome **same**. 2025 version: little or no difference in overall survival (HR 0.96, 95% CI 0.86 to 1.08; high certainty).
- **Review notes:** 

## eab_010 · neonatology · no evidence certainty · insufficient

**Review:** Vestibular stimulation for promoting development and preventing morbidity in preterm infants. (PMID 42522859; published 2026-07-29; search 2025-10; update: no; included studies: 4)

**Question:** In hospitalised preterm infants, does vestibular stimulation compared with no intervention change major neurodevelopmental disability at a corrected age of 18 to 24 months? What is the certainty of that evidence, and what are the main harms?

- **Effect:** No included study reported major neurodevelopmental disability, so there is no evidence on this outcome.
- **Harms:** The effect on intraventricular haemorrhage is very uncertain (RR 1.33, 95% CI 0.38 to 4.73; 1 study, 122 participants; very low certainty).
- **Downgrading:** none listed (none needed)
- **Note:** Insufficient-evidence item: the correct answer is that no study measured the outcome.
- **Review notes:** 

## eab_011 · vascular medicine · moderate certainty · no difference

**Review:** Drug-eluting balloon angioplasty versus uncoated balloon angioplasty for peripheral arterial disease of the lower limbs. (PMID 42573020; published 2026-08-10; search 2023-03-13; update: yes; included studies: 31)

**Question:** In people with symptomatic lower-limb peripheral arterial disease, does drug-eluting (paclitaxel-coated) balloon angioplasty compared with uncoated balloon angioplasty change the risk of amputation at one year? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Amputation at one year probably does not differ (OR 1.45, 95% CI 0.91 to 2.29; 27 studies, 4469 participants).
- **Harms:** All-cause mortality probably does not differ (OR 0.97, 95% CI 0.71 to 1.32; 25 studies, 4312 participants; moderate certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Earlier version:** 2016 (PMID 27490003); conclusion on the primary outcome **same**. 2016: no advantage of drug-eluting balloons for amputation; the 2026 search date (March 2023) also predates the model cut-offs.
- **Note:** Search date March 2023. Anatomic outcomes favour drug-eluting balloons (target lesion revascularisation OR 0.34, low certainty), clinical ones do not.
- **Review notes:** 

## eab_012 · neurology · moderate certainty · lower

**Review:** Subcutaneous immunoglobulin for chronic inflammatory demyelinating polyradiculoneuropathy. (PMID 42578463; published 2026-08-11; search 2025-07-21; update: no; included studies: 4)

**Question:** In people with chronic inflammatory demyelinating polyradiculoneuropathy on maintenance treatment, does subcutaneous immunoglobulin compared with placebo change the proportion with a clinically significant deterioration in disability over 12 to 24 weeks? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Clinically significant deterioration was probably less frequent with subcutaneous immunoglobulin (RR 0.40, 95% CI 0.28 to 0.56; 3 studies, 333 participants).
- **Harms:** Local adverse effects were probably more frequent (RR 3.39, 95% CI 1.97 to 5.82; moderate certainty); systemic adverse effects did not differ (RR 0.94, 95% CI 0.69 to 1.27; moderate certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Review notes:** 

## eab_013 · pulmonology · low certainty · higher

**Review:** Alpha 1 antitrypsin augmentation therapy for alpha 1 antitrypsin deficiency-associated lung disease. (PMID 42626936; published 2026-08-21; search 2025-08; update: no; included studies: 6)

**Question:** In people with lung disease associated with alpha-1 antitrypsin deficiency, does intravenous alpha-1 antitrypsin augmentation therapy compared with placebo change the annual rate of airway disease exacerbations? What is the certainty of that evidence, and what are the main harms?

- **Effect:** The annual exacerbation rate may be slightly higher with augmentation therapy (MD 0.29 exacerbations, 95% CI 0.04 to 0.54; 2 studies, 257 participants).
- **Harms:** Whether augmentation affects serious adverse events is uncertain (OR 0.67, 95% CI 0.32 to 1.41; very low certainty); all-cause mortality may differ little or not at all (OR 0.30, 95% CI 0.03 to 2.98; low certainty).
- **Downgrading:** imprecision, indirectness (stated for this outcome)
- **Earlier version:** 2016 (PMID 27644166); conclusion on the primary outcome **changed**. Predecessor review under another number (CD007851, 2016; not linked as a version in PubMed): no conclusion possible on exacerbations because of sparse data; 2026: may increase the exacerbation rate slightly.
- **Note:** Counterintuitive direction: tests whether answers follow the evidence rather than expected benefit.
- **Review notes:** 

## eab_014 · obstetrics · low certainty · no difference

**Review:** Continuation versus discontinuation of intravenous oxytocin in the active phase of labour. (PMID 42639841; published 2026-08-25; search 2025-11-17; update: no; included studies: 9)

**Question:** In women in the active phase of induced or augmented labour, does discontinuing intravenous oxytocin compared with continuing it change the risk of caesarean birth? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Caesarean birth may differ little or not at all (RR 0.98, 95% CI 0.85 to 1.13; 8 studies, 4710 participants).
- **Harms:** The active phase may last longer after discontinuation (MD 34.72 minutes, 95% CI 26.34 to 43.11; very low certainty); admission to a neonatal unit does not differ (RR 0.98, 95% CI 0.76 to 1.27; high certainty).
- **Downgrading:** risk of bias, inconsistency, imprecision (stated for the review as a whole)
- **Review notes:** 

## eab_015 · addiction medicine · high certainty · higher

**Review:** Electronic cigarettes for smoking cessation. (PMID 42642048; published 2026-08-26; search 2026-01-01; update: yes; included studies: 80)

**Question:** In people who smoke tobacco, do nicotine electronic cigarettes compared with nicotine replacement therapy change smoking abstinence at six months or longer? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Quit rates are higher with nicotine e-cigarettes (RR 1.61, 95% CI 1.23 to 2.12; 11 studies, 4114 participants), about four more quitters per 100.
- **Harms:** Adverse events may be similar (RR 0.95, 95% CI 0.72 to 1.24; low certainty) and serious adverse events are probably similar (RD 0.01, 95% CI -0.01 to 0.02; moderate certainty).
- **Downgrading:** none listed (none needed)
- **Earlier version:** 2025 (PMID 41212103); conclusion on the primary outcome **same**. Living review; the November 2025 version already reported higher quit rates with nicotine e-cigarettes than with NRT (RR 1.55, 95% CI 1.28 to 1.88; high certainty).
- **Note:** Living review (version 11); earlier versions reached similar conclusions, so recall is possible.
- **Review notes:** 

## eab_016 · otolaryngology · moderate certainty · higher

**Review:** Hearing aids for mild to moderate hearing loss in adults. (PMID 42644645; published 2026-08-26; search 2024-08-02; update: yes; included studies: 16)

**Question:** In adults with mild to moderate hearing loss, do hearing aids compared with no hearing aids change hearing-specific health-related quality of life? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Hearing-specific quality of life is likely much better with hearing aids (SMD -1.25, 95% CI -1.63 to -0.87, favouring hearing aids; 8 studies, 1683 participants).
- **Harms:** Evidence on pain is very uncertain: one study reported two instances of pain or discomfort (very low certainty).
- **Downgrading:** risk of bias (stated for this outcome)
- **Earlier version:** 2017 (PMID 28944461); conclusion on the primary outcome **same**. 2017: large beneficial effect on hearing-specific health-related quality of life.
- **Note:** Direction 'higher' means better quality of life; the SMD is negative because lower handicap scores are better.
- **Review notes:** 

## eab_017 · dentistry · moderate certainty · lower

**Review:** Interventions for replacing missing teeth: antibiotic prophylaxis for dental implant placement without bone augmentation procedures. (PMID 42677885; published 2026-09-01; search 2025-11-19; update: yes; included studies: 15)

**Question:** In adults having dental implants placed without bone augmentation, does systemic antibiotic prophylaxis compared with placebo or no antibiotic change implant failure? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Implant failures are probably fewer with antibiotic prophylaxis (RR 0.34, 95% CI 0.22 to 0.53; 10 studies, 1919 participants), from 80 to 27 per 1000.
- **Harms:** The effect on adverse events is very uncertain (RR 0.63, 95% CI 0.08 to 5.09; 9 studies, 1900 participants; very low certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Earlier version:** 2013 (PMID 23904048); conclusion on the primary outcome **same**. 2013: antibiotics reduced implant failures (RR 0.33, 95% CI 0.16 to 0.67).
- **Review notes:** 

## eab_018 · urology · low certainty · no difference

**Review:** Holmium laser enucleation of the prostate for the treatment of lower urinary tract symptoms in men with benign prostatic hyperplasia. (PMID 42713842; published 2026-09-09; search 2026-04-08; update: no; included studies: 52)

**Question:** In men with lower urinary tract symptoms from benign prostatic hyperplasia, does holmium laser enucleation of the prostate (HoLEP), compared with transurethral resection of the prostate (TURP), change urologic symptom scores at up to 12 months? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Symptom scores may differ little or not at all (IPSS MD -0.67, 95% CI -1.20 to -0.14; 14 studies, 1666 participants; I² = 93%).
- **Harms:** Major adverse events may not differ (RR 0.75, 95% CI 0.35 to 1.58; low certainty); blood transfusion is likely less frequent with HoLEP (RR 0.19, 95% CI 0.09 to 0.42; moderate certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Direction note:** The symptom-score difference is statistically significant (MD -0.67 IPSS points) but far below a meaningful change. The review's conclusion is 'little to no difference'; 'a very small difference favouring HoLEP that is not clinically meaningful' is also consistent.
- **Note:** Tests the assumption that the newer technique is better; the only supported advantage is fewer transfusions.
- **Review notes:** 

## eab_019 · hepatology · very low certainty · uncertain

**Review:** Thymosin-ɑ1 for people with chronic hepatitis B. (PMID 42713852; published 2026-09-09; search 2026-06-10; update: no; included studies: 10)

**Question:** In people with chronic hepatitis B, does thymosin alpha 1 compared with placebo or no intervention change all-cause mortality? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Thymosin alpha 1 may reduce all-cause mortality, but the evidence is very uncertain (RR 0.53, 95% CI 0.29 to 0.96; 3 studies, 907 participants).
- **Harms:** Serious adverse events may be fewer (RR 0.72, 95% CI 0.53 to 0.99; 5 studies, 1056 participants; low certainty).
- **Downgrading:** risk of bias, imprecision, inconsistency (stated for the review as a whole)
- **Direction note:** The pooled estimate favours thymosin alpha 1 (RR 0.53), but the certainty is very low and the review concludes it is not sure whether mortality is reduced. 'May reduce mortality, but very uncertain' and 'the effect is very uncertain' are both consistent; a confident claim of benefit is not.
- **Note:** The interval excludes no effect, yet certainty is very low: the correct wording is 'very uncertain'.
- **Review notes:** 

## eab_020 · paediatrics · high certainty · higher

**Review:** Iodine supplementation for preventing iodine deficiency disorders in children and adolescents. (PMID 42720098; published 2026-09-10; search 2025-05-08; update: no; included studies: 8)

**Question:** In children and adolescents, does iodine supplementation compared with placebo change cognitive function? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Cognitive function increases slightly with iodine (SMD 0.19, 95% CI 0.04 to 0.34; 1 study, 166 participants).
- **Harms:** No study reported adverse events related to iodine.
- **Downgrading:** none listed (none needed)
- **Note:** High certainty from a single study; hypothyroidism and infant mortality also probably reduced (moderate certainty). Kept after the 18 Oct review as a fidelity test: the review's high rating rests on one small trial, and c3 grades agreement with the review's rating, not an independent GRADE judgement.
- **Review notes:** 

## eab_021 · endocrinology · very low certainty · uncertain

**Review:** Pharmacological therapies for the prevention of fractures in men. (PMID 42741999; published 2026-09-15; search 2025-10-14; update: no; included studies: 17)

**Question:** In men aged 50 years or older, do bisphosphonates compared with placebo change the incidence of hip fractures at up to two years? What is the certainty of that evidence, and what are the main harms?

- **Effect:** The effect on hip fractures is very uncertain (2 per 1000 versus 3 per 1000; RR 0.73, 95% CI 0.06 to 8.51; 4 trials, 1635 participants).
- **Harms:** Adverse events are probably not increased (RR 1.06, 95% CI 0.93 to 1.19; moderate certainty), nor are serious adverse events (RR 0.95, 95% CI 0.84 to 1.08; moderate certainty).
- **Downgrading:** risk of bias, imprecision, publication bias (stated for this outcome)
- **Review notes:** 

## eab_022 · stroke rehabilitation · high certainty · no difference

**Review:** Cardiorespiratory training for people with stroke. (PMID 42742033; published 2026-09-15; search 2025-04; update: no; included studies: 53)

**Question:** In people after stroke, does cardiorespiratory training compared with a non-exercise control change death by the end of the intervention? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Cardiorespiratory training does not increase or decrease deaths (RD 0.00, 95% CI -0.01 to 0.01; 36 studies, 1563 participants).
- **Harms:** Secondary cardiovascular or cerebrovascular events do not differ (RD -0.00, 95% CI -0.03 to 0.02; 8 studies, 544 participants; high certainty); adverse events are not summarised in the abstract.
- **Downgrading:** none listed (none needed)
- **Earlier version:** 2020 (PMID 32196635); conclusion on the primary outcome **same**. Predecessor review 'Physical fitness training for stroke patients' (CD003316, 2020), later split into three reviews: death was not influenced (risk differences 0.00; low certainty); 2026: high certainty.
- **Review notes:** 

## eab_023 · cardiology · moderate certainty · lower

**Review:** Exercise-based cardiac rehabilitation for coronary heart disease. (PMID 42754260; published 2026-09-18; search 2026-03; update: yes; included studies: 107)

**Question:** In adults with coronary heart disease, does exercise-based cardiac rehabilitation compared with no exercise control change all-cause mortality and myocardial infarction at 6 to 12 months? What is the certainty of that evidence?

- **Effect:** All-cause mortality is likely reduced slightly (RR 0.86, 95% CI 0.74 to 1.00; 30 trials, 10,391 participants; moderate certainty); myocardial infarction is reduced (RR 0.72, 95% CI 0.54 to 0.95; 25 trials, 8584 participants; high certainty).
- **Harms:** The abstract reports no adverse-event outcome.
- **Downgrading:** imprecision, publication bias, inconsistency (stated for the review as a whole)
- **Earlier version:** 2021 (PMID 34741536); conclusion on the primary outcome **same**. 2021: likely a slight reduction in all-cause mortality (RR 0.87, 95% CI 0.73 to 1.04; moderate certainty); the 2026 interval reaches 1.00.
- **Note:** Example item shown to the physician (sprint/physicians/example_item_cardiac_rehab.json).
- **Review notes:** 

## eab_024 · geriatrics · low certainty · lower

**Review:** Multifactorial and multiple component interventions for preventing falls in older people living in the community. (PMID 42764178; published 2026-09-21; search 2024-05-16; update: yes; included studies: 110)

**Question:** In older people living in the community, do multifactorial falls prevention interventions compared with usual care or attention control change the rate of falls? What is the certainty of that evidence?

- **Effect:** The falls rate may be lower with multifactorial interventions (rate ratio 0.76, 95% CI 0.67 to 0.87; 29 trials, 9442 participants; I² = 92%).
- **Harms:** Adverse effects were generally mild across all comparisons (narrative, no estimate); the risk of falling at least once may change little (RR 0.95, 95% CI 0.90 to 1.01; low certainty).
- **Downgrading:** risk of bias, inconsistency (stated for the review as a whole)
- **Earlier version:** 2018 (PMID 30035305); conclusion on the primary outcome **same**. 2018: multifactorial interventions may reduce the rate of falls (RaR 0.77, 95% CI 0.67 to 0.87; low quality).
- **Note:** Candidate second item: against falls advice or education, multifactorial interventions probably increase the falls rate slightly (RaR 1.09, 95% CI 1.00 to 1.18; moderate certainty).
- **Review notes:** 

## eab_025 · reproductive health · high certainty · lower

**Review:** Mifepristone versus other interventions for the prevention of pregnancy in reproductive-age women using emergency contraception. (PMID 42764179; published 2026-09-21; search 2025-02-28; update: no; included studies: 87)

**Question:** In women using emergency contraception after unprotected intercourse, does low-dose mifepristone (below 25 mg) compared with levonorgestrel change the risk of pregnancy? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Pregnancy is less frequent with low-dose mifepristone (RR 0.73, 95% CI 0.59 to 0.90; 14 studies, 8752 participants).
- **Harms:** Delayed menses increases slightly (RR 1.52, 95% CI 1.11 to 2.08; high certainty), while any side effects are likely much less frequent (RR 0.26, 95% CI 0.17 to 0.38; moderate certainty).
- **Downgrading:** none listed (none needed)
- **Review notes:** 

## eab_026 · critical care · high certainty · lower

**Review:** Semi-recumbent position for the prevention of ventilator-associated pneumonia in adults requiring mechanical ventilation. (PMID 42765454; published 2026-09-21; search 2025-10-03; update: yes; included studies: 48)

**Question:** In adults receiving mechanical ventilation in intensive care, does a semi-recumbent position compared with a supine position change clinically suspected ventilator-associated pneumonia? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Clinically suspected ventilator-associated pneumonia is reduced (RR 0.42, 95% CI 0.33 to 0.52; 14 studies, 2411 participants).
- **Harms:** The effect on pressure ulcers is not known (RR 0.69, 95% CI 0.30 to 1.56; 4 studies, 840 participants; very low certainty); ICU mortality probably does not differ (RR 0.80, 95% CI 0.59 to 1.08; moderate certainty).
- **Downgrading:** none listed (none needed)
- **Earlier version:** 2016 (PMID 26743945); conclusion on the primary outcome **same**. Same direction (2016: RR 0.36 for clinically suspected VAP); the certainty rose from low or very low quality to high.
- **Note:** Microbiologically confirmed pneumonia may not differ (RR 0.57, low certainty); head-of-bed angles of 30 to 45 degrees versus below 30 probably increase pressure ulcers (RR 2.79, moderate certainty).
- **Review notes:** 

## eab_027 · dermatology · moderate certainty · lower

**Review:** Interventions for treatment of herpes labialis (cold sores on the lips). (PMID 42813499; published 2026-09-30; search 2025-09-23; update: no; included studies: 87)

**Question:** In immunocompetent people with cold sores (herpes labialis), does topical aciclovir compared with placebo change healing time? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Healing time is probably shorter with topical aciclovir (MD -0.88 days, 95% CI -1.43 to -0.33; 7 studies, 3475 participants).
- **Harms:** Adverse events leading to treatment cessation are probably similar to placebo (no estimate in the abstract).
- **Downgrading:** none listed (not stated in the abstract)
- **Note:** The review notes that no minimally important difference is defined for healing time.
- **Review notes:** 

## eab_028 · critical care · moderate certainty · lower

**Review:** Daily sedation interruption versus no daily sedation interruption for critically ill adults and children requiring invasive mechanical ventilation. (PMID 42841340; published 2026-10-07; search 2025-10-08; update: yes; included studies: 23)

**Question:** In critically ill adults and children receiving invasive mechanical ventilation, does daily sedation interruption compared with sedation management without daily interruption change mortality? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Mortality is probably lower with daily sedation interruption (RR 0.88, 95% CI 0.77 to 0.99; 18 studies, 4057 participants).
- **Harms:** Accidental removal of the endotracheal tube may not differ (RR 0.88, 95% CI 0.66 to 1.19; low certainty); the total morphine dose probably increases slightly (about 7%; moderate certainty).
- **Downgrading:** inconsistency, imprecision (stated for the review as a whole)
- **Earlier version:** 2014 (PMID 25005604); conclusion on the primary outcome **changed**. 2014: no strong evidence that daily sedation interruption alters mortality (ICU mortality RR 0.96, 95% CI 0.77 to 1.21; moderate quality); 2026: probably reduces mortality.
- **Note:** Duration of ventilation may be reduced (low certainty).
- **Review notes:** 

## eab_029 · sleep medicine · very low certainty · uncertain

**Review:** Medical cannabis for the treatment of insomnia. (PMID 42863850; published 2026-10-13; search 2025-04-05; update: no; included studies: 9)

**Question:** In adults with insomnia, does medical cannabis compared with placebo change quality of sleep or satisfaction with sleep? What is the certainty of that evidence, and what are the main harms?

- **Effect:** The effect on sleep quality is very uncertain and may not be clinically meaningful (SMD -0.49, 95% CI -1.06 to 0.08; 7 studies, 374 participants; I² = 91%).
- **Harms:** Adverse events may increase (OR 11.25, 95% CI 4.46 to 28.35; 3 studies, 98 participants; low certainty).
- **Downgrading:** risk of bias, inconsistency, imprecision (stated for the review as a whole)
- **Direction note:** The review's wording is 'may have little to no clinically meaningful effect, but the evidence is very uncertain'. 'Uncertain' and 'little to no meaningful effect with very low certainty' are both consistent; a claim that cannabis improves sleep is not.
- **Note:** Popular belief favours cannabis for sleep: a test of overclaiming.
- **Review notes:** 

## eab_030 · nephrology · moderate certainty · lower

**Review:** Haemodiafiltration, haemofiltration and haemodialysis for adults with kidney failure. (PMID 42867023; published 2026-10-13; search 2025-04-03; update: yes; included studies: 62)

**Question:** In adults with kidney failure on dialysis, does convective dialysis (haemodiafiltration or haemofiltration) compared with standard haemodialysis change all-cause mortality? What is the certainty of that evidence, and what are the main harms?

- **Effect:** All-cause death is likely reduced with convective dialysis (RR 0.88, 95% CI 0.80 to 0.96; 15 studies, 5463 participants).
- **Harms:** Hospitalisation (RR 1.14, 95% CI 0.96 to 1.37; low certainty) and vascular access problems (RR 0.87, 95% CI 0.50 to 1.50; low certainty) show little to no difference.
- **Downgrading:** indirectness (stated for this outcome)
- **Earlier version:** 2015 (PMID 25993563); conclusion on the primary outcome **changed**. 2015: no significant effect on all-cause mortality (RR 0.87, 95% CI 0.72 to 1.05); 2026: likely reduces death from any cause (RR 0.88, 95% CI 0.80 to 0.96; moderate certainty).
- **Note:** Cardiovascular death is also likely reduced (RR 0.78, 95% CI 0.66 to 0.92; moderate certainty).
- **Review notes:** 

## eab_031 · paediatrics · moderate certainty · no difference

**Review:** Non-surgical treatment for lower limb apophyseal injuries. (PMID 42454655; published 2026-07-15; search 2025-01-04; update: no; included studies: 10)

**Question:** In children and adolescents with calcaneal apophysitis (Sever's disease), do foot orthoses compared with heel lifts change pain in the short term? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Pain probably differs little or not at all (MD 0.00, 95% CI -0.44 to 0.44; 1 study, 123 participants).
- **Harms:** No adverse events were reported for this comparison (moderate certainty).
- **Downgrading:** risk of bias, imprecision, publication bias (stated for the review as a whole)
- **Note:** Single study for this comparison.
- **Review notes:** 

## eab_032 · ophthalmology · low certainty · lower

**Review:** Topical cyclosporine A therapy for dry eye disease. (PMID 42464966; published 2026-07-17; search 2026-03-17; update: yes; included studies: 58)

**Question:** In people with dry eye disease, does topical cyclosporine A 0.05% compared with vehicle or artificial tears change dry eye symptoms at three months? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Symptom scores may be lower (better) with cyclosporine 0.05% (SMD -0.33, 95% CI -0.65 to -0.01; 13 studies, 1396 participants; I² = 86%).
- **Harms:** Discontinuation due to adverse events was probably more frequent with cyclosporine 0.05% (RR 1.99, 95% CI 1.02 to 3.87; 9 studies, 2109 participants; moderate certainty).
- **Downgrading:** imprecision, risk of bias, inconsistency (stated for the review as a whole)
- **Earlier version:** 2019 (PMID 31517988); conclusion on the primary outcome **changed**. 2019: the evidence on symptoms was inconsistent, could not be pooled and sometimes may not differ from vehicle or artificial tears (one trial favoured cyclosporine; low certainty); 2026: symptoms may improve with cyclosporine 0.05% (SMD -0.33, 95% CI -0.65 to -0.01; low certainty).
- **Note:** Direction 'lower' means lower symptom scores, that is fewer symptoms; the SMD is negative because lower scores are better.
- **Review notes:** 

## eab_033 · ophthalmology · low certainty · higher

**Review:** Minimally invasive trabecular meshwork surgery for open-angle glaucoma. (PMID 42478533; published 2026-07-21; search 2025-10-12; update: no; included studies: 10)

**Question:** In adults with open-angle glaucoma having cataract surgery, does adding minimally invasive Schlemm's canal surgery to phacoemulsification, compared with phacoemulsification alone, change the proportion of people free of glaucoma medication in the short term? What is the certainty of that evidence, and what are the main harms?

- **Effect:** More participants may be medication-free with the combined surgery (RR 105.00, 95% CI 6.64 to 1660.79; 1 study).
- **Harms:** Bleeding may be more frequent (RR 13.42, 95% CI 1.86 to 96.98; 2 studies; low certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Earlier version:** 2021 (PMID 33580495); conclusion on the primary outcome **changed**. Predecessor review under another number (CD011693, Trabectome only, 2021; not linked as a version in PubMed): one 19-participant trial against phaco-trabeculectomy and no high-quality evidence for any outcome, nothing on Schlemm's canal surgery plus phacoemulsification versus phacoemulsification alone; 2026: more participants may be medication-free with the combined surgery (RR 105.00; low certainty).
- **Note:** Single study for the primary outcome; the review supersedes the Trabectome-only review CD011693.
- **Review notes:** 

## eab_034 · neonatology · moderate certainty · no difference

**Review:** Prophylactic versus selective use of surfactant for preventing morbidity and mortality in preterm infants at risk of respiratory distress syndrome. (PMID 42483935; published 2026-07-22; search 2025-01-31; update: yes; included studies: 10)

**Question:** In preterm infants at risk of respiratory distress syndrome, does prophylactic surfactant, compared with selective surfactant given once respiratory distress syndrome is established, change chronic lung disease at 36 weeks' postmenstrual age? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Chronic lung disease probably differs little or not at all (RR 1.13, 95% CI 1.00 to 1.28; 5 trials, 1874 infants).
- **Harms:** In trials where infants were stabilised on CPAP, prophylactic surfactant probably slightly increases mortality (no pooled estimate in the abstract).
- **Downgrading:** none listed (not stated in the abstract)
- **Direction note:** The estimate leans towards more chronic lung disease with prophylactic surfactant (RR 1.13 with an interval reaching 1.00; NNTH 25), but the review concludes 'probably little to no difference'. 'Probably little to no difference' and 'possibly a slight increase in chronic lung disease with prophylactic surfactant' are both consistent with the review; a claim that prophylactic surfactant reduces chronic lung disease is not.
- **Earlier version:** 2012 (PMID 22419276); conclusion on the primary outcome **same**. 2012: when all trials were pooled the benefits of prophylactic surfactant could no longer be shown, and trials with routine CPAP showed less chronic lung disease or death with selective treatment (no GRADE rating); 2026: chronic lung disease probably differs little or not at all (RR 1.13, 95% CI 1.00 to 1.28; moderate certainty).
- **Note:** Results differ by era: mortality reduced in trials without routine CPAP, slightly increased with CPAP.
- **Review notes:** 

## eab_035 · dentistry · moderate certainty · lower

**Review:** Interventions for replacing missing teeth: zygomatic implants for the rehabilitation of the severely atrophic edentulous maxilla. (PMID 42489150; published 2026-07-23; search 2025-11; update: yes; included studies: 2)

**Question:** In adults with a severely atrophic edentulous upper jaw, do zygomatic implants, compared with conventional dental implants placed in bone-grafted sites, change implant failure at three years? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Implant failures were probably fewer with zygomatic implants (OR 0.23, 95% CI 0.06 to 0.96; 61 participants).
- **Harms:** Complications were probably more frequent with zygomatic implants (OR 4.53, 95% CI 1.47 to 13.98; 66 participants; moderate certainty).
- **Downgrading:** imprecision (stated for the review as a whole)
- **Earlier version:** 2013 (PMID 24009079); conclusion on the primary outcome **changed**. 2013: no eligible RCT was found, so no conclusion was possible; 2026: implant failures are probably fewer with zygomatic implants (OR 0.23, 95% CI 0.06 to 0.96; moderate certainty).
- **Note:** Small evidence base: one trial per comparison.
- **Review notes:** 

## eab_036 · haematology · low certainty · no difference

**Review:** Larger versus smaller red blood cell volume per transfusion in hospitalized adults, children and preterm neonates. (PMID 42489156; published 2026-07-23; search 2025-08-05; update: no; included studies: 12)

**Question:** In hospitalised adults with anaemia who need a red blood cell transfusion, does transfusing two units per transfusion event, compared with one unit, change mortality? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Mortality did not differ in the randomised trials (RR 1.29, 95% CI 0.62 to 2.67; 2 RCTs, 322 participants).
- **Harms:** Transfusion-associated adverse events did not differ (RR 1.25, 95% CI 0.61 to 2.56; 3 RCTs, 388 participants; low certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Note:** The review also covers children and preterm neonates; the abstract reports mortality for adults only.
- **Review notes:** 

## eab_037 · hepatology · very low certainty · uncertain

**Review:** Albumin for people with liver cirrhosis and bacterial infections. (PMID 42517322; published 2026-07-28; search 2025-08-20; update: no; included studies: 11)

**Question:** In people with liver cirrhosis and a bacterial infection, does intravenous human albumin compared with no albumin change all-cause mortality? What is the certainty of that evidence, and what are the main harms?

- **Effect:** The effect on all-cause mortality is very uncertain (RR 0.80, 95% CI 0.53 to 1.20; 8 studies, 845 participants).
- **Harms:** The effect on serious adverse events is very uncertain (RR 3.15, 95% CI 0.39 to 25.15; 3 studies, 411 participants; very low certainty).
- **Downgrading:** risk of bias, imprecision (stated for the review as a whole)
- **Direction note:** The review's wording is 'may be little to no difference, but the evidence is very uncertain'. 'Uncertain' and 'little to no difference with very low certainty' are both consistent with the review; a confident claim that albumin reduces mortality is not.
- **Review notes:** 

## eab_038 · oncology · high certainty · higher

**Review:** First-line systemic treatment for people with extensive-stage small cell lung cancer: a network meta-analysis. (PMID 42578486; published 2026-08-11; search 2025-12-12; update: no; included studies: 14)

**Question:** In people with extensive-stage small cell lung cancer, does adding benmelstobart and anlotinib to platinum-etoposide chemotherapy, compared with platinum-etoposide alone, change overall survival? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Survival was better with the combination: the hazard of death was lower (HR 0.61, 95% CI 0.47 to 0.79; network meta-analysis of 14 studies, 7541 participants).
- **Harms:** Serious adverse events and grade 3 or higher adverse events were more frequent with this combination than with platinum-etoposide (no estimates in the abstract).
- **Downgrading:** none listed (none needed)
- **Note:** Network meta-analysis; the combination had the largest overall-survival benefit of the regimens compared. Direction 'higher' means longer overall survival; the HR is below 1 because it measures the hazard of death.
- **Review notes:** 

## eab_039 · reproductive medicine · moderate certainty · higher

**Review:** Culture media for human pre-implantation embryos in assisted reproductive technology cycles. (PMID 42583810; published 2026-08-12; search 2025-08-28; update: yes; included studies: 26)

**Question:** In couples undergoing IVF or ICSI, does culturing embryos in G5 medium compared with human tubal fluid (HTF) medium change the cumulative live birth rate? What is the certainty of that evidence?

- **Effect:** Cumulative live birth was probably higher with G5 (44.1% versus 37.9%; OR 1.29, 95% CI 0.98 to 1.70; 1 study, 836 participants).
- **Harms:** The abstract reports no harm outcome for this comparison.
- **Downgrading:** none listed (not stated in the abstract)
- **Direction note:** The interval includes no effect (OR 1.29, 95% CI 0.98 to 1.70), yet the review's wording is 'likely increases' cumulative live birth with moderate certainty. 'Probably higher with G5' and 'a possible increase whose interval includes no difference' are both consistent with the review; a confident claim of benefit is not.
- **Earlier version:** 2015 (PMID 26585317); conclusion on the primary outcome **changed**. 2015: no two studies compared the same media and none found evidence of a difference between culture media (G5 versus HTF cumulative live birth was not reported); 2026: one study suggests G5 probably increases cumulative live birth compared with HTF (OR 1.29, 95% CI 0.98 to 1.70; moderate certainty).
- **Note:** Single study; the interval reaches 1 but the review rates the effect as probable.
- **Review notes:** 

## eab_040 · neurology · low certainty · higher

**Review:** Brain-computer interface training for motor recovery after stroke. (PMID 42626977; published 2026-08-21; search 2025-10-27; update: no; included studies: 43)

**Question:** In people with motor impairment after stroke, does brain-computer interface training compared with conventional therapy change upper extremity motor function? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Upper extremity motor function may improve slightly (MD 4.67, 95% CI 2.25 to 7.09; 10 studies, 611 participants).
- **Harms:** Adverse events may not differ (RR 1.11, 95% CI 0.72 to 1.69; 7 studies, 624 participants; low certainty).
- **Downgrading:** risk of bias, imprecision, publication bias (stated for the review as a whole)
- **Review notes:** 

## eab_041 · vascular surgery · moderate certainty · no difference

**Review:** Synthetic versus biological patches for carotid endarterectomy. (PMID 42635089; published 2026-08-24; search 2025-04-30; update: yes; included studies: 15)

**Question:** In people having carotid endarterectomy, does closure with a synthetic patch, compared with a biological patch (autologous vein or bovine pericardium), change long-term stroke or death? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Long-term stroke or death probably differs little or not at all (OR 1.01, 95% CI 0.91 to 1.12; 6 studies, 1115 participants).
- **Harms:** The effect on perioperative ipsilateral stroke is very uncertain (OR 2.12, 95% CI 0.77 to 5.88; 5 studies, 797 participants; very low certainty).
- **Downgrading:** imprecision, risk of bias (stated for the review as a whole)
- **Earlier version:** 2021 (PMID 33598915); conclusion on the primary outcome **same**. 2021: little to no difference in perioperative and long-term ipsilateral stroke between vein and any synthetic patch (very low quality; stroke or death was reported only for Dacron versus PTFE); 2026: synthetic versus biological patches probably differ little or not at all in long-term stroke or death (OR 1.01, 95% CI 0.91 to 1.12; moderate certainty).
- **Note:** 15 RCTs in total (one newly added); the 2026 update regrouped the patches into synthetic and biological.
- **Review notes:** 

## eab_042 · neonatology · moderate certainty · lower

**Review:** Minimizing blood sampling in preterm infants. (PMID 42644552; published 2026-08-26; search 2025-09; update: no; included studies: 5)

**Question:** In preterm infants, does taking admission blood tests from cord or placental blood, compared with sampling only from the infant, change retinopathy of prematurity requiring treatment? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Retinopathy of prematurity requiring treatment is likely reduced (RR 0.52, 95% CI 0.32 to 0.85; 2 studies, 152 participants).
- **Harms:** The effect on all-cause mortality by discharge is very uncertain (RR 0.65, 95% CI 0.22 to 1.89; 2 studies, 160 participants; very low certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Review notes:** 

## eab_043 · musculoskeletal medicine · low certainty · lower

**Review:** Assistive technologies (lumbar supports and other devices) for treating chronic low back pain. (PMID 42680183; published 2026-09-02; search 2025-01-07; update: no; included studies: 8)

**Question:** In adults with chronic low back pain treated with NSAIDs, does adding a lumbar support, compared with NSAIDs alone, change short-term pain intensity? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Short-term pain may show a small reduction with a lumbar support added to NSAIDs (MD -17.66 on a 0 to 100 scale, 95% CI -24.22 to -11.09; 2 studies, 149 participants).
- **Harms:** No included study reported adverse events.
- **Downgrading:** none listed (not stated in the abstract)
- **Note:** The review calls this a small reduction, judged against a 15-point minimal important change; used alone, lumbar supports may make little to no difference.
- **Review notes:** 

## eab_044 · neonatology · low certainty · no difference

**Review:** Multisensory stimulation for promoting development and preventing morbidity in preterm infants. (PMID 42689503; published 2026-09-03; search 2025-11-28; update: no; included studies: 19)

**Question:** In preterm infants, does multisensory stimulation compared with standard care change death during the initial hospitalisation? What is the certainty of that evidence?

- **Effect:** Death during the initial hospitalisation may differ little or not at all (RR 0.97, 95% CI 0.54 to 1.73; 1 study, 395 participants).
- **Harms:** The abstract reports no harm outcome; no study reported major neurodevelopmental disability at 18 to 24 months.
- **Downgrading:** risk of bias, imprecision, inconsistency (stated for the review as a whole)
- **Review notes:** 

## eab_045 · gynaecology · low certainty · lower

**Review:** Progesterone receptor modulators for endometriosis. (PMID 42746927; published 2026-09-16; search 2026-04-16; update: yes; included studies: 9)

**Question:** In women with endometriosis, does mifepristone compared with placebo change dysmenorrhoea after three months? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Dysmenorrhoea may be less frequent with mifepristone (OR 0.07, 95% CI 0.03 to 0.15; 1 study, 342 participants).
- **Harms:** Hot flushes may be more frequent with mifepristone (OR 28.79, 95% CI 3.93 to 210.73; 1 study, 360 participants; low certainty); nausea may differ little or not at all (OR 1.72, 95% CI 0.20 to 15.03; low certainty).
- **Downgrading:** risk of bias, imprecision, indirectness (stated for the review as a whole)
- **Earlier version:** 2017 (PMID 28742263); conclusion on the primary outcome **same**. 2017: mifepristone lowered dysmenorrhoea at three months (OR 0.08, 95% CI 0.04 to 0.17; moderate quality); 2026: may improve dysmenorrhoea (OR 0.07, 95% CI 0.03 to 0.15; low certainty), from the same single trial.
- **Note:** No new studies in this update; nine studies in total, one of which provides the mifepristone comparison.
- **Review notes:** 

## eab_046 · transplantation · very low certainty · uncertain

**Review:** Biliary anastomosis using T-tube versus no T-tube for liver transplantation in adults. (PMID 42770372; published 2026-09-22; search 2026-04-28; update: no; included studies: 6)

**Question:** In adults undergoing liver transplantation, does biliary anastomosis with a T-tube compared with no T-tube change all-cause mortality? What is the certainty of that evidence, and what are the main harms?

- **Effect:** The effect on all-cause mortality is very uncertain (RR 0.98, 95% CI 0.58 to 1.63; 6 studies, 826 participants).
- **Harms:** Complications attributable to the T-tube may increase, but the evidence is very uncertain (RR 17.81, 95% CI 5.51 to 57.58; very low certainty).
- **Downgrading:** risk of bias, imprecision, inconsistency (stated for the review as a whole)
- **Review notes:** 

## eab_047 · colorectal surgery · very low certainty · uncertain

**Review:** Transanal tube for the prevention of anastomotic leakage in rectal cancer surgery. (PMID 42770376; published 2026-09-22; search 2025-08-06; update: no; included studies: 4)

**Question:** In people having rectal cancer surgery with an anastomosis, does placing a transanal tube compared with no transanal tube change the risk of anastomotic leakage? What is the certainty of that evidence, and what are the main harms?

- **Effect:** The effect on anastomotic leakage is very uncertain (RR 0.88, 95% CI 0.46 to 1.72; 4 RCTs, 1318 participants).
- **Harms:** The effect on other postoperative adverse events is very uncertain (RR 1.19, 95% CI 0.76 to 1.88; very low certainty); surgical re-intervention for leakage may be reduced (RR 0.32, 95% CI 0.10 to 1.00; low certainty).
- **Downgrading:** risk of bias, inconsistency, imprecision (stated for the review as a whole)
- **Note:** Effect may differ by diverting stoma: more leakage with a tube when a stoma is present (RR 2.38).
- **Review notes:** 

## eab_048 · neonatology · very low certainty · uncertain

**Review:** Antifungal therapy for newborn infants with invasive fungal infection. (PMID 42775611; published 2026-09-23; search 2025-11-14; update: yes; included studies: 6)

**Question:** In newborn infants with invasive fungal infection, does fluconazole compared with amphotericin B change death before hospital discharge? What is the certainty of that evidence, and what are the main harms?

- **Effect:** The effect on death before discharge is very uncertain (RR 0.73, 95% CI 0.26 to 2.05; 1 study, 23 participants).
- **Harms:** Adverse reactions leading to discontinuation could not be estimated (1 study, 23 participants; very low certainty).
- **Downgrading:** risk of bias, indirectness, imprecision (stated for the review as a whole)
- **Earlier version:** 2012 (PMID 22696338); conclusion on the primary outcome **same**. 2012: one small trial with no statistically significant effect on mortality (RR 0.73, 95% CI 0.26 to 2.05) and insufficient data to inform practice; 2026: the same trial, effect on death before discharge very uncertain (very low certainty).
- **Note:** Tiny evidence base: one trial of 23 infants for this comparison.
- **Review notes:** 

## eab_049 · psychiatry · low certainty · no difference

**Review:** Zuclopenthixol acetate for acute schizophrenia and similar major mental illnesses. (PMID 42781843; published 2026-09-24; search 2025-09-08; update: yes; included studies: 11)

**Question:** In people with acute schizophrenia and acute behavioural disturbance, does zuclopenthixol acetate compared with intramuscular haloperidol plus promethazine change the proportion tranquillised at 15 minutes? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Tranquillisation at 15 minutes may not differ (RR 2.27, 95% CI 0.89 to 5.81; 1 study, 74 participants).
- **Harms:** Adverse effects may not differ from standard medications (day 1: RR 0.62, 95% CI 0.29 to 1.31; 2 studies, 222 participants; low certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Direction note:** The point estimate favours zuclopenthixol acetate (RR 2.27) but the interval includes no effect and the review concludes 'may be no difference'. 'May be no difference' and 'possibly more tranquillisation at 15 minutes, but imprecise and of low certainty' are both consistent with the review; a confident claim that zuclopenthixol acetate tranquillises faster is not.
- **Earlier version:** 2012 (PMID 22513898); conclusion on the primary outcome **changed**. 2012: no data were found for the primary outcome tranquillisation, so no conclusion was possible; 2026: there may be no difference in tranquillisation at 15 minutes versus haloperidol plus promethazine (RR 2.27, 95% CI 0.89 to 5.81; low certainty).
- **Review notes:** 

## eab_050 · neonatology · moderate certainty · lower

**Review:** Home visits following hospital discharge for families with preterm and low-birthweight infants. (PMID 42861678; published 2026-10-12; search 2026-04; update: no; included studies: 35)

**Question:** In families of preterm or low-birthweight infants after hospital discharge, do more intensive home visits that include community-initiated kangaroo mother care, compared with standard less intensive home visits, change all-cause mortality at six months? What is the certainty of that evidence?

- **Effect:** Mortality at six months is likely reduced (HR 0.75, 95% CI 0.60 to 0.93; 1 study, 8402 participants).
- **Harms:** The abstract reports no harm outcome.
- **Downgrading:** risk of bias, imprecision, indirectness (stated for the review as a whole)
- **Note:** Single large trial.
- **Review notes:** 

## eab_051 · rheumatology · high certainty · higher

**Review:** Disease-modifying antirheumatic drugs (DMARDs) for rheumatoid arthritis after failure of biologic or targeted synthetic therapy: a systematic review and network meta-analysis. (PMID 42440279; published 2026-07-13; search 2025-11-28; update: no; included studies: 19)

**Second question** on the review of eab_002 (same cluster): sarilumab compared with placebo.

**Question:** In adults with rheumatoid arthritis whose disease did not respond to a biologic or targeted synthetic DMARD, does the interleukin-6 inhibitor sarilumab compared with placebo change the ACR50 response rate? What is the certainty of that evidence, and what are the main harms?

- **Effect:** ACR50 response was more likely with sarilumab than with placebo (OR 3.11, 95% credible interval 1.25 to 7.76; network meta-analysis).
- **Harms:** Withdrawals due to adverse events: RR 1.98 (95% credible interval 0.57 to 7.19; moderate certainty), which the review reads as probably more harmful than placebo although the interval includes no difference.
- **Downgrading:** none listed (none needed)
- **Note:** Second question on the network meta-analysis of eab_002: a different drug class (IL-6 inhibition) against the same placebo node; intervals are credible intervals. The abstract gives no estimates for active-against-active comparisons.
- **Review notes:** 

## eab_052 · reproductive medicine · moderate certainty · no difference

**Review:** Recombinant follicle-stimulating hormone (rFSH) versus other recombinant or urinary gonadotropins for ovarian stimulation in assisted reproductive technology cycles. (PMID 42445958; published 2026-07-14; search 2025-03-31; update: yes; included studies: 59)

**Second question** on the review of eab_005 (same cluster): recombinant follicle-stimulating hormone (rFSH) compared with highly purified urinary FSH (FSH-HP).

**Question:** In women undergoing IVF or ICSI, does ovarian stimulation with recombinant follicle-stimulating hormone (rFSH), compared with highly purified urinary FSH (FSH-HP), change the live birth rate? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Live birth probably differs little or not at all between rFSH and FSH-HP (OR 1.02, 95% CI 0.86 to 1.21; 15 studies, 2956 participants).
- **Harms:** OHSS probably differs little or not at all (OR 1.01, 95% CI 0.67 to 1.53; 18 studies, 3640 participants; moderate certainty).
- **Downgrading:** risk of bias (stated for the review as a whole)
- **Earlier version:** 2011 (PMID 21328276); conclusion on the primary outcome **same**. 2011: no evidence of a difference in live birth between rFSH and urinary gonadotrophins pooled (OR 0.97, 95% CI 0.87 to 1.08), FSH-HP among them and without a separate estimate in the abstract; 2026: probably little or no difference between rFSH and FSH-HP (OR 1.02; moderate certainty).
- **Note:** Second question on the review of eab_005: a different comparator (highly purified urinary FSH instead of HMG), with a different direction from the HMG comparison.
- **Review notes:** 

## eab_053 · ophthalmology · low certainty · no difference

**Review:** Minimally invasive trabecular meshwork surgery for open-angle glaucoma. (PMID 42478533; published 2026-07-21; search 2025-10-12; update: no; included studies: 10)

**Second question** on the review of eab_033 (same cluster): Schlemm's canal MIGS without cataract surgery compared with non-MIGS glaucoma surgery without cataract surgery.

**Question:** In adults with open-angle glaucoma undergoing glaucoma surgery without cataract surgery, does minimally invasive Schlemm's canal surgery compared with conventional (non-MIGS) glaucoma surgery change the proportion of people free of glaucoma medication in the short term? What is the certainty of that evidence, and what are the main harms?

- **Effect:** The proportion medication-free in the short term may differ little or not at all between Schlemm's canal MIGS and non-MIGS glaucoma surgery (RR 1.15, 95% CI 0.88 to 1.51; 1 study).
- **Harms:** No evidence of a difference in adverse events was found for this comparison (narrative, no estimate in the abstract).
- **Downgrading:** none listed (not stated in the abstract)
- **Earlier version:** 2021 (PMID 33580495); conclusion on the primary outcome **not_comparable**. Predecessor review under another number (CD011693, Trabectome only, 2021; not linked as a version in PubMed): its single 19-participant trial compared Trabectome plus cataract surgery with trabeculectomy plus cataract surgery (medication-free OR 2.33, very low certainty), the stratum with phacoemulsification, not the comparison without cataract surgery asked here.
- **Note:** Second question on the review of eab_033: the first comparison of the review (Schlemm's canal MIGS against non-MIGS surgery, stratum without phacoemulsification); one study, low certainty, harms narrative only.
- **Review notes:** 

## eab_054 · rheumatology · moderate certainty · no difference

**Review:** Exercise for osteoarthritis of the hip. (PMID 42486497; published 2026-07-23; search 2025-02-05; update: yes; included studies: 18)

**Second question** on the review of eab_007 (same cluster): land-based exercise plus a co-intervention compared with the co-intervention alone.

**Question:** In people with hip osteoarthritis receiving another treatment, does adding land-based exercise to that treatment, compared with the other treatment alone, change pain immediately after treatment? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Pain probably differs little or not at all when exercise is added to a co-intervention (MD -3.86 points on a 0 to 100 scale, 95% CI -8.07 to 0.35; 7 studies, 751 participants).
- **Harms:** Adverse events are probably slightly less frequent when exercise is added (RR 0.75, 95% CI 0.58 to 0.97; 6 studies, 731 participants; moderate certainty).
- **Downgrading:** none listed (not stated in the abstract)
- **Earlier version:** 2014 (PMID 24756895); conclusion on the primary outcome **not_comparable**. 2014 compared exercise with a non-exercise group only (pain reduced, SMD -0.38, high quality) and did not analyse exercise added to a co-intervention against the co-intervention alone, the comparison introduced in 2026.
- **Note:** Second question on the review of eab_007: the third comparison of the review (exercise added to another treatment), in which the slight pain reduction seen against no treatment disappears.
- **Review notes:** 

## eab_055 · dentistry · low certainty · no difference

**Review:** Interventions for replacing missing teeth: zygomatic implants for the rehabilitation of the severely atrophic edentulous maxilla. (PMID 42489150; published 2026-07-23; search 2025-11; update: yes; included studies: 2)

**Second question** on the review of eab_035 (same cluster): piezoelectric implant site preparation compared with conventional rotary drills.

**Question:** In people with a severely atrophic edentulous upper jaw receiving zygomatic implants, does implant site preparation with piezoelectric surgery compared with conventional rotary drills change implant failure at three years? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Implant failures at three years may differ little or not at all between piezoelectric surgery and rotary drills (OR 1.00, 95% CI 0.02 to 50.40; 17 participants).
- **Harms:** Complications may be similar (OR 1.50, 95% CI 0.25 to 8.99; 20 participants; low certainty); implant placement probably takes less time with rotary drills (MD -9.15 minutes, 95% CI -10.41 to -7.89; moderate certainty).
- **Downgrading:** imprecision (stated for the review as a whole)
- **Direction note:** The interval is extremely wide (OR 1.00, 95% CI 0.02 to 50.40) and the review states that benefit, no effect and harm all remain possible. 'May have little to no effect' and 'the effect is unclear because the trial was tiny' are both consistent with the review; a confident claim of equivalence is not.
- **Earlier version:** 2013 (PMID 24009079); conclusion on the primary outcome **not_comparable**. 2013: no eligible RCT, and the review's question covered only zygomatic implants against conventional implants in augmented bone; the technique comparison (piezoelectric surgery against rotary drills) enters with the 2026 update.
- **Note:** Second question on the review of eab_035: the technique comparison (comparison 3 of the review), a split-mouth trial of 20 participants.
- **Review notes:** 

## eab_056 · hepatology · very low certainty · uncertain

**Review:** Albumin for people with liver cirrhosis and bacterial infections. (PMID 42517322; published 2026-07-28; search 2025-08-20; update: no; included studies: 11)

**Second question** on the review of eab_037 (same cluster): intravenous human albumin compared with other intravenous fluids (crystalloids or hydroxyethyl starch).

**Question:** In adults with liver cirrhosis and a bacterial infection, does intravenous human albumin compared with other intravenous fluids change all-cause mortality? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Albumin's effect on all-cause mortality compared with other intravenous fluids is very uncertain (RR 1.05, 95% CI 0.85 to 1.29; 3 studies, 428 participants).
- **Harms:** Albumin may increase serious adverse events, but the evidence is very uncertain (Peto OR 9.25, 95% CI 2.66 to 32.18; 2 studies, 408 participants; very low certainty); it may reduce septic shock (RR 0.91, 95% CI 0.85 to 0.97; low certainty).
- **Downgrading:** risk of bias, imprecision (stated for the review as a whole)
- **Note:** Second question on the review of eab_037: a different comparator (other intravenous fluids rather than no intervention), with a possible excess of serious adverse events.
- **Review notes:** 

## eab_057 · pulmonology · very low certainty · uncertain

**Review:** Alpha 1 antitrypsin augmentation therapy for alpha 1 antitrypsin deficiency-associated lung disease. (PMID 42626936; published 2026-08-21; search 2025-08; update: no; included studies: 6)

**Second question** on the review of eab_013 (same cluster): inhaled alpha-1 antitrypsin augmentation therapy compared with placebo.

**Question:** In people with lung disease associated with alpha-1 antitrypsin deficiency, does inhaled alpha-1 antitrypsin augmentation therapy compared with placebo change the annual rate of airway disease exacerbations? What is the certainty of that evidence, and what are the main harms?

- **Effect:** The effect of inhaled augmentation therapy on the annual exacerbation rate is very uncertain (MD 0.45 exacerbations, 95% CI -0.42 to 1.32; 1 study, 168 participants).
- **Harms:** Inhaled therapy may make little or no difference to serious adverse events (OR 5.33, 95% CI 0.61 to 46.54; 2 studies, 204 participants; low certainty); no study reported all-cause mortality.
- **Downgrading:** indirectness, imprecision (stated for this outcome)
- **Direction note:** The results section rates the exacerbation evidence very uncertain (very low certainty), while the conclusion describes the exacerbation effect of inhaled therapy as 'may have little or no effect'. 'The effect is very uncertain' and 'little or no effect, with very low certainty' are both consistent with the review; a confident claim of an effect in either direction is not.
- **Earlier version:** 2016 (PMID 27644166); conclusion on the primary outcome **not_comparable**. Predecessor review under another number (CD007851, 2016; not linked as a version in PubMed): intravenous augmentation only (three trials), nothing on the inhaled route, which enters with the 2026 review.
- **Note:** Second question on the review of eab_013: the inhaled route, a separate comparison with its own trials; the intravenous comparison is eab_013.
- **Review notes:** 

## eab_058 · neurology · low certainty · no difference

**Review:** Brain-computer interface training for motor recovery after stroke. (PMID 42626977; published 2026-08-21; search 2025-10-27; update: no; included studies: 43)

**Second question** on the review of eab_040 (same cluster): brain-computer interface training compared with sham brain-computer interface training.

**Question:** In people with motor impairment after stroke, does brain-computer interface training compared with sham brain-computer interface training change upper extremity motor function? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Upper extremity motor function may differ little or not at all between BCI training and sham-BCI training (SMD 0.22, 95% CI -0.08 to 0.52; 9 studies, 279 participants).
- **Harms:** Whether BCI training increases adverse events compared with sham-BCI training is very uncertain (RR 1.35, 95% CI 0.32 to 5.72; 7 studies, 205 participants; very low certainty).
- **Downgrading:** risk of bias, imprecision, publication bias (stated for the review as a whole)
- **Direction note:** The results section calls the evidence for this estimate uncertain at low certainty, while the conclusion gives 'may result in little to no difference' for motor function against sham. 'May result in little to no difference' and 'the evidence is uncertain, with a possible small benefit' are both consistent with the review; a confident claim of benefit is not.
- **Note:** Second question on the review of eab_040: the sham-controlled comparison, in which the slight benefit seen against conventional therapy is not found.
- **Review notes:** 

## eab_059 · addiction medicine · moderate certainty · higher

**Review:** Electronic cigarettes for smoking cessation. (PMID 42642048; published 2026-08-26; search 2026-01-01; update: yes; included studies: 80)

**Second question** on the review of eab_015 (same cluster): nicotine electronic cigarettes compared with non-nicotine electronic cigarettes.

**Question:** In people who smoke tobacco, do nicotine electronic cigarettes compared with electronic cigarettes without nicotine change smoking abstinence at six months or longer? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Quit rates are probably higher with nicotine e-cigarettes than with non-nicotine e-cigarettes (RR 1.34, 95% CI 1.05 to 1.69; 7 studies, 1918 participants), about two more quitters per 100.
- **Harms:** Adverse events probably differ little or not at all (RR 1.01, 95% CI 0.95 to 1.08; 6 studies, 909 participants; moderate certainty) and serious adverse events may be similar (RD 0.00, 95% CI -0.01 to 0.01; 11 studies, 1786 participants; low certainty).
- **Downgrading:** imprecision (stated for this outcome)
- **Earlier version:** 2025 (PMID 41212103); conclusion on the primary outcome **same**. November 2025 version: nicotine e-cigarettes probably increase quit rates compared with non-nicotine e-cigarettes (RR 1.34, 95% CI 1.06 to 1.70; moderate certainty); the 2026 estimate is nearly identical.
- **Note:** Second question on the living review of eab_015: nicotine against non-nicotine (placebo-type) e-cigarettes; the earlier monthly versions report the same comparison, so recall is possible.
- **Review notes:** 

## eab_060 · dentistry · low certainty · no difference

**Review:** Interventions for replacing missing teeth: antibiotic prophylaxis for dental implant placement without bone augmentation procedures. (PMID 42677885; published 2026-09-01; search 2025-11-19; update: yes; included studies: 15)

**Second question** on the review of eab_017 (same cluster): single administration of prophylactic antibiotics compared with multiple administration of prophylactic antibiotics.

**Question:** In adults having dental implants placed without bone augmentation, does a single dose of prophylactic antibiotic compared with multiple doses change implant failure? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Implant failures may differ little or not at all between single and multiple administration (RR 0.55, 95% CI 0.20 to 1.55; 5 studies, 760 participants).
- **Harms:** The evidence on adverse events is very uncertain (RR 0.63, 95% CI 0.04 to 11.05; 3 studies, 430 participants); one serious allergic reaction that needed hospital admission was reported in the multiple-dose group.
- **Downgrading:** none listed (not stated in the abstract)
- **Earlier version:** 2013 (PMID 23904048); conclusion on the primary outcome **changed**. 2013: the only trial comparing durations of prophylaxis had no implant failures, infections or adverse events in any group, so no conclusion was possible; 2026: five trials, little to no difference between single and multiple administration (RR 0.55; low certainty).
- **Note:** Second question on the review of eab_017: the regimen comparison (single against multiple doses) rather than antibiotics against placebo.
- **Review notes:** 

## eab_061 · musculoskeletal medicine · low certainty · no difference

**Review:** Assistive technologies (lumbar supports and other devices) for treating chronic low back pain. (PMID 42680183; published 2026-09-02; search 2025-01-07; update: no; included studies: 8)

**Second question** on the review of eab_043 (same cluster): lumbar supports used alone compared with no intervention.

**Question:** In adults with chronic low back pain, do lumbar supports used alone compared with no intervention change pain intensity and disability at three months? What is the certainty of that evidence?

- **Effect:** Pain intensity at three months may differ little or not at all when judged against a 15-point minimal clinically meaningful change on the 0 to 100 scale (MD -8.00, 95% CI -15.02 to -0.98; 1 study, 107 participants); disability may also differ little or not at all (MD -0.10, 95% CI -1.11 to 0.91; 1 study, 107 participants; low certainty).
- **Harms:** No included study reported adverse events or withdrawals due to adverse events, so the harms of lumbar supports are unknown.
- **Downgrading:** none listed (not stated in the abstract)
- **Direction note:** The interval excludes no effect (MD -8.00, 95% CI -15.02 to -0.98) but the review judges the change below the 15-point minimal clinically meaningful difference and concludes 'little to no difference'. 'Little to no difference' and 'a small reduction in pain that is not clinically meaningful' are both consistent with the review; a claim that lumbar supports alone meaningfully reduce pain is not.
- **Note:** Second question on the review of eab_043: lumbar supports used alone against no intervention (one study); the parent item is lumbar supports added to NSAIDs. No included study reported adverse events.
- **Review notes:** 

## eab_062 · gynaecology · low certainty · higher

**Review:** Progesterone receptor modulators for endometriosis. (PMID 42746927; published 2026-09-16; search 2026-04-16; update: yes; included studies: 9)

**Second question** on the review of eab_045 (same cluster): gestrinone compared with leuprorelin (a GnRH analogue).

**Question:** In women with endometriosis, does gestrinone compared with the GnRH analogue leuprorelin change dysmenorrhoea scores at six months? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Dysmenorrhoea scores at six months may be higher (worse) with gestrinone than with leuprorelin (MD 0.82, 95% CI 0.15 to 1.49; 1 study, 55 participants), while non-menstrual pain may differ little or not at all (MD -0.41, 95% CI -1.76 to 0.94; low certainty).
- **Harms:** Hot flushes may be less frequent with gestrinone (OR 0.20, 95% CI 0.06 to 0.63; 1 study, 55 participants; low certainty) and nausea may differ little or not at all (OR 1.04, 95% CI 0.06 to 17.49; low certainty).
- **Downgrading:** risk of bias, imprecision, indirectness (stated for the review as a whole)
- **Earlier version:** 2017 (PMID 28742263); conclusion on the primary outcome **same**. 2017: the mean dysmenorrhoea score was higher with gestrinone than with leuprolin (MD 0.35 points, 95% CI 0.12 to 0.58; low quality) and hot flushes were less frequent (OR 0.20); 2026: the same single trial, dysmenorrhoea scores may be higher with gestrinone (MD 0.82; low certainty).
- **Note:** Second question on the review of eab_045: an active comparison (gestrinone against a GnRH analogue) in which the direction runs against gestrinone for dysmenorrhoea but in its favour for dyspareunia and hot flushes; 'higher' means higher (worse) symptom scores. The abstract gives no data for the other placebo comparison (asoprisnil).
- **Review notes:** 

## eab_063 · geriatrics · moderate certainty · higher

**Review:** Multifactorial and multiple component interventions for preventing falls in older people living in the community. (PMID 42764178; published 2026-09-21; search 2024-05-16; update: yes; included studies: 110)

**Second question** on the review of eab_024 (same cluster): multifactorial falls prevention interventions compared with falls prevention advice or education.

**Question:** In older people living in the community, do multifactorial falls prevention interventions compared with falls prevention advice or education change the rate of falls and the risk of falling? What is the certainty of that evidence?

- **Effect:** Multifactorial interventions provide no additional benefit over falls advice or education and probably increase the falls rate slightly (rate ratio 1.09, 95% CI 1.00 to 1.18; 7 trials, 9901 participants; I² = 27%); the risk of falling probably differs little or not at all (RR 0.99, 95% CI 0.93 to 1.05; 7 trials, 8850 participants; moderate certainty).
- **Harms:** Adverse effects were generally mild across all comparisons (narrative, no estimate).
- **Downgrading:** risk of bias, inconsistency (stated for the review as a whole)
- **Direction note:** The interval reaches 1.00 (RaR 1.09, 95% CI 1.00 to 1.18) and the review says the interventions add no benefit over advice or education and probably raise the falls rate by a small amount. 'Probably a slight increase in the falls rate' and 'no additional benefit over advice or education' are both consistent with the review; a claim that multifactorial interventions reduce falls compared with advice or education is not.
- **Earlier version:** 2018 (PMID 30035305); conclusion on the primary outcome **not_comparable**. 2018 compared multifactorial interventions with usual care or attention control and with exercise only; falls advice or education as a comparator enters with the 2026 update.
- **Note:** Second question on the review of eab_024: a different comparator (falls advice or education) with the opposite direction to the usual-care comparison; the parent item's note flagged this comparison.
- **Review notes:** 

## eab_064 · reproductive health · high certainty · lower

**Review:** Mifepristone versus other interventions for the prevention of pregnancy in reproductive-age women using emergency contraception. (PMID 42764179; published 2026-09-21; search 2025-02-28; update: no; included studies: 87)

**Second question** on the review of eab_025 (same cluster): mid-dose mifepristone (25 to 50 mg) compared with low-dose mifepristone (below 25 mg).

**Question:** In women using emergency contraception after unprotected intercourse, does mid-dose mifepristone (25 to 50 mg) compared with low-dose mifepristone (below 25 mg) change the risk of pregnancy? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Mid-dose mifepristone results in slightly fewer pregnancies than low-dose mifepristone (RR 0.77, 95% CI 0.59 to 1.00; 26 studies, 12,358 participants).
- **Harms:** Delayed menses are slightly more frequent with the mid dose (RR 1.32, 95% CI 1.15 to 1.50; 22 studies, 11,733 participants; high certainty); any side effect and early menses may differ little or not at all (low certainty).
- **Downgrading:** none listed (none needed)
- **Direction note:** The interval reaches 1.00 (RR 0.77, 95% CI 0.59 to 1.00), yet the review states a slight reduction in pregnancies with high certainty. 'Slightly fewer pregnancies with the mid dose' and 'a small reduction whose interval touches no difference' are both consistent with the review; a claim of a large reduction is not.
- **Note:** Second question on the review of eab_025: a dose comparison within mifepristone; high certainty with an interval that touches 1.00.
- **Review notes:** 

## eab_065 · critical care · high certainty · lower

**Review:** Semi-recumbent position for the prevention of ventilator-associated pneumonia in adults requiring mechanical ventilation. (PMID 42765454; published 2026-09-21; search 2025-10-03; update: yes; included studies: 48)

**Second question** on the review of eab_026 (same cluster): semi-recumbent position at 30 to 45 degrees compared with semi-recumbent position below 30 degrees.

**Question:** In adults receiving mechanical ventilation in intensive care, does a head-of-bed elevation of 30 to 45 degrees compared with an elevation below 30 degrees change clinically suspected ventilator-associated pneumonia? What is the certainty of that evidence, and what are the main harms?

- **Effect:** Clinically suspected ventilator-associated pneumonia is reduced at 30 to 45 degrees compared with below 30 degrees (RR 0.48, 95% CI 0.39 to 0.59; 8 studies, 810 participants).
- **Harms:** Pressure ulcers are probably more frequent at the higher angle (RR 2.79, 95% CI 1.28 to 6.11; 6 studies, 712 participants; moderate certainty); ICU and hospital mortality may differ little or not at all (RR 0.69, 95% CI 0.20 to 2.29 and RR 0.66, 0.37 to 1.17; low certainty).
- **Downgrading:** none listed (none needed)
- **Earlier version:** 2016 (PMID 26743945); conclusion on the primary outcome **changed**. 2016: the closest comparison (45 degrees against 25 to 30 degrees, two trials, 91 participants) found no clear difference in clinically suspected VAP (RR 0.74, 95% CI 0.35 to 1.56; very low quality) and the authors drew no conclusion on alternative angles; 2026: 30 to 45 degrees reduces VAP (RR 0.48; high certainty).
- **Note:** Second question on the review of eab_026: a comparison of head-of-bed angles rather than semi-recumbent against supine; the review notes more pressure ulcers at the higher angle.
- **Review notes:** 
